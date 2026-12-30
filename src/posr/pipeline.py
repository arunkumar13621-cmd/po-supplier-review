"""Run the whole project: load, check, review, analyse, and write every output to results/."""
from __future__ import annotations

import json

import pandas as pd

from . import analysis as A
from . import config as C
from . import load as L
from . import review as R
from . import warehouse as W
from .checks import run_checks


def build(write: bool = True) -> dict:
    manifest = L.verify_raw()
    raw = L.read_raw()
    lines, quarantine = L.standardize(raw)
    lines = L.resolve_references(lines)
    shipments = L.shipment_freight(lines)

    pairs = R.vendor_name_pairs(lines)
    issues = pd.concat([R.line_issues(lines), R.vendor_issues(lines, pairs)], ignore_index=True)

    if write and C.WAREHOUSE.exists():
        C.WAREHOUSE.unlink()
    con = W.connect(C.WAREHOUSE if write else None)
    counts = W.load(con, lines, shipments, issues)

    lifecycle_table, lifecycle = A.lifecycle(con, issues)
    mode, inco, ontime = A.on_time(con)
    sc = A.scorecard(con, ontime["overall"]["rate"])
    items, price = A.price_spread(con)
    follow = R.follow_up_summary(issues, len(lines))
    checks = run_checks(manifest=manifest, raw=raw, lines=lines, quarantine=quarantine, shipments=shipments,
                        issues=issues, scorecard=sc, counts=counts, raw_checksum=L.sha256(C.RAW_FILE))

    line_issue = issues.dropna(subset=["line_id"])
    out = {
        "overview": A.overview(lines, len(raw), len(quarantine)),
        "placeholders": A.placeholders(lines),
        "references": A.references(lines, shipments, L.naive_freight_total(lines)),
        "lifecycle_table": lifecycle_table, "lifecycle": lifecycle,
        "mode": mode, "inco": inco, "ontime": ontime,
        "scorecard": sc, "concentration": A.concentration(sc), "below": A.below_overall(sc),
        "freight": A.freight_by(con), "price_items": items, "price": price,
        "issues": issues, "follow_up": follow, "vendor_pairs": pairs, "checks": checks,
        "review": {
            "issue_rows": len(issues), "line_issue_rows": len(line_issue),
            "lines_flagged": int(line_issue["line_id"].nunique()),
            "lines_flagged_high_medium": int(line_issue.loc[line_issue["priority"] != "Low", "line_id"].nunique()),
            "high_rows": int((issues["priority"] == "High").sum()),
            "vendor_pairs": len(pairs), "rules": len(R.RULES),
        },
        "quarantine": quarantine, "counts": counts,
        "lines": lines, "shipments": shipments,
    }
    con.close()
    if write:
        write_outputs(out)
    return out


def _jsonable(x):
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if hasattr(x, "item"):
        return x.item()
    return x


def write_outputs(out: dict) -> None:
    C.RESULTS.mkdir(exist_ok=True)
    C.CHARTS.mkdir(exist_ok=True)
    tables = {
        "supplier_scorecard.csv": out["scorecard"], "lifecycle_times.csv": out["lifecycle_table"],
        "on_time_by_mode.csv": out["mode"], "on_time_by_inco_term.csv": out["inco"],
        "freight_share_by_mode.csv": out["freight"], "price_spread_by_item.csv": out["price_items"],
        "follow_up_list.csv": out["issues"], "follow_up_summary.csv": out["follow_up"],
        "vendor_name_pairs.csv": out["vendor_pairs"], "data_checks.csv": out["checks"],
        "placeholder_status.csv": out["placeholders"], "quarantine.csv": out["quarantine"],
    }
    for name, df in tables.items():
        df.to_csv(C.RESULTS / name, index=False)
    summary = {k: out[k] for k in ("overview", "references", "lifecycle", "ontime", "concentration", "below",
                                   "price", "review", "counts")}
    summary["checks_passed"] = int(out["checks"]["passed"].sum())
    summary["checks_total"] = len(out["checks"])
    (C.RESULTS / "summary.json").write_text(json.dumps(_jsonable(summary), indent=2, default=str))
