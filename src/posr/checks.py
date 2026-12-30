"""Data checks run on every load. Each returns pass/fail with the numbers behind it."""
from __future__ import annotations

import pandas as pd

from . import config as C


def run_checks(*, manifest: dict, raw: pd.DataFrame, lines: pd.DataFrame, quarantine: pd.DataFrame,
               shipments: pd.DataFrame, issues: pd.DataFrame, scorecard: pd.DataFrame, counts: dict,
               raw_checksum: str) -> pd.DataFrame:
    raw_value = pd.to_numeric(raw["line_value"], errors="coerce").sum()
    direct = lines[lines["fulfill_via"] == C.DIRECT]
    refs = lines[lines["freight_status"] == "REFERENCE"]
    statuses = pd.concat([lines[c] for c in ("pq_status", "po_status", "weight_status", "freight_status",
                                             "scheduled_status", "delivered_status", "recorded_status")])
    price_gap = ((lines["pack_price"] * lines["qty"] - lines["line_value"]).abs()
                 / lines["line_value"].clip(lower=1))
    known = shipments[shipments["freight_known"]]
    line_freight_known = lines[lines["shipment_no"].isin(known["shipment_no"])]["freight_usd"].sum()
    rdc = lines[lines["fulfill_via"] == C.RDC]

    def row(cid, name, ok, detail):
        return {"check": cid, "name": name, "passed": bool(ok), "detail": detail}

    rows = [
        row("C01", "Raw file checksum matches the manifest", raw_checksum == manifest["sha256"], raw_checksum[:16]),
        row("C02", "Row count matches the manifest", len(raw) == manifest["rows"], f"{len(raw):,} rows"),
        row("C03", "All source columns present", set(C.COLUMNS.values()) <= set(raw.columns), f"{len(C.COLUMNS)} columns"),
        row("C04", "No duplicate line ids", not lines["line_id"].duplicated().any(), "line_id is unique"),
        row("C05", "Every raw row is loaded or quarantined", len(lines) + len(quarantine) == len(raw),
            f"{len(lines):,} loaded + {len(quarantine)} quarantined = {len(raw):,}"),
        row("C06", "Every date, weight and freight value parsed or mapped to a status",
            not statuses.isin(["UNPARSED", "UNKNOWN", "BLANK"]).any(),
            f"{int(statuses.isin(['UNPARSED', 'UNKNOWN', 'BLANK']).sum())} unmapped values"),
        row("C07", "Every freight and weight reference points at a line on the same shipment",
            bool(refs["freight_ref_same_shipment"].all() and lines.loc[lines["weight_status"] == "REFERENCE", "weight_ref_same_shipment"].all()),
            f"{len(refs):,} references checked"),
        row("C08", "At most one freight amount per shipment", bool((shipments["value_lines"] <= 1).all()),
            f"{len(shipments):,} shipments"),
        row("C09", "Pack price x quantity matches line value within 1%", bool((price_gap <= 0.01).all()),
            f"largest gap {price_gap.max():.4%}"),
        row("C10", "Total line value in the warehouse equals the raw file",
            abs(lines["line_value"].sum() - raw_value) < 0.01, f"${raw_value:,.2f}"),
        row("C11", "Supplier scorecard adds up to all vendor PO lines and spend",
            int(scorecard["lines"].sum()) == len(direct) and abs(scorecard["spend"].sum() - direct["line_value"].sum()) < 0.01,
            f"{int(scorecard['lines'].sum()):,} lines, ${scorecard['spend'].sum():,.0f}"),
        row("C12", "Shipment freight equals the line freight it came from (no double count)",
            abs(known["freight_usd"].sum() - line_freight_known) < 0.01, f"${known['freight_usd'].sum():,.2f}"),
        row("C13", "Stock moves from distribution centres carry no vendor PO date",
            bool(rdc["po_status"].eq("FROM_RDC").all()), f"{len(rdc):,} lines"),
        row("C14", "Every follow-up row has a rule, priority and owner",
            bool(issues[["rule", "priority", "owner"]].notna().all().all() and issues["owner"].ne("").all()),
            f"{len(issues):,} rows"),
        row("C15", "Warehouse tables hold every row",
            counts == {"po_lines": len(lines), "shipments": len(shipments), "issues": len(issues)},
            ", ".join(f"{k} {v:,}" for k, v in counts.items())),
    ]
    return pd.DataFrame(rows)
