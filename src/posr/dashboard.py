"""Single-file HTML supplier review dashboard: tiles, charts with tooltips and table views, follow-ups and checks."""
from __future__ import annotations

import html
import re

import pandas as pd

from .charts import esc, pct
from .figures import short_name

THEME = """
:root{color-scheme:light;--surface-1:#ffffff;--page:#f9f9f9;--text-primary:#191919;--text-secondary:#666666;
--grid:#e7e7e7;--axis:#c2c2c2;--series-1:#257de0;--series-2:#f47230;--neutral:#a3a3a3;--border:rgba(11,11,11,0.10);--focus:#257de0}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;--surface-1:#191919;--page:#0b0b0b;
--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#303030;--axis:#474747;--series-1:#338ced;--series-2:#e76624;--neutral:#6b6b6b;
--border:rgba(255,255,255,0.10);--focus:#338ced}}
:root[data-theme="dark"]{color-scheme:dark;--surface-1:#191919;--page:#0b0b0b;--text-primary:#efefef;--text-secondary:#9c9c9c;
--grid:#303030;--axis:#474747;--series-1:#338ced;--series-2:#e76624;--neutral:#6b6b6b;--border:rgba(255,255,255,0.10);--focus:#338ced}
"""
CSS = """
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--text-primary);font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1440px;margin:0 auto;padding:28px 28px 48px}h1{font-size:22px;margin:0 0 4px;font-weight:650}h2{font-size:15px;margin:0 0 10px;font-weight:600}
h3{font-size:13px;margin:14px 0 6px;font-weight:600;color:var(--text-secondary);text-transform:uppercase;letter-spacing:.04em}
.sub{color:var(--text-secondary);max-width:1050px;margin:0}.top{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;margin-bottom:18px}
button{font:inherit;color:var(--text-primary);background:var(--surface-1);border:1px solid var(--border);border-radius:8px;padding:6px 12px;cursor:pointer}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:12px}.card{background:var(--surface-1);border:1px solid var(--border);border-radius:12px;padding:16px 18px}
.tile .value{font-size:26px;font-weight:600;line-height:1.2}.label{color:var(--text-secondary);font-size:13px}
.note{color:var(--text-secondary);font-size:12.5px;margin-top:6px}.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:12px}.full{margin-bottom:12px}
svg.chart{width:100%;height:auto;display:block}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--text-secondary);font-weight:600}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}details{margin-top:10px}summary{cursor:pointer;font-weight:600;padding:6px 0}
#tip{position:fixed;pointer-events:none;z-index:10;background:var(--surface-1);color:var(--text-primary);border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-size:12.5px;max-width:340px;box-shadow:0 4px 16px rgba(0,0,0,.12)}
#tip strong{display:block;margin-bottom:2px}ul.defs,ul.facts{margin:6px 0 0 18px;padding:0}ul.defs li,ul.facts li{margin-bottom:5px}
@media (max-width:1100px){.kpis{grid-template-columns:repeat(3,1fr)}.grid2{grid-template-columns:1fr}}
"""
SCRIPT = """
const tip=document.getElementById('tip');
function place(x,y){const r=tip.getBoundingClientRect();let l=x+14,t=y+14;if(l+r.width>innerWidth-8)l=x-r.width-14;if(t+r.height>innerHeight-8)t=y-r.height-14;
tip.style.left=Math.max(8,l)+'px';tip.style.top=Math.max(8,t)+'px';}
function show(el,x,y){tip.replaceChildren();el.dataset.tip.split('|').forEach((line,i)=>{const d=document.createElement(i===0?'strong':'div');d.textContent=line;tip.appendChild(d);});tip.hidden=false;place(x,y);}
document.querySelectorAll('.tip').forEach(el=>{el.addEventListener('mousemove',e=>show(el,e.clientX,e.clientY));el.addEventListener('mouseleave',()=>{tip.hidden=true;});
el.addEventListener('focus',()=>{const b=el.getBoundingClientRect();show(el,b.left+b.width/2,b.top);});el.addEventListener('blur',()=>{tip.hidden=true;});});
const btn=document.getElementById('theme');btn.addEventListener('click',()=>{const root=document.documentElement;
const dark=root.dataset.theme?root.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;root.dataset.theme=dark?'light':'dark';btn.textContent=dark?'Dark mode':'Light mode';});
"""


def _strip(svg: str) -> str:
    return re.sub(r'(<g class="tip"[^>]*>)<title>.*?</title>', r"\1", svg)


def _title(svg: str) -> str:
    m = re.search(r'<title id="[^"]+-t">(.*?)</title>', svg)
    return html.unescape(m.group(1)) if m else ""


def _table(head, rows) -> str:
    th = "".join(f'<th class="{"n" if n else ""}">{esc(h)}</th>' for h, n in head)
    body = "".join("<tr>" + "".join(f'<td class="{"n" if head[i][1] else ""}">{esc(c)}</td>' for i, c in enumerate(r))
                   + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _chart(svg: str) -> str:
    return f"<h2>{esc(_title(svg))}</h2>{_strip(svg)}"



def money(v: float) -> str:
    return f"${v / 1e6:,.1f}M" if abs(v) >= 1e6 else f"${v / 1e3:,.0f}k"


def render_dashboard(out: dict, figs: dict) -> str:
    o, ref, lc, ot = out["overview"], out["references"], out["lifecycle"], out["ontime"]
    con, below, price, rv = out["concentration"], out["below"], out["price"], out["review"]
    test = ot["ocean_vs_air"]
    sc = out["scorecard"]
    fr = out["freight"].set_index("shipment_mode")
    tiles = [
        ("Vendor PO spend", money(o["direct_spend"]), f"{o['direct_pos']:,} POs, {o['direct_lines']:,} lines"),
        ("Vendors", f"{con['vendors']}", f"top 5 hold {pct(con['top5_share'])} of spend"),
        ("Delivered on time", pct(ot["overall"]["rate"]), f"95% CI {pct(ot['overall']['lo'])} to {pct(ot['overall']['hi'])}"),
        ("Median PO lead time", f"{lc['actual_lead_days_median']:.0f} days", f"90th percentile {lc['actual_lead_days_p90']:.0f} days"),
        ("Records to follow up", f"{rv['lines_flagged_high_medium']:,}", f"high or medium priority; {rv['high_rows']} high"),
        ("Data checks passed", f"{int(out['checks']['passed'].sum())} of {len(out['checks'])}", f"{o['quarantined']} rows quarantined"),
    ]
    tile_html = "".join(f'<div class="card tile"><div class="label">{esc(a)}</div><div class="value">{esc(b)}</div>'
                        f'<div class="note">{esc(c)}</div></div>' for a, b, c in tiles)
    score_rows = [[r.vendor, f"{r.lines:,}", f"{r.pos:,}", money(r.spend), pct(r.spend_share), pct(r.on_time_rate),
                   f"{pct(r.lo)} to {pct(r.hi)}", r.on_time_flag,
                   "" if r.median_days_late != r.median_days_late else f"{r.median_days_late:.0f}",
                   "" if r.freight_share != r.freight_share else pct(r.freight_share), pct(r.issue_rate)]
                  for r in sc[sc["scored"]].itertuples()]
    mode_rows = [[r.shipment_mode, f"{r.lines:,}", pct(r.late_rate), f"{pct(r.late_lo)} to {pct(r.late_hi)}"] for r in out["mode"].itertuples()]
    inco_rows = [[r.inco_term, f"{r.lines:,}", pct(r.late_rate), f"{pct(r.late_lo)} to {pct(r.late_hi)}"] for r in out["inco"].itertuples()]
    life = out["lifecycle_table"]
    life_rows = [[r.group, r.step, f"{r.lines:,}", f"{r.median_days:.0f}", f"{r.p90_days:.0f}"] for r in life.itertuples()]
    fu_rows = [[r.rule, r.issue, r.priority, r.owner, f"{r.records:,}"] for r in out["follow_up"].itertuples()]
    pair_rows = [[r.vendor_a, r.vendor_b, r.reason, f"{r.lines_a:,} / {r.lines_b:,}"] for r in out["vendor_pairs"].itertuples()]
    item_rows = [[r.item, f"{r.vendors}", f"{r.years}", money(r.spend), money(r.spend_above_low), f"{r.max_ratio:.1f}x"]
                 for r in out["price_items"].head(15).itertuples()]
    check_rows = [[r.check, r.name, "Pass" if r.passed else "Fail", r.detail] for r in out["checks"].itertuples()]
    sample = out["issues"][out["issues"]["priority"] == "High"].groupby("rule").head(2)
    sample_rows = [[("" if pd.isna(r.line_id) else f"{int(r.line_id)}"), r.po_no, r.vendor, r.issue, r.owner, r.detail] for r in sample.itertuples()]
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Purchase Order and Supplier Review</title><style>{THEME}{CSS}</style></head><body><main>
<div class="top"><div><h1>Purchase order and supplier review</h1>
<p class="sub">Real purchase order history from USAID's Supply Chain Management System: {o['raw_rows']:,} order lines shipped to {o['countries']} countries.
Supplier measures use the {o['direct_lines']:,} lines bought straight from {o['direct_vendors']} vendors; the other {o['rdc_lines']:,} lines are stock moves from
regional warehouses and are used only for record checks.</p></div>
<button id="theme" type="button">Dark mode</button></div>
<div class="kpis">{tile_html}</div>
<div class="grid2"><div class="card">{_chart(figs['spend'])}<p class="note">{con['vendors_to_80pct']} vendors make up 80% of spend; the largest, {esc(con['top_vendor'])}, holds {pct(con['top_vendor_share'])}.</p></div>
<div class="card"><h2>What the review found</h2><ul class="facts">
<li><b>Spend is concentrated and the biggest vendors are the least reliable.</b> {', '.join(esc(short_name(v)) for v in below['vendors'])} hold {pct(below['spend_share'])} of spend
and are the only vendors whose on-time rate is clearly below the {pct(ot['overall']['rate'])} average (their whole 95% interval sits below it).</li>
<li><b>Ocean freight is late {test['risk_ratio']:.1f} times as often as air</b>: {pct(test['rate_exposed'])} vs {pct(test['rate_unexposed'])} of lines (chi-squared {test['chi2']:.0f}, p &lt; 0.001),
but costs far less to move: freight is {pct(fr.loc['Ocean','weighted_share'])} of goods value by ocean vs {pct(fr.loc['Air','weighted_share'])} by air.</li>
<li><b>Freight is recorded once per shipment.</b> {ref['reference_lines']:,} lines say "see line X" instead of a value. Copying that value onto every line would have
overstated freight by {pct(ref['naive_overstatement'], 0)}; the review keeps it on one line per shipment.</li>
<li><b>Price gaps:</b> for {price['items']} items bought from two or more vendors in the same year, {money(price['spend_above_low'])} ({pct(price['share_above_low'])}) was spent above the
lowest price paid that year. Treat it as an upper bound: terms, timing and quantities differ.</li>
<li><b>{rv['lines_flagged_high_medium']:,} records need a high or medium priority follow-up</b>, from POs sent after delivery to missing shipment modes, plus {rv['vendor_pairs']} possible
duplicate vendor records to confirm.</li></ul></div></div>
<div class="card full">{_chart(figs['vendor_on_time'])}<details><summary>Supplier scorecard (table view)</summary>{_table([("Vendor", False), ("Lines", True), ("POs", True), ("Spend", True), ("Share", True), ("On time", True), ("95% CI", True), ("Compared with overall", False), ("Median days late", True), ("Freight share", True), ("Lines with issues", True)], score_rows)}</details></div>
<div class="grid2"><div class="card">{_chart(figs['late_by_mode'])}<details><summary>Table view</summary>{_table([("Mode", False), ("Lines", True), ("Late", True), ("95% CI", True)], mode_rows)}
<h3>By delivery term (INCO)</h3>{_table([("Term", False), ("Lines", True), ("Late", True), ("95% CI", True)], inco_rows)}</details></div>
<div class="card">{_chart(figs['lifecycle'])}<p class="note">{lc['excluded_order_lines']} lines with impossible date order (rules R09, R10, R12) are left out of these times.</p>
<details><summary>Table view by product group and mode</summary>{_table([("Group", False), ("Step", False), ("Lines", True), ("Median", True), ("90th pct", True)], life_rows)}</details></div></div>
<div class="grid2"><div class="card">{_chart(figs['follow_up'])}<details><summary>All rules</summary>{_table([("Rule", False), ("Issue", False), ("Priority", False), ("Owner", False), ("Records", True)], fu_rows)}</details></div>
<div class="card"><h2>Follow-up list, two high priority examples per rule</h2>{_table([("Line", True), ("PO", False), ("Vendor", False), ("Issue", False), ("Owner", False), ("Detail", False)], sample_rows)}
<p class="note">The full list of {rv['issue_rows']:,} rows is in follow_up_list.csv and the Follow_Up_Tracker sheet of the workbook.</p>
<h3>Possible duplicate vendor records</h3>{_table([("Vendor A", False), ("Vendor B", False), ("Why flagged", False), ("Lines A / B", True)], pair_rows)}</div></div>
<div class="card full">{_chart(figs['price_gap'])}<details><summary>Table view, top 15 items</summary>{_table([("Item", False), ("Vendors", True), ("Years", True), ("Spend compared", True), ("Above lowest", True), ("Widest price ratio", True)], item_rows)}</details></div>
<div class="card full"><h2>Data checks</h2>{_table([("Id", False), ("Check", False), ("Status", False), ("Observed", False)], check_rows)}</div>
<div class="card full"><h2>Definitions</h2><ul class="defs">
<li><b>Vendor PO line</b>: a "Direct Drop" line, bought from a vendor and shipped straight to the country. <b>Spend</b>: line item value in US dollars.</li>
<li><b>On time</b>: delivered on or before the scheduled delivery date. <b>Clearly below overall</b>: the vendor's 95% Wilson interval sits entirely below the overall rate.</li>
<li><b>Lead time</b>: PO sent to vendor to delivery. <b>Record lag</b>: delivery to the date it was recorded in the system.</li>
<li><b>Freight share</b>: shipment freight over shipment goods value, only for shipments where every line has a freight value or points at one.</li>
<li><b>Spend above lowest</b>: for each item and year with two or more vendors, quantity times the gap between a vendor's average pack price and the lowest one.</li></ul></div>
</main><div id="tip" role="tooltip" hidden></div><script>{SCRIPT}</script></body></html>
"""
