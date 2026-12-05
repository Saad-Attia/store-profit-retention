"""
04_build_excel.py
-----------------
Builds excel/Store_Profit_Retention_Analysis.xlsx from the analysis tables.
Blue numbers are inputs exported from Python; black numbers are Excel formulas,
so the workbook recalculates if an input changes. The flat tables (Monthly_KPIs,
Channel_Summary) are also the source for the Looker Studio version (upload to Google Sheets).

Run after 03_analysis.py:  python 04_build_excel.py
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment

ROOT = Path(__file__).resolve().parents[1]
TAB, CLEAN, OUT = ROOT / "outputs" / "tables", ROOT / "data" / "clean", ROOT / "excel"
OUT.mkdir(exist_ok=True)
FONT = "Arial"
H = Font(name=FONT, bold=True, color="FFFFFF")
HF = PatternFill("solid", fgColor="1F2937")
INP = Font(name=FONT, color="0000FF")
CAL = Font(name=FONT, color="000000")
LNK = Font(name=FONT, color="008000")
BOLD = Font(name=FONT, bold=True)
YEL = PatternFill("solid", fgColor="FFFF00")
thin = Border(bottom=Side(style="thin", color="D1D5DB"))
USD, USD2, PCT, INT, X = '$#,##0;($#,##0);-', '$#,##0.00;($#,##0.00);-', '0.0%;(0.0%);-', '#,##0;(#,##0);-', '0.00"x"'

wb = Workbook()


def header(ws, row, cols, start=1):
    for i, h in enumerate(cols):
        c = ws.cell(row=row, column=start + i, value=h)
        c.font, c.fill, c.alignment = H, HF, Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 32


def title(ws, text, sub):
    ws["A1"], ws["A2"] = text, sub
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    ws["A2"].font = Font(name=FONT, italic=True, color="6B7280")


def widths(ws, w):
    for i, v in enumerate(w, 1):
        ws.column_dimensions[L(i)].width = v


# ======================================================================= README
ws = wb.active
ws.title = "README"
lines = [
    ("Bramble & Co. - Store Profit & Retention Analysis", Font(name=FONT, bold=True, size=16)),
    ("SIMULATED DATA. Bramble & Co. is a fictional DTC skincare store (Jan 2023 - Dec 2025). All figures come from python/03_analysis.py.", Font(name=FONT, italic=True, color="B91C1C")),
    ("", None),
    ("How to read this workbook", BOLD),
    ("Blue numbers = inputs exported from the Python analysis. Black numbers = Excel formulas. Yellow cells = levers you can change (TikTok_Scenario).", CAL),
    ("Green numbers = values pulled from another sheet.", CAL),
    ("", None),
    ("Sheets", BOLD),
    ("PnL_by_Year: revenue, contribution margin, ad spend and profit after marketing, with growth vs prior year.", CAL),
    ("Monthly_KPIs: one row per month (flat table, also the Looker Studio source).", CAL),
    ("Channel_Summary: CAC, LTV, LTV:CAC and payback month by channel and customer cohort year (flat table, Looker Studio source).", CAL),
    ("LTV_Curves: cumulative contribution margin per customer by months since first order.", CAL),
    ("Cohort_Retention: share of each monthly cohort that orders in month 0-12 (colour scale).", CAL),
    ("Discount_Codes: 12-month repeat rate and LTV by first-order discount code, within each channel.", CAL),
    ("TikTok_Scenario: what 2025 would have looked like with TikTok kept at its 2024 test budget.", CAL),
    ("Data_Quality_Log: every cleaning fix, with row counts.", CAL),
    ("", None),
    ("Definitions", BOLD),
    ("Net revenue = net product sales - refunds.", CAL),
    ("Contribution margin (CM) = net revenue + shipping charged - cost of goods - shipping cost - payment fees (2.9% + $0.30 per order).", CAL),
    ("Profit after marketing = contribution margin - ad spend.", CAL),
    ("CAC = channel ad spend in the year / new customers acquired by that channel in the year.", CAL),
    ("Month n = calendar months between a customer's first order and the order (first month = 0).", CAL),
    ("LTV n = cumulative CM per customer for months 0..n, using only customers observed for at least n+1 months.", CAL),
    ("Payback month = first month n where LTV n >= CAC.", CAL),
    ("12-month repeat rate = customers observed 12+ months who placed a 2nd order within months 0-11.", CAL),
]
for i, (t, f) in enumerate(lines, 1):
    ws.cell(row=i, column=1, value=t).font = f or CAL
ws.column_dimensions["A"].width = 140

# ======================================================================= PnL_by_Year
pl = pd.read_csv(TAB / "t01_pnl_by_year.csv")
ws = wb.create_sheet("PnL_by_Year")
title(ws, "P&L by year", "Inputs in blue; profit, margins and growth are formulas")
cols = ["Year", "Orders", "Net revenue ($)", "Contribution margin ($)", "Ad spend ($)", "New customers", "Profit after marketing ($)",
        "CM % of revenue", "Ad spend % of revenue", "Profit after mkt % of revenue", "Revenue growth", "Profit after mkt growth", "AOV ($)"]
header(ws, 4, cols)
for i, r in enumerate(pl.itertuples(), start=5):
    ws.cell(row=i, column=1, value=str(r.year)).font = BOLD
    for col, v, fmt in [(2, r.orders, INT), (3, r.net_revenue, USD), (4, r.contribution_margin, USD), (5, r.ad_spend, USD), (6, r.new_customers, INT), (13, r.aov, USD2)]:
        c = ws.cell(row=i, column=col, value=float(v))
        c.font, c.number_format = INP, fmt
    for col, f, fmt in [(7, f"=D{i}-E{i}", USD), (8, f"=IFERROR(D{i}/C{i},0)", PCT), (9, f"=IFERROR(E{i}/C{i},0)", PCT), (10, f"=IFERROR(G{i}/C{i},0)", PCT),
                        (11, f'=IF(ROW()=5,"",IFERROR(C{i}/C{i - 1}-1,""))', PCT), (12, f'=IF(ROW()=5,"",IFERROR(G{i}/G{i - 1}-1,""))', PCT)]:
        c = ws.cell(row=i, column=col, value=f)
        c.font, c.number_format = CAL, fmt
ws.cell(row=9, column=1, value="Read: 2025 revenue grew much faster than profit after marketing, because ad spend nearly doubled while contribution margin % stayed flat.").font = Font(name=FONT, italic=True)
widths(ws, [8, 10, 16, 18, 14, 13, 18, 12, 12, 14, 12, 14, 10])
ws.freeze_panes = "B5"

# ======================================================================= Monthly_KPIs
mk = pd.read_csv(TAB / "t02_monthly_kpis.csv")
cust = pd.read_csv(CLEAN / "dim_customers.csv", parse_dates=["first_order_date"])
paid_new = cust[cust.acquisition_channel != "Email/Organic"].groupby(cust.first_order_date.dt.strftime("%Y-%m")).size()
mk["new_paid_customers"] = mk.year_month.map(paid_new).fillna(0)
ws = wb.create_sheet("Monthly_KPIs")
title(ws, "Monthly KPIs", "One row per month. Flat table: also the Google Sheets / Looker Studio source")
cols = ["Month", "Orders", "Net revenue ($)", "Contribution margin ($)", "Ad spend ($)", "New customers", "New paid customers", "Returning customers",
        "Profit after marketing ($)", "Profit after mkt %", "Blended paid CAC ($)"]
header(ws, 4, cols)
for i, r in enumerate(mk.itertuples(), start=5):
    ws.cell(row=i, column=1, value=r.year_month)
    for col, v, fmt in [(2, r.orders, INT), (3, r.net_revenue, USD), (4, r.contribution_margin, USD), (5, r.ad_spend, USD), (6, r.new_customers, INT),
                        (7, r.new_paid_customers, INT), (8, r.returning_customers, INT)]:
        c = ws.cell(row=i, column=col, value=float(v))
        c.font, c.number_format = INP, fmt
    for col, f, fmt in [(9, f"=D{i}-E{i}", USD), (10, f"=IFERROR(I{i}/C{i},0)", PCT), (11, f"=IFERROR(E{i}/G{i},0)", USD2)]:
        c = ws.cell(row=i, column=col, value=f)
        c.font, c.number_format = CAL, fmt
last = 4 + len(mk)
t = last + 1
ws.cell(row=t, column=1, value="Total").font = BOLD
for col in range(2, 10):
    c = ws.cell(row=t, column=col, value=f"=SUM({L(col)}5:{L(col)}{last})")
    c.font, c.number_format = BOLD, (INT if col in (2, 6, 7, 8) else USD)
for col, f, fmt in [(10, f"=IFERROR(I{t}/C{t},0)", PCT), (11, f"=IFERROR(E{t}/G{t},0)", USD2)]:
    c = ws.cell(row=t, column=col, value=f)
    c.font, c.number_format = BOLD, fmt
widths(ws, [10, 9, 15, 18, 13, 13, 14, 15, 18, 13, 14])
ws.freeze_panes = "B5"

# ======================================================================= LTV_Curves (needed by Channel_Summary)
cv = pd.read_csv(TAB / "t05_ltv_curves.csv")
ws_l = wb.create_sheet("LTV_Curves")
title(ws_l, "LTV curves: cumulative contribution margin per customer ($)", "M0 = first-order month. Blank = not enough months observed yet. Key = channel|cohort year")
header(ws_l, 4, ["Key", "Channel", "Cohort year"] + [f"M{n}" for n in range(13)])
keys = []
for i, ((chn, yr), d) in enumerate(cv.groupby(["channel", "cohort_year"], sort=False), start=5):
    key = f"{chn}|{yr}"
    keys.append(key)
    ws_l.cell(row=i, column=1, value=f'=B{i}&"|"&C{i}').font = CAL
    ws_l.cell(row=i, column=2, value=chn)
    ws_l.cell(row=i, column=3, value=str(yr))
    for n, v in zip(d.month_offset, d.ltv):
        if pd.notna(v):
            c = ws_l.cell(row=i, column=4 + n, value=float(v))
            c.font, c.number_format = INP, USD2
ltv_last = 4 + len(keys)
widths(ws_l, [22, 15, 11] + [9] * 13)
ws_l.freeze_panes = "D5"

# ======================================================================= Channel_Summary
cs = pd.read_csv(TAB / "t04_channel_summary.csv")
ws = wb.create_sheet("Channel_Summary", index=3)
title(ws, "Channel summary by customer cohort year", "CAC, LTV:CAC and payback are formulas; payback reads the LTV_Curves sheet")
cols = ["Cohort year", "Channel", "Ad spend ($)", "New customers", "CAC ($)", "First-order AOV ($)", "LTV 3m ($)", "LTV 6m ($)", "LTV 12m ($)",
        "LTV12 : CAC", "Payback (months)", "12m repeat rate", "CM in year, all cohorts ($)", "Profit after marketing in year ($)"]
header(ws, 4, cols)
for i, r in enumerate(cs.itertuples(), start=5):
    ws.cell(row=i, column=1, value=str(r.cohort_year))
    ws.cell(row=i, column=2, value=r.channel)
    for col, v, fmt in [(3, r.ad_spend, USD), (4, r.new_customers, INT), (6, r.first_order_aov, USD2), (7, r.ltv_3, USD2), (8, r.ltv_6, USD2),
                        (9, r.ltv_12, USD2), (12, r.repeat_rate_12m, PCT), (13, r.cm_in_year_all_cohorts, USD)]:
        if pd.notna(v):
            c = ws.cell(row=i, column=col, value=float(v))
            c.font, c.number_format = INP, fmt
    row_ref = f"MATCH(B{i}&\"|\"&A{i},LTV_Curves!$A$5:$A${ltv_last},0)"
    for col, f, fmt in [
        (5, f'=IF(C{i}=0,"",C{i}/D{i})', USD2),
        (10, f'=IF(OR(E{i}="",I{i}=""),"",I{i}/E{i})', X),
        (11, f'=IF(E{i}="","",IFERROR(SUMPRODUCT(MATCH(TRUE,INDEX(INDEX(LTV_Curves!$D$5:$O${ltv_last},{row_ref},0)>=E{i},0),0)),"Not in 12m"))', "0"),
        (14, f"=M{i}-C{i}", USD)]:
        c = ws.cell(row=i, column=col, value=f)
        c.font, c.number_format = CAL, fmt
ws.cell(row=5 + len(cs) + 1, column=1, value="Note: LTV 3m/6m/12m = margin per customer in their first 3/6/12 months (LTV_Curves M2/M5/M11). 2025 LTV 12m and payback use only the 2025 customers observed long enough (LTV 12m: January 2025 customers only), so treat them as early reads.").font = Font(name=FONT, italic=True)
ws["K4"].comment = Comment("Months until cumulative LTV >= CAC, counting the first-order month as month 1 (reads M0-M11 on LTV_Curves). 'Not in 12m' = not within the first 12 months.", "Saad")
widths(ws, [11, 15, 13, 13, 10, 13, 11, 11, 11, 11, 12, 12, 18, 20])
ws.freeze_panes = "C5"

# ======================================================================= Cohort_Retention
rt = pd.read_csv(TAB / "t06_cohort_retention.csv")
ws = wb.create_sheet("Cohort_Retention")
title(ws, "Cohort retention: share of each monthly cohort that orders in month n", "M0 = 100% by definition. Colour scale on M1-M12")
header(ws, 4, ["Cohort month", "Cohort size"] + [f"M{n}" for n in range(13)])
for i, r in enumerate(rt.itertuples(index=False), start=5):
    ws.cell(row=i, column=1, value=r[0])
    c = ws.cell(row=i, column=2, value=int(r[1]))
    c.font, c.number_format = INP, INT
    for n in range(13):
        v = r[2 + n]
        if pd.notna(v):
            c = ws.cell(row=i, column=3 + n, value=float(v))
            c.font, c.number_format = INP, "0.0%"
rl = 4 + len(rt)
ws.conditional_formatting.add(f"D5:O{rl}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.15, end_color="16A34A"))
widths(ws, [13, 11] + [8] * 13)
ws.freeze_panes = "C5"

# ======================================================================= Discount_Codes
dc = pd.read_csv(TAB / "t08_discount_code_by_channel.csv")
ws = wb.create_sheet("Discount_Codes")
title(ws, "First-order discount codes, within each channel", "Customers observed 12+ months. Gap columns compare with the no-code customers of the same channel")
header(ws, 4, ["Channel", "First discount code", "Customers", "12m repeat rate", "LTV 12m ($)", "Repeat gap vs (none)", "LTV gap vs (none) ($)"])
n = len(dc)
for i, r in enumerate(dc.itertuples(), start=5):
    ws.cell(row=i, column=1, value=r.acquisition_channel)
    ws.cell(row=i, column=2, value=r.first_discount_code)
    for col, v, fmt in [(3, r.customers, INT), (4, r.repeat_rate_12m, PCT), (5, r.ltv_12, USD2)]:
        c = ws.cell(row=i, column=col, value=float(v))
        c.font, c.number_format = INP, fmt
    rng = f"$A$5:$A${4 + n}"
    for col, src, fmt in [(6, "D", PCT), (7, "E", USD2)]:
        f = f'=IFERROR({src}{i}-SUMIFS(${src}$5:${src}${4 + n},{rng},A{i},$B$5:$B${4 + n},"(none)"),"")'
        c = ws.cell(row=i, column=col, value=f)
        c.font, c.number_format = CAL, fmt
widths(ws, [16, 18, 11, 14, 12, 18, 18])
ws.freeze_panes = "A5"

# ======================================================================= TikTok_Scenario
sc = pd.read_csv(TAB / "t10_tiktok_scenario.csv")
t24 = cs[(cs.channel == "TikTok Ads") & (cs.cohort_year == 2024)].iloc[0]
act = sc.iloc[0]
ws = wb.create_sheet("TikTok_Scenario")
title(ws, "Scenario: TikTok kept at its 2024 test budget in 2025", "Change the yellow cells to test other budgets. Estimate: assumes the 2024 CAC holds at that budget")
rows = [
    ("Actual 2025", None, None),
    ("TikTok ad spend 2025 ($)", float(act.tiktok_spend), USD),
    ("New TikTok customers 2025", float(act.new_tiktok_customers), INT),
    ("CM earned in 2025 by those customers ($)", float(act.cm_in_2025_from_new_customers), USD),
    ("CM per new customer in 2025 ($)", "=B7/B6", USD2),
    ("Profit from new TikTok customers ($)", "=B7-B5", USD),
    ("", None, None),
    ("Scenario (levers)", None, None),
    ("TikTok budget ($)", float(t24.ad_spend), USD),
    ("CAC at that budget ($)", float(t24.cac), USD2),
    ("New customers", "=B12/B13", INT),
    ("CM earned in 2025 ($)", "=B14*B8", USD),
    ("Profit from new TikTok customers ($)", "=B15-B12", USD),
    ("", None, None),
    ("Difference vs actual ($)", "=B16-B9", USD),
]
for i, (lab, v, fmt) in enumerate(rows, start=4):
    ws.cell(row=i, column=1, value=lab).font = BOLD if fmt is None or lab.startswith("Difference") else CAL
    if v is not None:
        c = ws.cell(row=i, column=2, value=v)
        c.number_format = fmt
        c.font = CAL if isinstance(v, str) else INP
        if lab in ("TikTok budget ($)", "CAC at that budget ($)"):
            c.fill = YEL
ws["B12"].comment = Comment("Default = the 2024 TikTok test budget.", "Saad")
ws["B13"].comment = Comment("Default = the 2024 TikTok CAC. At higher budgets CAC rose (2025: $35.82), so raise this if you raise the budget.", "Saad")
widths(ws, [42, 16])

# ======================================================================= Data_Quality_Log
dq = pd.read_csv(CLEAN / "data_quality_log.csv")
ws = wb.create_sheet("Data_Quality_Log")
title(ws, "Data quality log", "Every fix made by python/02_clean_data.py")
header(ws, 4, list(dq.columns))
for i, r in enumerate(dq.itertuples(index=False), start=5):
    for j, v in enumerate(r, 1):
        c = ws.cell(row=i, column=j, value=v if not isinstance(v, float) or not pd.isna(v) else "")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = CAL
    ws.cell(row=i, column=4).number_format = INT
widths(ws, [6, 50, 26, 12, 60, 50])

for s in wb.worksheets:
    for row in s.iter_rows():
        for c in row:
            if c.font and c.font.name != FONT:
                c.font = Font(name=FONT, bold=c.font.bold, italic=c.font.italic, color=c.font.color, size=c.font.size)
wb.save(OUT / "Store_Profit_Retention_Analysis.xlsx")
print("saved", OUT / "Store_Profit_Retention_Analysis.xlsx")
