"""Stale and incomplete record review.

Every line is checked against a small set of rules. Each failure becomes one row in a follow-up list with the
field, a priority and who should fix it, the way a buyer would chase a contract specialist to update a record.
Possible duplicate vendor names are listed as pairs for a person to confirm; nothing is merged automatically.
"""
from __future__ import annotations

import itertools
import re

import pandas as pd
from rapidfuzz import fuzz

from . import config as C

# rule id -> (description, field, priority, owner)
RULES = {
    "R01": ("Delivery recorded before the delivery date", "recorded", "High", "Shipment owner (Managed By)"),
    "R02": (f"Delivery recorded more than {C.RECORD_LAG_DAYS} days after delivery", "recorded", "Medium",
            "Shipment owner (Managed By)"),
    "R03": ("PO sent date not captured on a vendor PO", "po_sent", "Medium", "Buyer"),
    "R04": ("Price quote sent date not captured", "pq_sent", "Low", "Buyer"),
    "R05": ("Shipment mode missing", "shipment_mode", "Medium", "Logistics"),
    "R06": ("Line value is zero", "line_value", "High", "Buyer"),
    "R07": ("Insurance amount missing", "insurance_usd", "Low", "Logistics"),
    "R08": ("Weight not in the record (captured separately)", "weight_kg", "Low", "Logistics"),
    "R09": ("PO sent after the scheduled delivery date", "po_sent", "High", "Buyer"),
    "R10": ("Price quote sent after the PO was sent", "pq_sent", "Medium", "Buyer"),
    "R12": ("PO sent after the goods were delivered", "po_sent", "High", "Buyer"),
    "R13": ("Pack price more than 10 times above or below the item's median price that year", "pack_price", "Medium", "Buyer"),
    "R11": ("Vendor name may duplicate another vendor record", "vendor", "High", "Contract specialist (vendor master)"),
}

LEGAL = r"\b(LTD|LIMITED|INC|PLC|P\.?L\.?C|BV|B\.V|SA|S\.A|SRL|GMBH|CO|PTY|LLC|CORPORATION|CORP|AG|UC|KG|AS|A/S|E\.V)\b\.?"
ALIAS = r"\((FORMERLY|FORMALLY|AKA|SUBSIDIARY OF)\s+([^)]*)\)?"


def line_issues(lines: pd.DataFrame) -> pd.DataFrame:
    """One row per (line, rule) that fails."""
    lag = (lines["recorded"] - lines["delivered"]).dt.days
    direct = lines["fulfill_via"].eq(C.DIRECT)
    priced = direct & lines["line_value"].gt(0)
    year = lines["scheduled"].dt.year
    median = lines[priced].groupby([lines["item"], year])["pack_price"].transform("median")
    ratio = (lines.loc[priced, "pack_price"] / median).reindex(lines.index)
    masks = {
        "R01": lag < 0,
        "R02": lag > C.RECORD_LAG_DAYS,
        "R03": direct & lines["po_status"].eq("NOT_CAPTURED"),
        "R04": lines["pq_status"].eq("NOT_CAPTURED"),
        "R05": lines["shipment_mode"].isna(),
        "R06": lines["line_value"].eq(0),
        "R07": lines["insurance_usd"].isna(),
        "R08": lines["weight_status"].eq("CAPTURED_SEPARATELY"),
        "R09": lines["po_sent"].notna() & (lines["po_sent"] > lines["scheduled"]),
        "R10": lines["pq_sent"].notna() & lines["po_sent"].notna() & (lines["pq_sent"] > lines["po_sent"]),
        "R12": lines["po_sent"].notna() & (lines["po_sent"] > lines["delivered"]),
        "R13": (ratio > C.PRICE_OUTLIER_X) | (ratio < 1 / C.PRICE_OUTLIER_X),
    }
    rows = []
    for rule, mask in masks.items():
        hit = lines.loc[mask.fillna(False)]
        desc, field, prio, owner = RULES[rule]
        rows.append(pd.DataFrame({
            "line_id": hit["line_id"], "po_no": hit["po_no"], "vendor": hit["vendor"],
            "managed_by": hit["managed_by"], "fulfill_via": hit["fulfill_via"], "rule": rule, "issue": desc,
            "field": field, "priority": prio, "owner": owner,
            "detail": (lag[hit.index].astype("Int64").astype(str) + " days" if rule in ("R01", "R02")
                       else ratio[hit.index].map(lambda r: f"{r:.3g} times the median") if rule == "R13" else ""),
        }))
    return pd.concat(rows, ignore_index=True)


def normalize_name(name: str) -> str:
    s = name.upper()
    s = re.sub(ALIAS, " ", s)
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(LEGAL, " ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def vendor_name_pairs(lines: pd.DataFrame) -> pd.DataFrame:
    """Pairs of vendor names that look like the same supplier, for a person to confirm.

    Two signals: a close spelling match after removing legal suffixes and brackets, or one name saying it was
    formerly (or is a subsidiary of) the other."""
    stats = lines.groupby("vendor").agg(lines=("line_id", "size"), spend=("line_value", "sum"))
    names = sorted(stats.index)
    norm = {n: normalize_name(n) for n in names}
    alias = {}
    for n in names:
        m = re.search(ALIAS, n.upper())
        if m:
            alias[n] = (m.group(1), normalize_name(m.group(2)))
    pairs = []
    for a, b in itertools.combinations(names, 2):
        na, nb = norm[a], norm[b]
        if not na or not nb:
            continue
        score = fuzz.token_sort_ratio(na, nb)
        reason = None
        if score >= C.NAME_MATCH_SCORE:
            reason = f"spelling match ({score:.0f})"
        else:
            for x, other in ((a, nb), (b, na)):
                if x in alias and fuzz.token_sort_ratio(alias[x][1], other) >= C.NAME_MATCH_SCORE:
                    link = "is a subsidiary of" if alias[x][0] == "SUBSIDIARY OF" else "was formerly"
                    reason = f"one name says it {link} the other"
        if reason:
            pairs.append({"vendor_a": a, "vendor_b": b, "reason": reason, "score": round(score, 1),
                          "lines_a": int(stats.at[a, "lines"]), "lines_b": int(stats.at[b, "lines"]),
                          "spend_a": float(stats.at[a, "spend"]), "spend_b": float(stats.at[b, "spend"])})
    return pd.DataFrame(pairs)


def vendor_issues(lines: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """Turn each candidate pair into one follow-up row on the smaller vendor record."""
    if pairs.empty:
        return pd.DataFrame(columns=["line_id", "po_no", "vendor", "managed_by", "fulfill_via", "rule", "issue",
                                     "field", "priority", "owner", "detail"])
    desc, field, prio, owner = RULES["R11"]
    rows = []
    for p in pairs.itertuples():
        small, big = (p.vendor_a, p.vendor_b) if p.lines_a <= p.lines_b else (p.vendor_b, p.vendor_a)
        rows.append({"line_id": pd.NA, "po_no": "", "vendor": small, "managed_by": "", "fulfill_via": "",
                     "rule": "R11", "issue": desc, "field": field, "priority": prio, "owner": owner,
                     "detail": f"Check against '{big}': {p.reason}"})
    return pd.DataFrame(rows)


def follow_up_summary(issues: pd.DataFrame, total_lines: int) -> pd.DataFrame:
    g = issues.groupby(["rule", "issue", "priority", "owner"], as_index=False).agg(records=("vendor", "size"))
    g["share_of_lines"] = g["records"] / total_lines
    order = {"High": 0, "Medium": 1, "Low": 2}
    return g.sort_values(["priority", "records"], key=lambda s: s.map(order) if s.name == "priority" else -s)
