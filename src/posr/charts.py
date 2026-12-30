"""Hand-built SVG charts shared by the dashboard and the report.

Colours come from CSS variables with light-mode fallbacks, so an SVG file
opens on its own and the dashboard can switch to dark mode. Every data mark
carries a tooltip (data-tip for the dashboard, <title> for any viewer).
"""
from __future__ import annotations

import html
import math

FONT = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif'
CHAR_W = 6.6          # rough width of one 12px character, used to keep labels inside the frame

STYLE = f"""<style>
.t{{font:12px {FONT};fill:var(--text-secondary,#666666)}}
.t1{{font:13px {FONT};fill:var(--text-primary,#191919)}}
.tb{{font:600 12px {FONT};fill:var(--text-primary,#191919)}}
.grid{{stroke:var(--grid,#e7e7e7);stroke-width:1}}
.axis{{stroke:var(--axis,#c2c2c2);stroke-width:1}}
.ref{{stroke:var(--text-secondary,#666666);stroke-width:1.5;stroke-dasharray:6 4;fill:none}}
.whisk{{stroke:var(--text-secondary,#666666);stroke-width:1.5}}
.s1{{fill:var(--series-1,#257de0)}}
.s2{{fill:var(--series-2,#f47230)}}
.sn{{fill:var(--neutral,#a3a3a3)}}
.l1{{stroke:var(--series-1,#257de0);stroke-width:2;fill:none;stroke-linejoin:round;stroke-linecap:round}}
.l2{{stroke:var(--series-2,#f47230);stroke-width:2;fill:none;stroke-linecap:round}}
.ln{{stroke:var(--neutral,#a3a3a3);stroke-width:2;fill:none;stroke-linejoin:round;stroke-linecap:round}}
.band{{fill:var(--series-1,#257de0);fill-opacity:0.10}}
.ring{{stroke:var(--surface-1,#ffffff);stroke-width:2}}
.hit{{fill:transparent}}
.tip:focus{{outline:2px solid var(--focus,#257de0);outline-offset:1px}}
</style>"""


def esc(text) -> str:
    return html.escape(str(text), quote=True)


def pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"


def ticks(vmax: float, target: int = 5) -> list[float]:
    raw = vmax / target
    exp = 10 ** math.floor(math.log10(raw))
    step = next(m * exp for m in (1, 2, 2.5, 5, 10) if raw <= m * exp)
    top = math.ceil(vmax / step - 1e-9) * step
    return [round(i * step, 10) for i in range(int(round(top / step)) + 1)]


def _open(w: int, h: int, title: str, desc: str, cid: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-labelledby="{cid}-t {cid}-d" class="chart" style="max-width:{w}px">'
            f'<title id="{cid}-t">{esc(title)}</title><desc id="{cid}-d">{esc(desc)}</desc>{STYLE}')


def _tip_attrs(lines: list[str]) -> str:
    return f'class="tip" tabindex="0" data-tip="{esc("|".join(lines))}"'


def _hbar_path(x0: float, x1: float, y: float, h: float, r: float = 4) -> str:
    """Bar from the baseline x0 to x1, square at the baseline, rounded at the data end."""
    if x1 - x0 < r:
        return f"M{x0:.1f},{y:.1f}H{x1:.1f}V{y + h:.1f}H{x0:.1f}Z"
    return (f"M{x0:.1f},{y:.1f}H{x1 - r:.1f}A{r},{r} 0 0 1 {x1:.1f},{y + r:.1f}"
            f"V{y + h - r:.1f}A{r},{r} 0 0 1 {x1 - r:.1f},{y + h:.1f}H{x0:.1f}Z")


def _col_path(x: float, w: float, y_base: float, y_top: float, r: float = 4) -> str:
    if y_base - y_top < r:
        return f"M{x:.1f},{y_base:.1f}V{y_top:.1f}H{x + w:.1f}V{y_base:.1f}Z"
    return (f"M{x:.1f},{y_base:.1f}V{y_top + r:.1f}A{r},{r} 0 0 1 {x + r:.1f},{y_top:.1f}"
            f"H{x + w - r:.1f}A{r},{r} 0 0 1 {x + w:.1f},{y_top + r:.1f}V{y_base:.1f}Z")


def hbar_interval(rows: list[dict], *, cid: str, title: str, desc: str, value_fmt, axis_fmt,
                  ref_value: float, ref_label: str, axis_title: str, width: int = 680) -> str:
    """Horizontal bars with a 95% interval whisker and a dashed reference line.

    rows: dicts with label, value, lo, hi, tip (list of tooltip lines)."""
    label_w = max(len(r["label"]) for r in rows) * 7.2 + 16
    right = 64
    top, row_h, bar_h = 30, 34, 18
    plot_w = width - label_w - right
    height = top + row_h * len(rows) + 46
    vmax = max(max(r["hi"] for r in rows), ref_value) * 1.04
    tk = ticks(vmax)
    xmax = tk[-1]
    sx = lambda v: label_w + plot_w * v / xmax
    out = [_open(width, height, title, desc, cid)]
    base_y = top + row_h * len(rows)
    for t in tk:
        out.append(f'<line class="grid" x1="{sx(t):.1f}" y1="{top - 6}" x2="{sx(t):.1f}" y2="{base_y}"/>')
        out.append(f'<text class="t" x="{sx(t):.1f}" y="{base_y + 16}" text-anchor="middle">{esc(axis_fmt(t))}</text>')
    out.append(f'<text class="t" x="{label_w + plot_w / 2:.1f}" y="{base_y + 36}" text-anchor="middle">{esc(axis_title)}</text>')
    for i, r in enumerate(rows):
        y = top + i * row_h + (row_h - bar_h) / 2
        cy = y + bar_h / 2
        out.append(f'<g {_tip_attrs(r["tip"])}><title>{esc(" | ".join(r["tip"]))}</title>'
                   f'<rect class="hit" x="0" y="{top + i * row_h:.1f}" width="{width}" height="{row_h}"/>'
                   f'<path class="s1" d="{_hbar_path(sx(0), sx(r["value"]), y, bar_h)}"/>'
                   f'<line class="whisk" x1="{sx(r["lo"]):.1f}" y1="{cy:.1f}" x2="{sx(r["hi"]):.1f}" y2="{cy:.1f}"/>'
                   f'<line class="whisk" x1="{sx(r["lo"]):.1f}" y1="{cy - 5:.1f}" x2="{sx(r["lo"]):.1f}" y2="{cy + 5:.1f}"/>'
                   f'<line class="whisk" x1="{sx(r["hi"]):.1f}" y1="{cy - 5:.1f}" x2="{sx(r["hi"]):.1f}" y2="{cy + 5:.1f}"/>'
                   f'</g>')
        out.append(f'<text class="t1" x="{label_w - 10:.1f}" y="{cy + 4.5:.1f}" text-anchor="end">{esc(r["label"])}</text>')
        out.append(f'<text class="tb" x="{sx(r["hi"]) + 7:.1f}" y="{cy + 4.5:.1f}">{esc(value_fmt(r["value"]))}</text>')
    out.append(f'<line class="axis" x1="{sx(0):.1f}" y1="{top - 6}" x2="{sx(0):.1f}" y2="{base_y}"/>')
    out.append(f'<line class="ref" x1="{sx(ref_value):.1f}" y1="{top - 10}" x2="{sx(ref_value):.1f}" y2="{base_y}"/>')
    anchor = "end" if sx(ref_value) > label_w + plot_w * 0.6 else "start"
    nudge = -5 if anchor == "end" else 5
    out.append(f'<text class="t" x="{sx(ref_value) + nudge:.1f}" y="{top - 14}" text-anchor="{anchor}">{esc(ref_label)}</text>')
    out.append("</svg>")
    return "".join(out)


def dot_interval(rows: list[dict], *, cid: str, title: str, desc: str, ref_value: float, ref_label: str,
                 groups: list[tuple[str, str]], axis_title: str, width: int = 680,
                 x_range: tuple[float, float] | None = None, step: float = 0.05) -> str:
    """One row per item: interval line plus a dot, coloured by group, with a legend.

    rows: dicts with label, value, lo, hi, group, tip. groups: (name, css class) in legend order."""
    label_w, right, top, row_h = 150, 30, 52, 17
    plot_w = width - label_w - right
    height = top + row_h * len(rows) + 46
    if x_range:
        x0, x1 = x_range
        tk = [round(x0 + i * step, 10) for i in range(int(round((x1 - x0) / step)) + 1)]
    else:
        tk = ticks(max(max(r["hi"] for r in rows), ref_value) * 1.02, 5)
        x0, x1 = 0.0, tk[-1]
    sx = lambda v: label_w + plot_w * (max(x0, v) - x0) / (x1 - x0)
    line_cls = {"s1": "l1", "s2": "l2", "sn": "ln"}
    out = [_open(width, height, title, desc, cid)]
    x = label_w
    for name, cls in groups:
        out.append(f'<circle class="{cls}" cx="{x + 5}" cy="14" r="5"/>'
                   f'<text class="t" x="{x + 15}" y="18">{esc(name)}</text>')
        x += 15 + len(name) * CHAR_W + 22
    base_y = top + row_h * len(rows)
    for t in tk:
        out.append(f'<line class="grid" x1="{sx(t):.1f}" y1="{top - 6}" x2="{sx(t):.1f}" y2="{base_y}"/>')
        out.append(f'<text class="t" x="{sx(t):.1f}" y="{base_y + 16}" text-anchor="middle">{esc(pct(t, 0))}</text>')
    out.append(f'<line class="ref" x1="{sx(ref_value):.1f}" y1="{top - 10}" x2="{sx(ref_value):.1f}" y2="{base_y}"/>')
    out.append(f'<text class="t" x="{sx(ref_value) + 5:.1f}" y="{top - 14}">{esc(ref_label)}</text>')
    for i, r in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        cls = dict(groups)[r["group"]]
        out.append(f'<g {_tip_attrs(r["tip"])}><title>{esc(" | ".join(r["tip"]))}</title>'
                   f'<rect class="hit" x="0" y="{cy - row_h / 2:.1f}" width="{width}" height="{row_h}"/>'
                   f'<line class="{line_cls[cls]}" x1="{sx(r["lo"]):.1f}" y1="{cy:.1f}" x2="{sx(r["hi"]):.1f}" y2="{cy:.1f}"/>'
                   f'<circle class="{cls} ring" cx="{sx(r["value"]):.1f}" cy="{cy:.1f}" r="4.5"/></g>')
        out.append(f'<text class="t" x="{label_w - 10}" y="{cy + 4:.1f}" text-anchor="end">{esc(r["label"])}</text>')
    out.append(f'<text class="t" x="{label_w + plot_w / 2:.1f}" y="{base_y + 36}" text-anchor="middle">{esc(axis_title)}</text>')
    out.append("</svg>")
    return "".join(out)


def columns(rows: list[dict], *, cid: str, title: str, desc: str, axis_title: str, width: int = 680) -> str:
    """Simple column chart with the value on each cap. rows: label, value (share), tip."""
    left, right, top, bottom = 48, 16, 24, 50
    height = 250
    plot_w, plot_h = width - left - right, height - top - bottom
    tk = ticks(max(r["value"] for r in rows) * 1.1, 4)
    ymax = tk[-1]
    step = plot_w / len(rows)
    col_w = 24
    sy = lambda v: top + plot_h * (1 - v / ymax)
    out = [_open(width, height, title, desc, cid)]
    for t in tk:
        out.append(f'<line class="grid" x1="{left}" y1="{sy(t):.1f}" x2="{left + plot_w}" y2="{sy(t):.1f}"/>')
        out.append(f'<text class="t" x="{left - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{esc(pct(t, 0))}</text>')
    for i, r in enumerate(rows):
        cx = left + step * (i + 0.5)
        out.append(f'<g {_tip_attrs(r["tip"])}><title>{esc(" | ".join(r["tip"]))}</title>'
                   f'<rect class="hit" x="{cx - step / 2:.1f}" y="{top}" width="{step:.1f}" height="{plot_h}"/>'
                   f'<path class="s1" d="{_col_path(cx - col_w / 2, col_w, sy(0), sy(r["value"]))}"/></g>')
        out.append(f'<text class="tb" x="{cx:.1f}" y="{sy(r["value"]) - 6:.1f}" text-anchor="middle">{esc(pct(r["value"], 0))}</text>')
        out.append(f'<text class="t" x="{cx:.1f}" y="{top + plot_h + 16}" text-anchor="middle">{esc(r["label"])}</text>')
    out.append(f'<line class="axis" x1="{left}" y1="{sy(0):.1f}" x2="{left + plot_w}" y2="{sy(0):.1f}"/>')
    out.append(f'<text class="t" x="{left + plot_w / 2:.1f}" y="{height - 10}" text-anchor="middle">{esc(axis_title)}</text>')
    out.append("</svg>")
    return "".join(out)


def hbar_simple(rows: list[dict], *, cid: str, title: str, desc: str, value_fmt, axis_fmt, axis_title: str,
                width: int = 680) -> str:
    """Plain horizontal bars with the value at the tip. rows: label, value, tip."""
    label_w = max(len(r["label"]) for r in rows) * 7.2 + 16
    right, top, row_h, bar_h = 56, 12, 30, 18
    plot_w = width - label_w - right
    height = top + row_h * len(rows) + 46
    tk = ticks(max(r["value"] for r in rows) * 1.05)
    sx = lambda v: label_w + plot_w * v / tk[-1]
    base_y = top + row_h * len(rows)
    out = [_open(width, height, title, desc, cid)]
    for t in tk:
        out.append(f'<line class="grid" x1="{sx(t):.1f}" y1="{top - 4}" x2="{sx(t):.1f}" y2="{base_y}"/>')
        out.append(f'<text class="t" x="{sx(t):.1f}" y="{base_y + 16}" text-anchor="middle">{esc(axis_fmt(t))}</text>')
    for i, r in enumerate(rows):
        y = top + i * row_h + (row_h - bar_h) / 2
        out.append(f'<g {_tip_attrs(r["tip"])}><title>{esc(" | ".join(r["tip"]))}</title>'
                   f'<rect class="hit" x="0" y="{top + i * row_h}" width="{width}" height="{row_h}"/>'
                   f'<path class="s1" d="{_hbar_path(sx(0), sx(r["value"]), y, bar_h)}"/></g>')
        out.append(f'<text class="t1" x="{label_w - 10:.1f}" y="{y + bar_h / 2 + 4.5:.1f}" text-anchor="end">{esc(r["label"])}</text>')
        out.append(f'<text class="tb" x="{sx(r["value"]) + 6:.1f}" y="{y + bar_h / 2 + 4.5:.1f}">{esc(value_fmt(r["value"]))}</text>')
    out.append(f'<line class="axis" x1="{sx(0):.1f}" y1="{top - 4}" x2="{sx(0):.1f}" y2="{base_y}"/>')
    out.append(f'<text class="t" x="{label_w + plot_w / 2:.1f}" y="{base_y + 36}" text-anchor="middle">{esc(axis_title)}</text>')
    out.append("</svg>")
    return "".join(out)


def paired_hbar(rows: list[dict], *, cid: str, title: str, desc: str, series: tuple[str, str], axis_title: str,
                value_fmt, axis_fmt, xmax: float | None = None, width: int = 680) -> str:
    """Two bars per row (series 1 then series 2), with a legend. rows: label, a, b, tip."""
    label_w = max(len(r["label"]) for r in rows) * 7.2 + 16
    right, top, row_h, bar_h, gap = 52, 34, 40, 14, 2
    plot_w = width - label_w - right
    height = top + row_h * len(rows) + 46
    tk = ticks(xmax or max(max(r["a"], r["b"]) for r in rows) * 1.02)
    sx = lambda v: label_w + plot_w * v / tk[-1]
    base_y = top + row_h * len(rows)
    out = [_open(width, height, title, desc, cid)]
    x = label_w
    for name, cls in zip(series, ("s1", "s2")):
        out.append(f'<rect class="{cls}" x="{x}" y="6" width="12" height="12" rx="2"/>'
                   f'<text class="t" x="{x + 18}" y="16">{esc(name)}</text>')
        x += 18 + len(name) * CHAR_W + 22
    for t in tk:
        out.append(f'<line class="grid" x1="{sx(t):.1f}" y1="{top - 6}" x2="{sx(t):.1f}" y2="{base_y}"/>')
        out.append(f'<text class="t" x="{sx(t):.1f}" y="{base_y + 16}" text-anchor="middle">{esc(axis_fmt(t))}</text>')
    for i, r in enumerate(rows):
        y0 = top + i * row_h + (row_h - 2 * bar_h - gap) / 2
        out.append(f'<g {_tip_attrs(r["tip"])}><title>{esc(" | ".join(r["tip"]))}</title>'
                   f'<rect class="hit" x="0" y="{top + i * row_h}" width="{width}" height="{row_h}"/>'
                   f'<path class="s1" d="{_hbar_path(sx(0), max(sx(0), sx(r["a"])), y0, bar_h)}"/>'
                   f'<path class="s2" d="{_hbar_path(sx(0), max(sx(0), sx(r["b"])), y0 + bar_h + gap, bar_h)}"/></g>')
        out.append(f'<text class="t1" x="{label_w - 10:.1f}" y="{y0 + bar_h + 5:.1f}" text-anchor="end">{esc(r["label"])}</text>')
        out.append(f'<text class="t" x="{max(sx(0), sx(r["a"])) + 5:.1f}" y="{y0 + bar_h - 3:.1f}">{esc(value_fmt(r["a"]))}</text>')
        out.append(f'<text class="t" x="{max(sx(0), sx(r["b"])) + 5:.1f}" y="{y0 + 2 * bar_h + gap - 3:.1f}">{esc(value_fmt(r["b"]))}</text>')
    out.append(f'<line class="axis" x1="{sx(0):.1f}" y1="{top - 6}" x2="{sx(0):.1f}" y2="{base_y}"/>')
    out.append(f'<text class="t" x="{label_w + plot_w / 2:.1f}" y="{base_y + 36}" text-anchor="middle">{esc(axis_title)}</text>')
    out.append("</svg>")
    return "".join(out)


def line_chart(series: list[dict], *, cid: str, title: str, desc: str, x_title: str, y_title: str,
               x_range=(0.0, 1.0), y_range=(0.6, 1.0), refs: list[dict] | None = None,
               marks: list[dict] | None = None, diagonal: bool = False, width: int = 680) -> str:
    """Lines with dots. series: name, cls (l1/l2), points [(x, y, tip)]. refs: horizontal dashed
    lines {y, label}. marks: highlighted points {x, y, label}. Axes are shares shown as %."""
    left, right, top, bottom = 52, 20, 34, 50
    height = 330
    plot_w, plot_h = width - left - right, height - top - bottom
    x0, x1 = x_range
    y0, y1 = y_range
    sx = lambda v: left + plot_w * (v - x0) / (x1 - x0)
    sy = lambda v: top + plot_h * (1 - (v - y0) / (y1 - y0))
    out = [_open(width, height, title, desc, cid)]
    def steps(lo, hi):
        span = hi - lo
        step = 0.05 if span <= 0.3 else (0.1 if span <= 0.6 else 0.2)
        n = int(round(span / step))
        return [lo + i * step for i in range(n + 1)]
    xt, yt = steps(x0, x1), steps(y0, y1)
    for t in yt:
        out.append(f'<line class="grid" x1="{left}" y1="{sy(t):.1f}" x2="{left + plot_w}" y2="{sy(t):.1f}"/>')
        out.append(f'<text class="t" x="{left - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{esc(pct(t, 0))}</text>')
    for t in xt:
        out.append(f'<text class="t" x="{sx(t):.1f}" y="{top + plot_h + 16}" text-anchor="middle">{esc(pct(t, 0))}</text>')
    out.append(f'<line class="axis" x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}"/>')
    if diagonal:
        lo, hi = max(x0, y0), min(x1, y1)
        out.append(f'<line class="ref" x1="{sx(lo):.1f}" y1="{sy(lo):.1f}" x2="{sx(hi):.1f}" y2="{sy(hi):.1f}"/>')
        out.append(f'<text class="t" x="{sx(hi) - 4:.1f}" y="{sy(hi) + 16:.1f}" text-anchor="end">Perfect calibration</text>')
    for r in refs or []:
        out.append(f'<line class="ref" x1="{left}" y1="{sy(r["y"]):.1f}" x2="{left + plot_w}" y2="{sy(r["y"]):.1f}"/>')
        out.append(f'<text class="t" x="{left + 6}" y="{sy(r["y"]) - 6:.1f}">{esc(r["label"])}</text>')
    lx = left + plot_w
    for s in reversed(series):
        name_w = len(s["name"]) * CHAR_W + 34
        lx -= name_w
        out.append(f'<line class="{s["cls"]}" x1="{lx}" y1="14" x2="{lx + 16}" y2="14"/>'
                   f'<text class="t" x="{lx + 22}" y="18">{esc(s["name"])}</text>')
    for s in series:
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y, _ in s["points"])
        out.append(f'<polyline class="{s["cls"]}" points="{pts}"/>')
        dot = "s1" if s["cls"] == "l1" else "s2"
        for x, y, tip in s["points"]:
            out.append(f'<g {_tip_attrs(tip)}><title>{esc(" | ".join(tip))}</title>'
                       f'<circle class="hit" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="9"/>'
                       f'<circle class="{dot} ring" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4"/></g>')
    for m in marks or []:
        out.append(f'<circle cx="{sx(m["x"]):.1f}" cy="{sy(m["y"]):.1f}" r="8" fill="none" '
                   f'style="stroke:var(--text-primary,#191919);stroke-width:1.5"/>')
        anchor = "end" if sx(m["x"]) > left + plot_w * 0.6 else "start"
        dx = -12 if anchor == "end" else 12
        out.append(f'<text class="tb" x="{sx(m["x"]) + dx:.1f}" y="{sy(m["y"]) + 20:.1f}" text-anchor="{anchor}">{esc(m["label"])}</text>')
    out.append(f'<text class="t" x="{left + plot_w / 2:.1f}" y="{height - 12}" text-anchor="middle">{esc(x_title)}</text>')
    out.append(f'<text class="t" transform="translate(14,{top + plot_h / 2:.1f}) rotate(-90)" text-anchor="middle">{esc(y_title)}</text>')
    out.append("</svg>")
    return "".join(out)

