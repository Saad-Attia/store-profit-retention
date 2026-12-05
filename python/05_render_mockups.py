"""
05_render_mockups.py
--------------------
Renders the three Power BI pages as black-theme mockups (1280 x 720) from the real
numbers, so the Power BI build has an exact visual target. Positions (x, y, w, h)
match docs/POWER_BI_BUILD_GUIDE.md.

Run after 03_analysis.py:  python 05_render_mockups.py   (needs playwright + chromium)
Output: ../docs/mockups/page*.png
"""
from pathlib import Path
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TAB, CLEAN, OUT = ROOT / "outputs" / "tables", ROOT / "data" / "clean", ROOT / "docs" / "mockups"
OUT.mkdir(parents=True, exist_ok=True)
BG, CARD, BORDER, TXT, MUTED, DIM = "#000000", "#0A0A0A", "#262626", "#FAFAFA", "#A3A3A3", "#737373"
GREEN, RED, ORANGE = "#22C55E", "#EF4444", "#F97316"
CH = pd.read_csv(CLEAN / "dim_channel.csv").sort_values("channel_order")
COL = dict(zip(CH.channel, CH.channel_color))
PAID = list(CH[CH.is_paid == 1].channel)
YEAR = 2025

pl = pd.read_csv(TAB / "t01_pnl_by_year.csv").set_index("year")
mk = pd.read_csv(TAB / "t02_monthly_kpis.csv")
cac_m = pd.read_csv(TAB / "t03_cac_by_channel_month.csv")
cs = pd.read_csv(TAB / "t04_channel_summary.csv")
cv = pd.read_csv(TAB / "t05_ltv_curves.csv")
rc = pd.read_csv(TAB / "t07_retention_by_channel_2024.csv").set_index("channel")
rt = pd.read_csv(TAB / "t06_cohort_retention.csv")
dc = pd.read_csv(TAB / "t08_discount_code_by_channel.csv")
cust = pd.read_csv(CLEAN / "dim_customers.csv")
orders = pd.read_csv(CLEAN / "fact_orders.csv")

money = lambda v: (f"${v / 1e6:.2f}M" if abs(v) >= 1e6 else f"${v / 1e3:,.0f}K") if v >= 0 else "-" + money(-v)
pct = lambda v: f"{v:+.1%}"


def card(x, y, w, h, inner, title=None, pad=14):
    t = f"<div style='font-size:13px;font-weight:600;margin-bottom:8px'>{title}</div>" if title else ""
    return (f"<div style='position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{CARD};border:1px solid {BORDER};"
            f"border-radius:12px;padding:{pad}px;box-sizing:border-box;overflow:hidden'>{t}{inner}</div>")


def svg_lines(series, xlabels, w, h, ymin=None, ymax=None, yfmt=lambda v: f"{v:,.0f}", xstep=1, pad=(34, 8, 22, 46)):
    """series = [(name, color, values, dash)]"""
    top, right, bottom, left = pad
    vals = np.array([v for s in series for v in s[2] if v is not None and not np.isnan(v)])
    lo = ymin if ymin is not None else 0
    hi = ymax if ymax is not None else vals.max() * 1.1
    n = len(xlabels)
    X = lambda i: left + i * (w - left - right) / max(n - 1, 1)
    Y = lambda v: top + (1 - (v - lo) / (hi - lo)) * (h - top - bottom)
    g = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        g.append(f"<line x1='{left}' x2='{w - right}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='#1F1F1F'/>"
                 f"<text x='{left - 6}' y='{Y(v) + 4:.1f}' fill='{DIM}' font-size='10' text-anchor='end'>{yfmt(v)}</text>")
    for i, lab in enumerate(xlabels):
        if i % xstep == 0:
            g.append(f"<text x='{X(i):.1f}' y='{h - 6}' fill='{DIM}' font-size='10' text-anchor='middle'>{lab}</text>")
    for name, color, values, dash in series:
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(values) if v is not None and not np.isnan(v))
        g.append(f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2.2' {'stroke-dasharray=\"5 4\"' if dash else ''}/>")
    return f"<svg width='{w}' height='{h}'>{''.join(g)}</svg>"


def legend(items):
    return "<div style='display:flex;gap:14px;font-size:11px;color:%s;margin-bottom:4px'>" % MUTED + "".join(
        f"<span><span style='display:inline-block;width:9px;height:9px;border-radius:50%;background:{c};margin-right:5px'></span>{n}</span>" for n, c in items) + "</div>"


def header(active):
    pills = "".join(f"<div style='padding:7px 16px;border-radius:999px;font-size:12px;{'background:#FAFAFA;color:#000;font-weight:600' if p == active else f'border:1px solid {BORDER};color:{MUTED}'}'>{p}</div>"
                    for p in ["Overview", "Channels", "Retention"])
    return card(16, 12, 1248, 60, f"""<div style='display:flex;justify-content:space-between;align-items:center;height:100%'>
      <div><div style='font-size:17px;font-weight:700;letter-spacing:.02em'>BRAMBLE &amp; CO. <span style='color:{DIM}'>|</span> STORE PROFIT &amp; RETENTION</div>
      <div style='font-size:11px;color:{DIM};margin-top:2px'>Simulated data &middot; Jan 2023 - Dec 2025</div></div>
      <div style='display:flex;gap:8px'>{pills}</div></div>""", pad=12)


def slicer(x, label, value, w=150):
    return (f"<div style='position:absolute;left:{x}px;top:82px;width:{w}px;height:34px;border:1px solid {BORDER};border-radius:8px;background:{CARD};"
            f"box-sizing:border-box;padding:8px 12px;font-size:12px;color:{MUTED}'>{label} <b style='color:{TXT}'>{value}</b> &#9662;</div>")


def kpi(x, y, w, h, label, value, sub, sub_color):
    return card(x, y, w, h, f"<div style='font-size:12px;color:{MUTED}'>{label}</div><div style='font-size:28px;font-weight:700;margin:6px 0 4px'>{value}</div>"
                            f"<div style='font-size:12px;color:{sub_color}'>{sub}</div>")


def page(body):
    return (f"<html><head><style>body{{margin:0;width:1280px;height:720px;background:{BG};color:{TXT};font-family:Inter,'Segoe UI',sans-serif;position:relative;overflow:hidden}}"
            f"</style></head><body>{body}<div style='position:absolute;left:16px;bottom:4px;font-size:10px;color:{DIM}'>Simulated dataset. All figures are produced by the project's Python/SQL and match the Power BI measures.</div></body></html>")


# ====================================================================== PAGE 1: OVERVIEW
y5, y4 = pl.loc[YEAR], pl.loc[YEAR - 1]
k = [("Net revenue", money(y5.net_revenue), f"{pct(y5.net_revenue / y4.net_revenue - 1)} vs {YEAR - 1}", GREEN),
     ("Contribution margin", money(y5.contribution_margin), f"{y5.cm_pct:.1%} of revenue", MUTED),
     ("Ad spend", money(y5.ad_spend), f"{pct(y5.ad_spend / y4.ad_spend - 1)} vs {YEAR - 1}", RED),
     ("Profit after marketing", money(y5.profit_after_marketing), f"{pct(y5.profit_after_marketing / y4.profit_after_marketing - 1)} vs {YEAR - 1} &middot; {y5.pam_pct:.1%} of revenue", ORANGE),
     ("Blended paid CAC", f"${y5.blended_cac:.2f}", f"{pct(y5.blended_cac / y4.blended_cac - 1)} vs {YEAR - 1}", RED)]
body = header("Overview") + slicer(16, "Year", str(YEAR), 120)
for i, (a, b, c, d) in enumerate(k):
    body += kpi(16 + i * 252, 126, 240, 100, a, b, c, d)

m = mk[mk.year_month.str.startswith(str(YEAR))]
months = [pd.Timestamp(v + "-01").strftime("%b") for v in m.year_month]
# combo: revenue columns + profit-after-marketing line
W, Hh = 750, 186
hi = np.ceil(m.net_revenue.max() / 100000) * 100000
left, bottom, top = 46, 22, 8
bw = (W - left - 8) / len(m)
Y = lambda v: top + (1 - v / hi) * (Hh - top - bottom)
g = []
for kk in range(5):
    v = hi * kk / 4
    g.append(f"<line x1='{left}' x2='{W - 8}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='#1F1F1F'/><text x='{left - 6}' y='{Y(v) + 4:.1f}' fill='{DIM}' font-size='10' text-anchor='end'>${v / 1e3:.0f}K</text>")
for i, (rv, pm) in enumerate(zip(m.net_revenue, m.profit_after_marketing)):
    x = left + i * bw
    g.append(f"<rect x='{x + bw * .18:.1f}' y='{Y(rv):.1f}' width='{bw * .64:.1f}' height='{Y(0) - Y(rv):.1f}' rx='3' fill='#3B82F6'/>")
    g.append(f"<text x='{x + bw / 2:.1f}' y='{Hh - 6}' fill='{DIM}' font-size='10' text-anchor='middle'>{months[i]}</text>")
pts = " ".join(f"{left + i * bw + bw / 2:.1f},{Y(v):.1f}" for i, v in enumerate(m.profit_after_marketing))
g.append(f"<polyline points='{pts}' fill='none' stroke='{GREEN}' stroke-width='2.6'/>")
g += [f"<circle cx='{left + i * bw + bw / 2:.1f}' cy='{Y(v):.1f}' r='3' fill='{GREEN}'/>" for i, v in enumerate(m.profit_after_marketing)]
combo = f"<svg width='{W}' height='{Hh}'>{''.join(g)}</svg>"
body += card(16, 238, 776, 244, legend([("Net revenue", "#3B82F6"), ("Profit after marketing", GREEN)]) + combo, "Revenue vs profit after marketing, by month")

# profit after marketing by channel
d = cs[cs.cohort_year == YEAR].set_index("channel").reindex(list(CH.channel))
mx = d.profit_after_marketing_in_year.abs().max()
rows = ""
for chn, v in d.profit_after_marketing_in_year.items():
    wbar = abs(v) / mx * 150
    bar = (f"<div style='position:absolute;left:{170 if v >= 0 else 170 - wbar}px;width:{wbar:.0f}px;height:18px;border-radius:4px;background:{GREEN if v >= 0 else RED}'></div>")
    lab = f"<div style='position:absolute;left:{175 + wbar if v >= 0 else 175}px;font-size:12px;font-weight:600;color:{GREEN if v >= 0 else RED}'>{money(v)}</div>"
    rows += f"<div style='position:relative;height:40px;display:flex;align-items:center'><div style='width:110px;font-size:12px;color:{MUTED}'>{chn}</div>{bar}{lab}</div>"
rows += f"<div style='position:absolute;left:184px;top:40px;width:1px;height:165px;background:{BORDER}'></div>"
body += card(804, 238, 460, 244, rows + f"<div style='font-size:10px;color:{DIM};margin-top:6px'>Margin from each channel's customers (all years) minus the channel's {YEAR} ad spend</div>",
             f"Profit after marketing by channel, {YEAR}")

# new vs returning customers (stacked columns)
W2, H2 = 586, 150
tot = (m.new_customers + m.returning_customers)
hi2 = np.ceil(tot.max() / 1000) * 1000
Y2 = lambda v: 6 + (1 - v / hi2) * (H2 - 28)
bw2 = (W2 - 40) / len(m)
g = []
for i, (nw, rtn) in enumerate(zip(m.new_customers, m.returning_customers)):
    x = 40 + i * bw2 + bw2 * .2
    g.append(f"<rect x='{x:.1f}' y='{Y2(nw + rtn):.1f}' width='{bw2 * .6:.1f}' height='{Y2(0) - Y2(rtn):.1f}' fill='#A78BFA'/>")
    g.append(f"<rect x='{x:.1f}' y='{Y2(nw):.1f}' width='{bw2 * .6:.1f}' height='{Y2(0) - Y2(nw):.1f}' fill='#3B82F6'/>")
    g.append(f"<text x='{x + bw2 * .3:.1f}' y='{H2 - 6}' fill='{DIM}' font-size='10' text-anchor='middle'>{months[i]}</text>")
for kk in range(4):
    v = hi2 * kk / 3
    g.insert(0, f"<line x1='40' x2='{W2}' y1='{Y2(v):.1f}' y2='{Y2(v):.1f}' stroke='#1F1F1F'/><text x='34' y='{Y2(v) + 4:.1f}' fill='{DIM}' font-size='10' text-anchor='end'>{v / 1e3:.0f}K</text>")
body += card(16, 494, 612, 210, legend([("New customers", "#3B82F6"), ("Returning customers", "#A78BFA")]) + f"<svg width='{W2}' height='{H2}'>{''.join(g)}</svg>",
             "New vs returning customers, by month")

# management attention list
tk = d.loc["TikTok Ads"]
meta_cac = cs[(cs.channel == "Meta Ads") & (cs.cohort_year.isin([YEAR - 1, YEAR]))].set_index("cohort_year").cac
c25 = cust[cust.cohort_year == YEAR]
w30 = (c25.first_discount_code == "WELCOME30").mean()
items = [("TikTok Ads profit after marketing", money(tk.profit_after_marketing_in_year), "Critical"),
         ("Profit after marketing, % of revenue", f"{y5.pam_pct:.1%} ({(y5.pam_pct - y4.pam_pct) * 100:+.1f} pts)", "Critical"),
         ("Meta Ads CAC vs last year", pct(meta_cac[YEAR] / meta_cac[YEAR - 1] - 1), "Review"),
         ("Blended paid CAC vs last year", pct(y5.blended_cac / y4.blended_cac - 1), "Review"),
         ("New customers on WELCOME30", f"{w30:.1%}", "Review")]
pill = lambda s: (f"<span style='padding:3px 10px;border-radius:999px;font-size:11px;font-weight:600;"
                  f"{'background:#3F1414;color:#F87171;border:1px solid #7F1D1D' if s == 'Critical' else 'background:#3B2410;color:#FB923C;border:1px solid #7C2D12'}'>{s}</span>")
rows = "".join(f"<div style='display:flex;align-items:center;justify-content:space-between;height:32px;border-bottom:1px solid #1A1A1A;font-size:12.5px'>"
               f"<span>{a}</span><span style='display:flex;gap:14px;align-items:center'><span style='color:{MUTED}'>{b}</span>{pill(c)}</span></div>" for a, b, c in items)
body += card(640, 494, 624, 210, rows, "Management attention")
pages = {"page1_overview": page(body)}
ATTN = items

# ====================================================================== PAGE 2: CHANNELS
body = header("Channels") + slicer(16, "Year", str(YEAR), 120)
d = cs[cs.cohort_year == YEAR].set_index("channel").reindex(list(CH.channel))
p = cs[cs.cohort_year == YEAR - 1].set_index("channel").reindex(list(CH.channel))
hdr = ["Channel", "Ad spend", "New customers", "CAC", "CAC vs PY", "LTV 3m", "LTV 6m", "LTV 12m", "LTV12 : CAC", "Payback", "Profit after mkt"]
wid = [170, 100, 110, 90, 95, 90, 90, 90, 100, 110, 130]
cell = lambda v, w, color=TXT, bold=False, align="right": f"<div style='width:{w}px;text-align:{align};color:{color};{'font-weight:600' if bold else ''}'>{v}</div>"
trow = lambda cells: f"<div style='display:flex;align-items:center;height:30px;border-bottom:1px solid #1A1A1A;font-size:12.5px'>{''.join(cells)}</div>"
html = trow([cell(h, w, DIM, True, "left" if i == 0 else "right") for i, (h, w) in enumerate(zip(hdr, wid))])
for chn, r in d.iterrows():
    paid = chn in PAID
    cac_py = p.loc[chn, "cac"] if paid else np.nan
    chg = r.cac / cac_py - 1 if paid and not np.isnan(cac_py) else np.nan
    ltv12_ok = r.ltv_12_eligible >= .5 * r.new_customers
    pb = ("&ndash;" if not paid else ("Not in 12m" if np.isnan(r.payback_months) else f"{int(r.payback_months)} mo"))
    pbc = MUTED if not paid else (RED if np.isnan(r.payback_months) else (GREEN if r.payback_months <= 6 else ORANGE))
    html += trow([cell(f"<span style='display:inline-block;width:8px;height:8px;border-radius:50%;background:{COL[chn]};margin-right:8px'></span>{chn}", wid[0], TXT, True, "left"),
                  cell(money(r.ad_spend) if paid else "&ndash;", wid[1]), cell(f"{int(r.new_customers):,}", wid[2]),
                  cell(f"${r.cac:.2f}" if paid else "&ndash;", wid[3]),
                  cell("&ndash;" if np.isnan(chg) else pct(chg), wid[4], RED if (not np.isnan(chg) and chg > .1) else MUTED),
                  cell(f"${r.ltv_3:.2f}", wid[5]), cell(f"${r.ltv_6:.2f}", wid[6]),
                  cell(f"${r.ltv_12:.2f}" if ltv12_ok else "too early", wid[7], TXT if ltv12_ok else DIM),
                  cell(f"{r.ltv12_to_cac:.2f}x" if (paid and ltv12_ok) else "&ndash;", wid[8]),
                  cell(pb, wid[9], pbc, True), cell(money(r.profit_after_marketing_in_year), wid[10], GREEN if r.profit_after_marketing_in_year > 0 else RED, True)])
tot_sp, tot_new = d.ad_spend.sum(), d.new_customers.sum()
paid_new = d.loc[PAID].new_customers.sum()
html += trow([cell("Total", wid[0], TXT, True, "left"), cell(money(tot_sp), wid[1], bold=True), cell(f"{int(tot_new):,}", wid[2], bold=True),
              cell(f"${tot_sp / paid_new:.2f}", wid[3], bold=True), cell("", wid[4]), cell("", wid[5]), cell("", wid[6]), cell("", wid[7]), cell("", wid[8]), cell("", wid[9]),
              cell(money(d.profit_after_marketing_in_year.sum()), wid[10], GREEN, True)])
body += card(16, 126, 1248, 222, html + f"<div style='font-size:10px;color:{DIM};margin-top:8px'>LTV = contribution margin per customer in their first 3 / 6 / 12 months. Payback = months until LTV covers CAC (first-order month = 1). {YEAR} customers: early read; LTV 12m needs 12 months of history.</div>",
             f"Channel scorecard, customers won in {YEAR}")

# CAC by month (all 36 months)
cm_ = cac_m[cac_m.channel.isin(PAID)]
xl = sorted(cm_.year_month.unique())
ser = [(chn, COL[chn], [cm_[(cm_.channel == chn) & (cm_.year_month == x)].cac.mean() if len(cm_[(cm_.channel == chn) & (cm_.year_month == x)]) else np.nan for x in xl], False) for chn in PAID]
xlab = [pd.Timestamp(x + "-01").strftime("%b %y") if x.endswith("-01") or x.endswith("-07") else "" for x in xl]
body += card(16, 360, 612, 344, legend([(c, COL[c]) for c in PAID]) + svg_lines(ser, xlab, 584, 262, ymin=0, ymax=48, yfmt=lambda v: f"${v:.0f}", pad=(10, 10, 22, 40)),
             "CAC by month, all years (this visual ignores the Year slicer)")

# LTV vs CAC small multiples (customers won in YEAR)
sm = ""
for i, chn in enumerate(PAID):
    cvv = cv[(cv.channel == chn) & (cv.cohort_year == YEAR)].sort_values("month_offset")
    cac = d.loc[chn, "cac"]
    vals = list(cvv.ltv)
    s = svg_lines([("LTV", COL[chn], vals, False), ("CAC", RED, [cac] * len(vals), True)], [str(n) if n % 3 == 0 else "" for n in cvv.month_offset],
                  194, 236, ymin=0, ymax=80, yfmt=lambda v: f"${v:.0f}", pad=(8, 6, 20, 32))
    sm += f"<div style='position:absolute;left:{14 + i * 200}px;top:52px'><div style='font-size:11.5px;color:{MUTED};margin-left:32px'>{chn} &middot; CAC ${cac:.0f}</div>{s}</div>"
body += card(640, 360, 624, 344, legend([("Cumulative LTV per customer", "#FAFAFA"), ("CAC", RED)]) + sm, f"Does a customer won in {YEAR} pay back its CAC?")
pages["page2_channels"] = page(body)

# ====================================================================== PAGE 3: RETENTION
COH = 2024
body = header("Retention") + slicer(16, "Cohort year", str(COH), 150) + slicer(178, "Channel", "All", 150) + slicer(340, "First discount code", "All", 200)
c24 = cust[cust.cohort_year == COH]
o24 = orders[orders.customer_id.isin(c24.customer_id)]
m1 = o24[o24.months_since_first == 1].customer_id.nunique() / len(c24)
rep = o24[(o24.order_seq >= 2) & (o24.months_since_first <= 11)].customer_id.nunique() / len(c24)
body += kpi(16, 126, 300, 112, "Month-1 retention", f"{m1:.1%}", "share of customers who order again the month after joining", MUTED)
body += kpi(16, 250, 300, 112, "12-month repeat rate", f"{rep:.1%}", "placed a 2nd order within their first 12 months", MUTED)
body += kpi(16, 374, 300, 112, "Customers in selection", f"{len(c24):,}", f"first order in {COH}", MUTED)

# cohort matrix
r = rt[rt.cohort_month.str.startswith(str(COH))]
def shade(v):
    if pd.isna(v):
        return "transparent"
    a = min(v / .12, 1)
    return f"rgba(34,197,94,{.10 + .75 * a:.2f})"
hdrs = "".join(f"<div style='width:56px;text-align:center;color:{DIM}'>M{n}</div>" for n in range(13))
mat = f"<div style='display:flex;font-size:11px;height:22px;align-items:center'><div style='width:80px;color:{DIM}'>Cohort</div><div style='width:62px;text-align:right;color:{DIM};margin-right:6px'>Customers</div>{hdrs}</div>"
for _, rr in r.iterrows():
    cells = "".join(f"<div style='width:54px;margin:1px;height:21px;line-height:21px;text-align:center;border-radius:3px;background:{shade(rr[str(n)]) if n else '#1F2937'};color:{TXT}'>"
                    f"{'' if pd.isna(rr[str(n)]) else f'{rr[str(n)]:.0%}' if n == 0 else f'{rr[str(n)]:.1%}'}</div>" for n in range(13))
    mat += f"<div style='display:flex;font-size:11px;align-items:center'><div style='width:80px;color:{MUTED}'>{rr.cohort_month}</div><div style='width:62px;text-align:right;color:{MUTED};margin-right:6px'>{int(rr.cohort_size):,}</div>{cells}</div>"
body += card(328, 126, 936, 360, mat, "Cohort retention: share of each month's new customers who order in month n")

# retention curve by channel (months 1-12)
ser = [(chn, COL[chn], [rc.loc[chn, f"m{n}"] * 100 for n in range(1, 13)], False) for chn in CH.channel]
body += card(16, 498, 612, 206, legend([(c, COL[c]) for c in CH.channel]) + svg_lines(ser, [f"M{n}" for n in range(1, 13)], 584, 146, ymin=0, ymax=16, yfmt=lambda v: f"{v:.0f}%", pad=(6, 10, 20, 36)),
             f"Retention curve by channel ({COH} customers)")

# repeat rate by first discount code, clustered by channel
codes = ["(none)", "FREESHIP", "WELCOME15", "WELCOME30"]
# same selection as the slicers: 2024 customers (all observed 12+ months), groups of 100+ customers
_rep = set(o24[(o24.order_seq >= 2) & (o24.months_since_first <= 11)].customer_id)
dc = (c24.assign(rep=c24.customer_id.isin(_rep)).groupby(["acquisition_channel", "first_discount_code"])
      .agg(customers=("customer_id", "count"), repeat_rate_12m=("rep", "mean")).reset_index())
dc = dc[dc.customers >= 100]
print(dc.round(4).to_string())
W3, H3 = 596, 146
Y3 = lambda v: 6 + (1 - v / .8) * (H3 - 26)
g = []
for kk in range(5):
    v = .8 * kk / 4
    g.append(f"<line x1='36' x2='{W3}' y1='{Y3(v):.1f}' y2='{Y3(v):.1f}' stroke='#1F1F1F'/><text x='30' y='{Y3(v) + 4:.1f}' fill='{DIM}' font-size='10' text-anchor='end'>{v:.0%}</text>")
gw = (W3 - 40) / len(codes)
for i, code in enumerate(codes):
    for j, chn in enumerate(CH.channel):
        q = dc[(dc.acquisition_channel == chn) & (dc.first_discount_code == code)]
        if len(q):
            v = q.repeat_rate_12m.iloc[0]
            x = 40 + i * gw + 14 + j * (gw - 28) / 4
            g.append(f"<rect x='{x:.1f}' y='{Y3(v):.1f}' width='{(gw - 28) / 4 - 3:.1f}' height='{Y3(0) - Y3(v):.1f}' rx='2' fill='{COL[chn]}'/>")
    g.append(f"<text x='{40 + i * gw + gw / 2:.1f}' y='{H3 - 4}' fill='{DIM}' font-size='10.5' text-anchor='middle'>{code}</text>")
body += card(640, 498, 624, 206, legend([(c, COL[c]) for c in CH.channel]) + f"<svg width='{W3}' height='{H3}'>{''.join(g)}</svg>",
             "12-month repeat rate by first-order discount code, within each channel")
pages["page3_retention"] = page(body)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=2)
    for name, html in pages.items():
        f = OUT / f"{name}.html"
        f.write_text(html)
        pg.goto(f.as_uri())
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / f"{name}.png"))
        f.unlink()
    b.close()
print("attention items:", ATTN)
print("retention page KPIs:", round(m1, 4), round(rep, 4), len(c24))
