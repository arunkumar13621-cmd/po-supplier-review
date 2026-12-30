"""Supplier review numbers: spend concentration, on-time delivery, lifecycle times, freight and price spread."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from .stats import median_p90, two_by_two, wilson
from .warehouse import df as q

ORDER_RULES = ("R09", "R10", "R12")   # lines with an impossible date order are left out of lifecycle times


def overview(lines: pd.DataFrame, raw_rows: int, quarantined: int) -> dict:
    d = lines[lines["fulfill_via"] == C.DIRECT]
    return {
        "raw_rows": raw_rows, "lines": len(lines), "quarantined": quarantined,
        "direct_lines": len(d), "rdc_lines": int((lines["fulfill_via"] == C.RDC).sum()),
        "direct_pos": int(d["po_no"].nunique()), "direct_vendors": int(d["vendor"].nunique()),
        "direct_spend": float(d["line_value"].sum()), "all_spend": float(lines["line_value"].sum()),
        "countries": int(d["country"].nunique()), "items": int(d["item"].nunique()),
        "first_year": int(lines["scheduled"].dt.year.min()), "last_year": int(lines["delivered"].dt.year.max()),
    }


def placeholders(lines: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for field in ("pq_status", "po_status", "weight_status", "freight_status"):
        for status, n in lines[field].value_counts().items():
            rows.append({"field": field.replace("_status", ""), "status": status, "lines": int(n)})
    return pd.DataFrame(rows)


def references(lines: pd.DataFrame, shipments: pd.DataFrame, naive_total: float) -> dict:
    refs = lines["freight_status"].eq("REFERENCE")
    correct = float(lines["freight_usd"].sum())
    return {
        "reference_lines": int(refs.sum()),
        "references_found": int(lines.loc[refs, "freight_ref_found"].sum()),
        "references_same_shipment": int(lines.loc[refs, "freight_ref_same_shipment"].sum()),
        "freight_total_correct": correct, "freight_total_naive": naive_total,
        "naive_overstatement": naive_total / correct - 1,
        "shipments": len(shipments), "shipments_freight_known": int(shipments["freight_known"].sum()),
        "direct_shipments": int((shipments["fulfill_via"] == C.DIRECT).sum()),
        "direct_shipments_freight_known": int((shipments["freight_known"] & (shipments["fulfill_via"] == C.DIRECT)).sum()),
    }


def lifecycle(con, issues: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    lc = q(con, "SELECT * FROM po_lifecycle")
    bad = set(issues.loc[issues["rule"].isin(ORDER_RULES), "line_id"].dropna().astype(int))
    clean = lc[~lc["line_id"].isin(bad)]
    steps = {"quote_to_po_days": "Price quote to PO", "planned_lead_days": "PO to scheduled delivery",
             "actual_lead_days": "PO to actual delivery", "record_lag_days": "Delivery to record update"}
    rows = []
    for group_col in (None, "product_group", "shipment_mode"):
        groups = [("All vendor POs", clean)] if group_col is None else list(clean.groupby(group_col, dropna=False))
        for name, g in groups:
            if len(g) < 30:
                continue
            for col, label in steps.items():
                if g[col].notna().sum() < 30:
                    continue
                med, p90 = median_p90(g[col])
                rows.append({"group_by": group_col or "all", "group": "Missing" if pd.isna(name) else name,
                             "step": label, "lines": int(g[col].notna().sum()), "median_days": med, "p90_days": p90})
    table = pd.DataFrame(rows)
    allrow = table[table["group_by"] == "all"].set_index("step")
    summary = {"excluded_order_lines": len(bad), "lines_measured": len(clean),
               **{f"{k}_median": float(allrow.loc[v, "median_days"]) for k, v in steps.items()},
               **{f"{k}_p90": float(allrow.loc[v, "p90_days"]) for k, v in steps.items()}}
    late = lc[lc["slip_days"] > 0]["slip_days"]
    summary.update({"late_lines": int((lc["slip_days"] > 0).sum()), "early_lines": int((lc["slip_days"] < 0).sum()),
                    "median_days_late": float(late.median())})
    return table, summary


def on_time(con) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    lc = q(con, "SELECT vendor, shipment_mode, inco_term, on_time FROM po_lifecycle")
    n, k = len(lc), int(lc["on_time"].sum())
    lo, hi = wilson(k, n)
    overall = {"lines": n, "on_time": k, "rate": k / n, "lo": lo, "hi": hi}

    def by(col, min_n=30):
        rows = []
        for name, g in lc.groupby(col, dropna=False):
            if len(g) < min_n:
                continue
            kk = int(g["on_time"].sum())
            a, b = wilson(kk, len(g))
            rows.append({col: "Missing" if pd.isna(name) else name, "lines": len(g), "on_time": kk,
                         "rate": kk / len(g), "lo": a, "hi": b, "late_rate": 1 - kk / len(g),
                         "late_lo": 1 - b, "late_hi": 1 - a})
        return pd.DataFrame(rows)

    mode, inco = by("shipment_mode"), by("inco_term")
    ocean = lc[lc["shipment_mode"] == "Ocean"]
    air = lc[lc["shipment_mode"] == "Air"]
    test = two_by_two(int((~ocean["on_time"]).sum()), int(ocean["on_time"].sum()),
                      int((~air["on_time"]).sum()), int(air["on_time"].sum()))
    return mode, inco, {"overall": overall, "ocean_vs_air": test}


def scorecard(con, overall_rate: float) -> pd.DataFrame:
    sc = q(con, "SELECT * FROM supplier_scorecard")
    sc["lo"], sc["hi"] = zip(*[wilson(int(k), int(n)) for k, n in zip(sc["on_time_lines"], sc["lines"])])
    sc["scored"] = sc["lines"] >= C.MIN_VENDOR_LINES
    sc["on_time_flag"] = np.select(
        [~sc["scored"], sc["hi"] < overall_rate, sc["lo"] > overall_rate],
        ["Too few lines to score", "Below overall", "Above overall"], "In line with overall")
    sc["issue_rate"] = sc["lines_with_issue"] / sc["lines"]
    sc["cum_share"] = sc["spend_share"].cumsum()
    return sc


def concentration(sc: pd.DataFrame) -> dict:
    return {"vendors": len(sc), "top5_share": float(sc["spend_share"].head(5).sum()),
            "top10_share": float(sc["spend_share"].head(10).sum()),
            "vendors_to_80pct": int((sc["cum_share"] < 0.8).sum() + 1),
            "top_vendor": sc.iloc[0]["vendor"], "top_vendor_share": float(sc.iloc[0]["spend_share"])}


def below_overall(sc: pd.DataFrame) -> dict:
    below = sc[sc["on_time_flag"] == "Below overall"]
    return {"vendors": below["vendor"].tolist(), "count": len(below),
            "spend_share": float(below["spend_share"].sum()), "lines": int(below["lines"].sum()),
            "late_lines": int((below["lines"] - below["on_time_lines"]).sum())}


def freight_by(con) -> pd.DataFrame:
    return q(con, """
        SELECT coalesce(shipment_mode, 'Missing') AS shipment_mode, count(*) AS shipments,
               sum(freight_usd) / sum(goods_value) AS weighted_share,
               median(freight_usd / goods_value) AS median_share
        FROM shipments
        WHERE freight_known AND fulfill_via = 'Direct Drop' AND goods_value > 0
        GROUP BY 1 HAVING count(*) >= 30 ORDER BY weighted_share""")


def price_spread(con) -> tuple[pd.DataFrame, dict]:
    pb = q(con, "SELECT * FROM price_benchmark")
    items = (pb.groupby("item", as_index=False)
               .agg(years=("yr", "nunique"), vendors=("vendor", "nunique"), spend=("spend", "sum"),
                    spend_above_low=("spend_above_low", "sum"), max_ratio=("high_price", "max"))
               .sort_values("spend_above_low", ascending=False))
    ratio = pb.groupby(["item", "yr"]).apply(lambda g: g["high_price"].iloc[0] / g["low_price"].iloc[0],
                                             include_groups=False)
    items["max_ratio"] = items["item"].map(ratio.groupby(level=0).max())
    total = float(pb["spend_above_low"].sum())
    summary = {"item_years": int(pb.groupby(["item", "yr"]).ngroups), "items": int(pb["item"].nunique()),
               "spend_compared": float(pb["spend"].sum()), "spend_above_low": total,
               "share_above_low": total / float(pb["spend"].sum()),
               "top5_items_share_of_gap": float(items["spend_above_low"].head(5).sum() / total),
               "median_ratio": float(ratio.median())}
    return items, summary
