"""All charts for the dashboard and the report, built from the pipeline output."""
from __future__ import annotations

import re

from . import charts as ch
from . import config as C
from .review import LEGAL


def short_name(vendor: str) -> str:
    s = re.sub(r"\(.*?\)?$", "", vendor)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(LEGAL, "", s.upper())
    s = re.sub(r"[,.]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().title()
    return re.sub(r"\s*&$", "", s.replace("Biotech Plc", "Biotech")).strip()


def item_label(item: str) -> str:
    parts = [p.strip() for p in item.split(",")]
    label = parts[0] if len(parts[0]) >= 12 or len(parts) == 1 else f"{parts[0]} {parts[1]}"
    return label if len(label) <= 40 else label[:38] + "..."


def money(v: float) -> str:
    return f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}k"


def build(out: dict) -> dict[str, str]:
    sc = out["scorecard"]
    figs = {}

    top = sc.head(10)
    figs["spend"] = ch.hbar_simple(
        [{"label": short_name(r.vendor), "value": r.spend_share,
          "tip": [r.vendor, f"Spend {money(r.spend)}", f"Share {ch.pct(r.spend_share)}", f"{r.pos:,} POs, {r.lines:,} lines"]}
         for r in top.itertuples()],
        cid="spend", title="Share of vendor PO spend, top 10 vendors",
        desc="Horizontal bars: each vendor's share of direct-drop purchase order spend.",
        value_fmt=lambda v: ch.pct(v), axis_fmt=lambda v: ch.pct(v, 0), axis_title="Share of vendor PO spend")

    scored = sc[sc["scored"]].sort_values("spend", ascending=False)
    overall = out["ontime"]["overall"]["rate"]
    figs["vendor_on_time"] = ch.dot_interval(
        [{"label": short_name(r.vendor)[:22], "value": r.on_time_rate, "lo": r.lo, "hi": r.hi,
          "group": "Clearly below overall" if r.on_time_flag == "Below overall" else "Not clearly below",
          "tip": [r.vendor, f"On time {ch.pct(r.on_time_rate)} of {r.lines:,} lines",
                  f"95% interval {ch.pct(r.lo)} to {ch.pct(r.hi)}", f"Spend share {ch.pct(r.spend_share)}"]}
         for r in scored.itertuples()],
        cid="vendor_on_time", title=f"On-time delivery by vendor (vendors with {C.MIN_VENDOR_LINES}+ PO lines)",
        desc="Dots with 95% intervals: share of PO lines delivered on or before the scheduled date, by vendor, largest spend first.",
        ref_value=overall, ref_label=f"All vendor POs {ch.pct(overall)}",
        groups=[("Clearly below overall", "s2"), ("Not clearly below", "s1")], axis_title="Lines delivered on or before the scheduled date",
        x_range=(0.75, 1.0), width=980)

    mode = out["mode"][out["mode"]["shipment_mode"] != "Missing"].sort_values("late_rate", ascending=False)
    figs["late_by_mode"] = ch.hbar_interval(
        [{"label": r.shipment_mode, "value": r.late_rate, "lo": r.late_lo, "hi": r.late_hi,
          "tip": [r.shipment_mode, f"Late {ch.pct(r.late_rate)} of {r.lines:,} lines", f"95% interval {ch.pct(r.late_lo)} to {ch.pct(r.late_hi)}"]}
         for r in mode.itertuples()],
        cid="late_by_mode", title="Late PO lines by shipment mode",
        desc="Horizontal bars with 95% intervals: share of vendor PO lines delivered after the scheduled date.",
        value_fmt=lambda v: ch.pct(v), axis_fmt=lambda v: ch.pct(v, 0), ref_value=1 - overall,
        ref_label=f"All vendor POs {ch.pct(1 - overall)}", axis_title="Lines delivered after the scheduled date")

    fu = out["follow_up"]
    fu = fu[fu["priority"] != "Low"].sort_values("records", ascending=False)
    figs["follow_up"] = ch.hbar_simple(
        [{"label": f"{r.rule} {r.issue[:46]}{'...' if len(r.issue) > 46 else ''}", "value": r.records,
          "tip": [r.issue, f"{r.records:,} records", f"Priority {r.priority}", f"Owner: {r.owner}"]}
         for r in fu.itertuples()],
        cid="follow_up", title="Records to follow up, high and medium priority",
        desc="Horizontal bars: number of records failing each high or medium priority rule.",
        value_fmt=lambda v: f"{v:,.0f}", axis_fmt=lambda v: f"{v:,.0f}", axis_title="Records", width=760)

    items = out["price_items"].head(8)
    figs["price_gap"] = ch.hbar_simple(
        [{"label": item_label(r.item), "value": r.spend_above_low / 1e6,
          "tip": [r.item, f"Spend above lowest price {money(r.spend_above_low)}", f"Spend compared {money(r.spend)}",
                  f"{r.vendors} vendors over {r.years} years"]}
         for r in items.itertuples()],
        cid="price_gap", title="Spend above the lowest price paid that year, top 8 items",
        desc="Horizontal bars: for items bought from two or more vendors in the same year, spend above the lowest average price.",
        value_fmt=lambda v: f"${v:,.1f}M", axis_fmt=lambda v: f"${v:,.0f}M", axis_title="US dollars (millions), upper bound")

    lt = out["lifecycle_table"]
    allr = lt[lt["group_by"] == "all"]
    figs["lifecycle"] = ch.paired_hbar(
        [{"label": r.step, "a": r.median_days, "b": r.p90_days,
          "tip": [r.step, f"Median {r.median_days:.0f} days", f"90th percentile {r.p90_days:.0f} days", f"{r.lines:,} lines"]}
         for r in allr.itertuples()],
        cid="lifecycle", title="Purchase order lifecycle, days per step",
        desc="Paired bars: median and 90th percentile days for each step of the vendor PO lifecycle.",
        series=("Median", "90th percentile"), axis_title="Days", value_fmt=lambda v: f"{v:.0f}", axis_fmt=lambda v: f"{v:.0f}")

    for name, svg in figs.items():
        (C.CHARTS / f"{name}.svg").write_text(svg)
    return figs
