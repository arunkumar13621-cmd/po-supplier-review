"""Excel supplier review: a PO line sheet, a scorecard and mode tables built from live COUNTIFS/SUMIFS formulas,
and a follow-up tracker whose status column drives the follow-up summary."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
BOLD = Font(name=FONT, bold=True)
BASE = Font(name=FONT)
INPUT = Font(name=FONT, color="0000FF", bold=True)
LINK = Font(name=FONT, color="008000")
TITLE = Font(name=FONT, bold=True, size=14)
NOTE = Font(name=FONT, italic=True, color="666666", size=9)
HEAD_FILL = PatternFill("solid", start_color="F2F2F2")
INPUT_FILL = PatternFill("solid", start_color="FFFF00")
THIN = Border(bottom=Side(style="thin", color="D9D9D9"))
PCT, INT, MONEY, DATE, TWO = "0.0%", "#,##0", "#,##0", "yyyy-mm-dd", "0.00"


def _header(ws, row: int, names: list[str]) -> None:
    for i, n in enumerate(names, start=1):
        c = ws.cell(row=row, column=i, value=n)
        c.font, c.fill, c.border = BOLD, HEAD_FILL, THIN
        c.alignment = Alignment(wrap_text=True, vertical="top")


def _widths(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _fonts(ws, first_row: int, last_row: int, cols: int) -> None:
    for r in ws.iter_rows(min_row=first_row, max_row=last_row, max_col=cols):
        for c in r:
            if c.font is None or c.font.name != FONT:
                c.font = BASE


def _tidy(chart) -> None:
    chart.roundedCorners = False
    if chart.legend is not None:
        chart.legend.overlay = False
    if chart.title is not None:
        chart.title.overlay = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False



import pandas as pd
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule
from openpyxl.worksheet.datavalidation import DataValidation


def build_workbook(out: dict, path: Path) -> None:
    wb = Workbook()
    readme = wb.active
    readme.title = "README"

    # ---- PO_Lines: one row per vendor PO line (values from the warehouse) ----
    lines = out["lines"]
    d = lines[lines["fulfill_via"] == "Direct Drop"].sort_values("line_id")
    bad_order = set(out["issues"].loc[out["issues"]["rule"].isin(["R09", "R10", "R12"]), "line_id"].dropna().astype(int))
    ws = wb.create_sheet("PO_Lines")
    cols = ["Line ID", "PO", "Vendor", "Product group", "Item", "Shipment mode", "INCO term", "Quantity",
            "Line value (USD)", "PO sent", "Scheduled", "Delivered", "On time (1/0)", "Days late", "Lead days"]
    _header(ws, 1, cols)
    for i, r in enumerate(d.itertuples(), start=2):
        lead = None if pd.isna(r.po_sent) or int(r.line_id) in bad_order else (r.delivered - r.po_sent).days
        ws.append([int(r.line_id), r.po_no, r.vendor, r.product_group, r.item,
                   r.shipment_mode if isinstance(r.shipment_mode, str) else "Missing", r.inco_term, int(r.qty),
                   float(r.line_value), None if pd.isna(r.po_sent) else r.po_sent.to_pydatetime(),
                   r.scheduled.to_pydatetime(), r.delivered.to_pydatetime(), None, None, lead])
        ws.cell(row=i, column=13, value=f"=IF(L{i}<=K{i},1,0)")
        ws.cell(row=i, column=14, value=f"=MAX(0,L{i}-K{i})")
    last = ws.max_row
    for r in ws.iter_rows(min_row=2, max_row=last):
        r[8].number_format = MONEY
        for c in (r[9], r[10], r[11]):
            c.number_format = DATE
    _widths(ws, [9, 14, 34, 11, 44, 12, 10, 10, 15, 11, 11, 11, 10, 9, 9])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:O{last}"
    _fonts(ws, 2, last, len(cols))
    V, S, OT, LD, MD, IN = (f"PO_Lines!$C$2:$C${last}", f"PO_Lines!$I$2:$I${last}", f"PO_Lines!$M$2:$M${last}",
                            f"PO_Lines!$O$2:$O${last}", f"PO_Lines!$F$2:$F${last}", f"PO_Lines!$G$2:$G${last}")

    # ---- Supplier_Scorecard: formulas over PO_Lines ----
    sc = out["scorecard"]
    scored = sc[sc["scored"]]
    ws2 = wb.create_sheet("Supplier_Scorecard")
    ws2["A1"], ws2["A1"].font = "Supplier scorecard: vendors with 30 or more PO lines", TITLE
    ws2["A2"] = "Counts, spend and rates are formulas over PO_Lines. 95% interval bounds are computed in Python (Wilson score) and stored as values."
    ws2["A2"].font = NOTE
    head = ["Vendor", "Lines", "Spend (USD)", "Share of spend", "On-time lines", "On-time rate", "95% low", "95% high",
            "Compared with overall", "Late lines", "Avg lead days"]
    _header(ws2, 4, head)
    first = 5
    for j, r in enumerate(scored.itertuples()):
        row = first + j
        ws2.cell(row=row, column=1, value=r.vendor)
        ws2.cell(row=row, column=2, value=f"=COUNTIFS({V},A{row})")
        ws2.cell(row=row, column=3, value=f"=SUMIFS({S},{V},A{row})")
        ws2.cell(row=row, column=4, value=f"=C{row}/$C${first + len(scored) + 1}")
        ws2.cell(row=row, column=5, value=f"=COUNTIFS({V},A{row},{OT},1)")
        ws2.cell(row=row, column=6, value=f"=IF(B{row}=0,0,E{row}/B{row})")
        ws2.cell(row=row, column=7, value=round(float(r.lo), 6))
        ws2.cell(row=row, column=8, value=round(float(r.hi), 6))
        tot = first + len(scored) + 1
        ws2.cell(row=row, column=9, value=f'=IF(H{row}<$F${tot},"Below overall",IF(G{row}>$F${tot},"Above overall","In line"))')
        ws2.cell(row=row, column=10, value=f"=B{row}-E{row}")
        ws2.cell(row=row, column=11, value=f'=IFERROR(AVERAGEIFS({LD},{V},A{row}),"")')
    tot = first + len(scored) + 1
    ws2.cell(row=tot, column=1, value="All vendor POs").font = BOLD
    ws2.cell(row=tot, column=2, value=f"=COUNT(PO_Lines!$A$2:$A${last})")
    ws2.cell(row=tot, column=3, value=f"=SUM({S})")
    ws2.cell(row=tot, column=4, value=f"=C{tot}/C{tot}")
    ws2.cell(row=tot, column=5, value=f"=SUM({OT})")
    ws2.cell(row=tot, column=6, value=f"=E{tot}/B{tot}")
    ws2.cell(row=tot, column=7, value=round(out["ontime"]["overall"]["lo"], 6))
    ws2.cell(row=tot, column=8, value=round(out["ontime"]["overall"]["hi"], 6))
    ws2.cell(row=tot, column=10, value=f"=B{tot}-E{tot}")
    ws2.cell(row=tot, column=11, value=f"=AVERAGE({LD})")
    ws2.cell(row=tot + 1, column=1, value="Scored vendors share of spend")
    ws2.cell(row=tot + 1, column=4, value=f"=SUM(D{first}:D{tot - 2})")
    for row in range(first, tot + 2):
        for col, fmt in ((2, INT), (3, MONEY), (4, PCT), (5, INT), (6, PCT), (7, PCT), (8, PCT), (10, INT), (11, "0.0")):
            ws2.cell(row=row, column=col).number_format = fmt
    ws2.conditional_formatting.add(f"I{first}:I{tot - 2}", CellIsRule(operator="equal", formula=['"Below overall"'],
                                   font=Font(name=FONT, color="9C0006"), fill=PatternFill("solid", start_color="FFC7CE")))
    ws2["G4"].comment = Comment("Wilson score 95% interval, computed in src/posr/stats.py from the same counts.", "posr")
    _widths(ws2, [52, 9, 16, 11, 11, 11, 9, 9, 20, 9, 11])
    ws2.freeze_panes = "B5"
    _fonts(ws2, first, tot + 1, len(head))
    chart = BarChart()
    chart.type = "bar"
    chart.title = "Share of vendor PO spend"
    chart.y_axis.title = "Share of spend"
    chart.y_axis.number_format = "0%"
    data = Reference(ws2, min_col=4, min_row=4, max_row=first + 9)
    cats = Reference(ws2, min_col=1, min_row=first, max_row=first + 9)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    chart.x_axis.scaling.orientation = "maxMin"
    chart.height, chart.width = 9, 18
    _tidy(chart)
    ws2.add_chart(chart, f"A{tot + 4}")

    # ---- Mode_and_Terms ----
    ws3 = wb.create_sheet("Mode_and_Terms")
    ws3["A1"], ws3["A1"].font = "Late PO lines by shipment mode and delivery term", TITLE
    _header(ws3, 3, ["Shipment mode", "Lines", "On-time lines", "Late lines", "Late rate"])
    modes = ["Air", "Truck", "Ocean", "Air Charter", "Missing"]
    for j, m in enumerate(modes):
        r = 4 + j
        ws3.cell(row=r, column=1, value=m)
        ws3.cell(row=r, column=2, value=f"=COUNTIFS({MD},A{r})")
        ws3.cell(row=r, column=3, value=f"=COUNTIFS({MD},A{r},{OT},1)")
        ws3.cell(row=r, column=4, value=f"=B{r}-C{r}")
        ws3.cell(row=r, column=5, value=f"=IF(B{r}=0,0,D{r}/B{r})")
        ws3.cell(row=r, column=5).number_format = PCT
    base = 4 + len(modes) + 2
    _header(ws3, base, ["INCO term", "Lines", "On-time lines", "Late lines", "Late rate"])
    terms = sorted(d["inco_term"].unique())
    for j, t in enumerate(terms):
        r = base + 1 + j
        ws3.cell(row=r, column=1, value=t)
        ws3.cell(row=r, column=2, value=f"=COUNTIFS({IN},A{r})")
        ws3.cell(row=r, column=3, value=f"=COUNTIFS({IN},A{r},{OT},1)")
        ws3.cell(row=r, column=4, value=f"=B{r}-C{r}")
        ws3.cell(row=r, column=5, value=f"=IF(B{r}=0,0,D{r}/B{r})")
        ws3.cell(row=r, column=5).number_format = PCT
    ws3.cell(row=base + len(terms) + 2, column=1, value="Terms with few lines (CIF, DAP, DDU) are too small to compare.").font = NOTE
    _widths(ws3, [16, 9, 13, 11, 10])
    _fonts(ws3, 4, base + len(terms), 5)

    # ---- Follow_Up_Tracker: editable status ----
    iss = out["issues"].reset_index(drop=True)
    ws4 = wb.create_sheet("Follow_Up_Tracker")
    head4 = ["Follow-up ID", "Line ID", "PO", "Vendor", "Rule", "Issue", "Field", "Priority", "Owner", "Detail",
             "Status", "Due date", "Notes"]
    _header(ws4, 1, head4)
    for i, r in enumerate(iss.itertuples(), start=2):
        ws4.append([f"FU-{i - 1:05d}", None if pd.isna(r.line_id) else int(r.line_id),
                    r.po_no, r.vendor, r.rule, r.issue, r.field, r.priority, r.owner, r.detail, "Open", None, None])
    last4 = ws4.max_row
    dv = DataValidation(type="list", formula1='"Open,In progress,Closed"', allow_blank=False)
    ws4.add_data_validation(dv)
    dv.add(f"K2:K{last4}")
    for r in ws4.iter_rows(min_row=2, max_row=last4, min_col=11, max_col=13):
        for c in r:
            c.font, c.fill = INPUT, INPUT_FILL
        r[1].number_format = DATE
    _widths(ws4, [12, 9, 14, 34, 7, 48, 13, 9, 30, 30, 12, 11, 24])
    ws4.freeze_panes = "A2"
    ws4.auto_filter.ref = f"A1:M{last4}"
    _fonts(ws4, 2, last4, 10)

    ws5 = wb.create_sheet("Follow_Up_Summary")
    ws5["A1"], ws5["A1"].font = "Follow-up summary (updates when Status changes in Follow_Up_Tracker)", TITLE
    _header(ws5, 3, ["Rule", "Issue", "Priority", "Owner", "Total", "Open", "In progress", "Closed", "Share closed"])
    T = lambda c: f"Follow_Up_Tracker!${c}$2:${c}${last4}"
    for j, r in enumerate(out["follow_up"].itertuples()):
        row = 4 + j
        ws5.append([r.rule, r.issue, r.priority, r.owner])
        ws5.cell(row=row, column=5, value=f"=COUNTIFS({T('E')},A{row})")
        for col, status in ((6, "Open"), (7, "In progress"), (8, "Closed")):
            ws5.cell(row=row, column=col, value=f'=COUNTIFS({T("E")},A{row},{T("K")},"{status}")')
        ws5.cell(row=row, column=9, value=f"=IF(E{row}=0,0,H{row}/E{row})").number_format = PCT
    end = 4 + len(out["follow_up"])
    ws5.cell(row=end, column=1, value="Total").font = BOLD
    for col in range(5, 9):
        L = get_column_letter(col)
        ws5.cell(row=end, column=col, value=f"=SUM({L}4:{L}{end - 1})")
    ws5.cell(row=end, column=9, value=f"=IF(E{end}=0,0,H{end}/E{end})").number_format = PCT
    _widths(ws5, [7, 62, 9, 32, 8, 8, 11, 8, 12])
    _fonts(ws5, 4, end, 9)

    # ---- Price_Spread and Data_Checks (values) ----
    ws6 = wb.create_sheet("Price_Spread")
    ws6["A1"], ws6["A1"].font = "Items bought from two or more vendors in the same year", TITLE
    ws6["A2"] = "Spend above lowest = quantity x (vendor average pack price - lowest average pack price that year). Upper bound, not a savings forecast."
    ws6["A2"].font = NOTE
    _header(ws6, 4, ["Item", "Years compared", "Vendors", "Spend compared (USD)", "Spend above lowest (USD)", "Share above lowest", "Widest price ratio"])
    for j, r in enumerate(out["price_items"].itertuples()):
        row = 5 + j
        ws6.append([r.item, int(r.years), int(r.vendors), float(r.spend), float(r.spend_above_low), None, float(r.max_ratio)])
        ws6.cell(row=row, column=6, value=f"=IF(D{row}=0,0,E{row}/D{row})").number_format = PCT
        ws6.cell(row=row, column=4).number_format = MONEY
        ws6.cell(row=row, column=5).number_format = MONEY
        ws6.cell(row=row, column=7).number_format = "0.0"
    endp = 5 + len(out["price_items"])
    ws6.cell(row=endp, column=1, value="Total").font = BOLD
    ws6.cell(row=endp, column=4, value=f"=SUM(D5:D{endp - 1})").number_format = MONEY
    ws6.cell(row=endp, column=5, value=f"=SUM(E5:E{endp - 1})").number_format = MONEY
    ws6.cell(row=endp, column=6, value=f"=IF(D{endp}=0,0,E{endp}/D{endp})").number_format = PCT
    _widths(ws6, [70, 10, 9, 18, 18, 12, 12])
    _fonts(ws6, 5, endp, 7)

    ws7 = wb.create_sheet("Data_Checks")
    _header(ws7, 1, ["Check", "Name", "Passed", "Detail"])
    for r in out["checks"].itertuples():
        ws7.append([r.check, r.name, "Yes" if r.passed else "No", r.detail])
    _widths(ws7, [7, 70, 8, 44])
    _fonts(ws7, 2, ws7.max_row, 4)

    # ---- README ----
    o = out["overview"]
    text = [
        ("Purchase order and supplier review workbook", TITLE),
        (f"Source: USAID Supply Chain Management System delivery history, {o['raw_rows']:,} order lines. "
         f"Supplier measures use the {o['direct_lines']:,} lines bought straight from vendors.", BASE),
        ("", BASE),
        ("Sheets", BOLD),
        ("PO_Lines: one row per vendor PO line. On time and days late are formulas. Lead days is blank where the PO date is missing or the dates are in an impossible order.", BASE),
        ("Supplier_Scorecard: lines, spend, share and on-time rate per vendor, all COUNTIFS/SUMIFS formulas over PO_Lines.", BASE),
        ("Mode_and_Terms: late rate by shipment mode and delivery term, formulas over PO_Lines.", BASE),
        ("Follow_Up_Tracker: every record that failed a rule, with owner and priority. Edit Status, Due date and Notes.", BASE),
        ("Follow_Up_Summary: open, in progress and closed counts by rule; it updates when you change Status.", BASE),
        ("Price_Spread: items bought from two or more vendors in the same year and the spend above the lowest price.", BASE),
        ("Data_Checks: the checks run on every load, with results.", BASE),
        ("", BASE),
        ("Colour key", BOLD),
        ("Blue text on yellow: cells to edit (Status, Due date, Notes). Black: formulas or loaded values.", INPUT),
    ]
    for i, (t, f) in enumerate(text, start=1):
        readme.cell(row=i, column=1, value=t).font = f
    readme.column_dimensions["A"].width = 120
    wb.save(path)
