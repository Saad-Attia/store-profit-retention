"""
03_analysis.py
--------------
Answers the five business questions from the clean star schema and writes:
  outputs/tables/*.csv   result tables (the Power BI and SQL numbers must match these)
  outputs/charts/*.png   charts for the README
  outputs/findings.md    the findings, every number produced here

Definitions (used identically in SQL and DAX):
  net revenue           = net product sales - refunds
  contribution margin   = net revenue + shipping charged - cost of goods - shipping cost - payment fees
  profit after marketing= contribution margin - ad spend
  new customer          = customer whose first order falls in the period
  CAC                   = channel ad spend in the period / new customers of that channel in the period
  month n (offset)      = calendar months between a customer's first order and the order (first month = 0)
  cumulative LTV at n   = contribution margin per customer from months 0..n, only customers observed for n+1 months
  LTV 3m / 6m / 12m     = cumulative LTV at month 2 / 5 / 11 (the customer's first 3 / 6 / 12 months)
  payback (months)      = first month offset where cumulative LTV >= CAC, plus 1 (so "2" = paid back by the 2nd month)
  12-month repeat rate  = eligible customers (observed 12+ months) with a 2nd order within months 0..11

Run:  python 03_analysis.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
CLEAN, TAB, CH = ROOT / "data" / "clean", ROOT / "outputs" / "tables", ROOT / "outputs" / "charts"
TAB.mkdir(parents=True, exist_ok=True)
CH.mkdir(parents=True, exist_ok=True)

o = pd.read_csv(CLEAN / "fact_orders.csv", parse_dates=["order_date"])
c = pd.read_csv(CLEAN / "dim_customers.csv", parse_dates=["first_order_date", "cohort_month"])
a = pd.read_csv(CLEAN / "fact_ad_spend.csv", parse_dates=["date"])
ch_dim = pd.read_csv(CLEAN / "dim_channel.csv").sort_values("channel_order")
CHANNELS, PAID = list(ch_dim.channel), list(ch_dim[ch_dim.is_paid == 1].channel)
COLOR = dict(zip(ch_dim.channel, ch_dim.channel_color))
o["year"], a["year"] = o.order_date.dt.year, a.date.dt.year
o["month"], a["month"] = o.order_date.dt.to_period("M"), a.date.dt.to_period("M")
c["month"] = c.cohort_month.dt.to_period("M")
YEARS = [2023, 2024, 2025]


def save(df, name):
    df.to_csv(TAB / f"{name}.csv", index=False)
    return df


# =========================================================================== Q1: more profitable, or just selling more?
pl = o.groupby("year").agg(orders=("order_id", "count"), net_revenue=("net_revenue", "sum"), contribution_margin=("contribution_margin", "sum"),
                           refunds=("refunds", "sum"), discount=("discount", "sum"), gross_sales=("gross_sales", "sum"))
pl["ad_spend"] = a.groupby("year").spend.sum()
pl["profit_after_marketing"] = pl.contribution_margin - pl.ad_spend
pl["new_customers"] = c.groupby("cohort_year").size()
pl["active_customers"] = o.groupby("year").customer_id.nunique()
pl["aov"] = (o.groupby("year").net_sales.sum() / pl.orders)
pl["cm_pct"] = pl.contribution_margin / pl.net_revenue
pl["pam_pct"] = pl.profit_after_marketing / pl.net_revenue
pl["ad_spend_pct"] = pl.ad_spend / pl.net_revenue
pl["blended_cac"] = pl.ad_spend / c[c.acquisition_channel.isin(PAID)].groupby("cohort_year").size()
pl["repeat_revenue_share"] = o[o.is_first_order == 0].groupby("year").net_revenue.sum() / pl.net_revenue
save(pl.reset_index().round(4), "t01_pnl_by_year")

mk = o.groupby("month").agg(orders=("order_id", "count"), net_revenue=("net_revenue", "sum"), contribution_margin=("contribution_margin", "sum"),
                            new_customers=("is_first_order", "sum"))
mk["returning_customers"] = o[o.is_first_order == 0].groupby("month").customer_id.nunique()
mk["ad_spend"] = a.groupby("month").spend.sum()
mk = mk.fillna(0)
mk["profit_after_marketing"] = mk.contribution_margin - mk.ad_spend
mk = mk.reset_index().rename(columns={"month": "year_month"})
mk["year_month"] = mk.year_month.astype(str)
save(mk.round(2), "t02_monthly_kpis")

# =========================================================================== Q2: CAC by channel over time
new_m = c.groupby(["month", "acquisition_channel"]).size().rename("new_customers")
sp_m = a.groupby(["month", "channel"]).spend.sum().rename("spend")
sp_m.index.names = ["month", "acquisition_channel"]
cac_m = pd.concat([sp_m, new_m], axis=1).fillna(0).reset_index().rename(columns={"acquisition_channel": "channel"})
cac_m["cac"] = np.where(cac_m.channel.isin(PAID) & (cac_m.new_customers > 0), cac_m.spend / cac_m.new_customers, np.nan)
cac_m["year_month"] = cac_m.month.astype(str)
save(cac_m.drop(columns="month").round(2), "t03_cac_by_channel_month")


# =========================================================================== Q3/Q4: cohorts, LTV and payback
def ltv_curve(cust, max_n=12):
    """cumulative CM per customer for months 0..max_n, using only customers observed long enough"""
    oo = o[o.customer_id.isin(cust.customer_id)]
    obs = cust.set_index("customer_id").months_observed
    rows = []
    for n in range(max_n + 1):
        elig = obs[obs >= n + 1].index
        if len(elig) == 0:
            rows.append((n, np.nan, 0))
            continue
        cm = oo[oo.customer_id.isin(elig) & (oo.months_since_first <= n)].contribution_margin.sum()
        rows.append((n, cm / len(elig), len(elig)))
    return pd.DataFrame(rows, columns=["month_offset", "ltv", "eligible_customers"])


def repeat_12(cust):
    elig = cust[cust.months_observed >= 12]
    if len(elig) == 0:
        return np.nan, 0
    rep = o[o.customer_id.isin(elig.customer_id) & (o.order_seq >= 2) & (o.months_since_first <= 11)].customer_id.nunique()
    return rep / len(elig), len(elig)


curves, summ = [], []
for yr in YEARS:
    for chn in CHANNELS:
        cust = c[(c.cohort_year == yr) & (c.acquisition_channel == chn)]
        if len(cust) == 0:
            continue
        cv = ltv_curve(cust).assign(channel=chn, cohort_year=yr)
        curves.append(cv)
        spend = a[(a.year == yr) & (a.channel == chn)].spend.sum()
        cac = spend / len(cust) if chn in PAID else np.nan
        paid_back = cv[(cv.ltv >= cac) & cv.ltv.notna()] if chn in PAID else cv.iloc[0:0]
        payback = int(paid_back.month_offset.min()) + 1 if len(paid_back) else np.nan
        rr, n_elig = repeat_12(cust)
        first = o[o.customer_id.isin(cust.customer_id) & (o.is_first_order == 1)]
        in_year_cm = o[(o.year == yr) & (o.acquisition_channel == chn)].contribution_margin.sum()
        summ.append(dict(cohort_year=yr, channel=chn, ad_spend=spend, new_customers=len(cust), cac=cac,
                         first_order_aov=first.net_sales.mean(), first_order_cm=first.contribution_margin.mean(),
                         ltv_3=cv.ltv[2], ltv_6=cv.ltv[5], ltv_12=cv.ltv[11], ltv_12_eligible=cv.eligible_customers[11],
                         ltv12_to_cac=cv.ltv[11] / cac if chn in PAID else np.nan,
                         payback_months=payback, repeat_rate_12m=rr, repeat_eligible=n_elig,
                         cm_in_year_all_cohorts=in_year_cm, profit_after_marketing_in_year=in_year_cm - spend))
curves = save(pd.concat(curves).round(2), "t05_ltv_curves")
chs = save(pd.DataFrame(summ).round(4), "t04_channel_summary")

# cohort retention matrix (share of each monthly cohort that orders in month n)
size = c.groupby("month").size()
act = o.assign(cm_=o.customer_id.map(c.set_index("customer_id").month)).groupby(["cm_", "months_since_first"]).customer_id.nunique()
ret = (act.unstack() .div(size, axis=0))
ret.index = ret.index.astype(str)
ret_out = ret.loc[:, range(0, 13)].reset_index().rename(columns={"cm_": "cohort_month"})
ret_out.insert(1, "cohort_size", size.values)
save(ret_out.round(4), "t06_cohort_retention")
# retention by channel (2024 cohorts, all observed 12+ months)
rc = []
for chn in CHANNELS:
    cust = c[(c.cohort_year == 2024) & (c.acquisition_channel == chn)]
    oo = o[o.customer_id.isin(cust.customer_id)]
    rc.append({"channel": chn, **{f"m{n}": oo[oo.months_since_first == n].customer_id.nunique() / len(cust) for n in range(13)}})
save(pd.DataFrame(rc).round(4), "t07_retention_by_channel_2024")

# =========================================================================== Q5: first-order discount codes
elig = c[c.months_observed >= 12].copy()
rep_ids = set(o[(o.order_seq >= 2) & (o.months_since_first <= 11)].customer_id)
elig["repeat_12m"] = elig.customer_id.isin(rep_ids)
cm12 = o[o.months_since_first <= 11].groupby("customer_id").contribution_margin.sum()
elig["ltv_12"] = elig.customer_id.map(cm12)
dc = elig.groupby(["acquisition_channel", "first_discount_code"]).agg(customers=("customer_id", "count"), repeat_rate_12m=("repeat_12m", "mean"),
                                                                     ltv_12=("ltv_12", "mean")).reset_index()
dc = dc[dc.customers >= 100]
save(dc.round(4), "t08_discount_code_by_channel")
dc_all = elig.groupby("first_discount_code").agg(customers=("customer_id", "count"), repeat_rate_12m=("repeat_12m", "mean"), ltv_12=("ltv_12", "mean")).reset_index()
save(dc_all.round(4), "t09_discount_code_all")

# =========================================================================== scenario: TikTok kept at its 2024 test budget in 2025
t25 = chs[(chs.cohort_year == 2025) & (chs.channel == "TikTok Ads")].iloc[0]
t24 = chs[(chs.cohort_year == 2024) & (chs.channel == "TikTok Ads")].iloc[0]
cm_from_2025_cohort = o[(o.year == 2025) & (o.acquisition_channel == "TikTok Ads") & o.customer_id.isin(c[c.cohort_year == 2025].customer_id)].contribution_margin.sum()
cm_per_new_2025 = cm_from_2025_cohort / t25.new_customers
alt_spend = t24.ad_spend                                   # same budget as the 2024 test
alt_customers = alt_spend / t24.cac                       # at the 2024 CAC
alt_profit = alt_customers * cm_per_new_2025 - alt_spend
act_profit = cm_from_2025_cohort - t25.ad_spend
scen = pd.DataFrame([dict(scenario="Actual 2025 (scaled TikTok)", tiktok_spend=t25.ad_spend, new_tiktok_customers=t25.new_customers,
                          cm_in_2025_from_new_customers=cm_from_2025_cohort, profit_from_new_tiktok_customers=act_profit),
                     dict(scenario="TikTok kept at 2024 test budget", tiktok_spend=alt_spend, new_tiktok_customers=alt_customers,
                          cm_in_2025_from_new_customers=alt_customers * cm_per_new_2025, profit_from_new_tiktok_customers=alt_profit)])
scen["difference_vs_actual"] = scen.profit_from_new_tiktok_customers - act_profit
save(scen.round(0), "t10_tiktok_scenario")

# Meta: WELCOME30 vs WELCOME15 (same channel, so the channel mix does not distort the comparison)
m30 = dc[(dc.acquisition_channel == "Meta Ads") & (dc.first_discount_code == "WELCOME30")].iloc[0]
m15 = dc[(dc.acquisition_channel == "Meta Ads") & (dc.first_discount_code == "WELCOME15")].iloc[0]
meta30_2025 = len(c[(c.cohort_year == 2025) & (c.acquisition_channel == "Meta Ads") & (c.first_discount_code == "WELCOME30")])

# =========================================================================== charts
BG, CARD, TXT, MUT, GRID = "#000000", "#0A0A0A", "#FAFAFA", "#A3A3A3", "#262626"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUT, "text.color": TXT,
                     "xtick.color": MUT, "ytick.color": MUT, "grid.color": GRID, "font.family": "Inter", "font.size": 11,
                     "axes.titleweight": "bold", "axes.titlesize": 14, "axes.spines.top": False, "axes.spines.right": False})
k = lambda v: f"${v / 1e3:,.0f}K"

# 1 revenue vs profit after marketing
fig, ax = plt.subplots(figsize=(12, 5.2))
x = np.arange(len(YEARS))
ax.bar(x - .2, pl.net_revenue / 1e6, .38, color="#3B82F6", label="Net revenue")
ax.bar(x + .2, pl.profit_after_marketing / 1e6, .38, color="#22C55E", label="Profit after marketing")
for i, y in enumerate(YEARS):
    ax.text(i - .2, pl.net_revenue[y] / 1e6 + .04, f"${pl.net_revenue[y] / 1e6:.2f}M", ha="center", fontsize=10)
    ax.text(i + .2, pl.profit_after_marketing[y] / 1e6 + .04, f"${pl.profit_after_marketing[y] / 1e6:.2f}M\n{pl.pam_pct[y]:.1%} of revenue", ha="center", fontsize=10)
ax.set_xticks(x, [str(y) for y in YEARS]); ax.set_ylabel("$M"); ax.grid(axis="y", alpha=.6)
_g = lambda col: pl.loc[2025, col] / pl.loc[2024, col] - 1
ax.set_title(f"2025: net revenue {_g('net_revenue'):+.0%}, profit after marketing {_g('profit_after_marketing'):+.0%}")
ax.legend(frameon=False, loc="upper left")
fig.tight_layout(); fig.savefig(CH / "01_revenue_vs_profit.png", dpi=150); plt.close(fig)

# 2 CAC by channel (monthly)
fig, ax = plt.subplots(figsize=(12, 5))
for chn in PAID:
    d = cac_m[cac_m.channel == chn].dropna(subset=["cac"])
    ax.plot(d.month.dt.to_timestamp(), d.cac, color=COLOR[chn], lw=2.4, label=chn)
ax.set_ylabel("CAC ($ per new customer)"); ax.grid(axis="y", alpha=.6); ax.legend(frameon=False, ncol=3, loc="upper left")
ax.set_title("Cost to win a customer: Meta and TikTok got more expensive as spend rose")
fig.tight_layout(); fig.savefig(CH / "02_cac_by_channel.png", dpi=150); plt.close(fig)

# 3 cohort heatmap (months 0-12)
hm = ret.loc[:, range(1, 13)]
fig, ax = plt.subplots(figsize=(12, 9))
from matplotlib.colors import LinearSegmentedColormap
cmap = LinearSegmentedColormap.from_list("dk", ["#0A0A0A", "#14532D", "#22C55E"])
im = ax.imshow(hm.values * 100, aspect="auto", cmap=cmap, vmin=0, vmax=12)
ax.set_xticks(range(12), [f"M{n}" for n in range(1, 13)]); ax.set_yticks(range(len(hm)), hm.index, fontsize=9)
for i in range(hm.shape[0]):
    for j in range(hm.shape[1]):
        v = hm.values[i, j]
        if not np.isnan(v):
            ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=7.5, color=TXT)
ax.set_title("Share of each monthly cohort that orders again, by months since first order")
ax.set_xlabel("Months since first order"); ax.grid(False)
fig.tight_layout(); fig.savefig(CH / "03_cohort_retention.png", dpi=150); plt.close(fig)

# 4 LTV curves vs CAC (2024 cohorts: full 12 months observed)
fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), sharey=True)
for ax, chn in zip(axes, PAID):
    for yr, ls in [(2024, "-"), (2025, "--")]:
        d = curves[(curves.channel == chn) & (curves.cohort_year == yr)]
        cac = chs[(chs.channel == chn) & (chs.cohort_year == yr)].cac.iloc[0]
        ax.plot(d.month_offset, d.ltv, ls, color=COLOR[chn], lw=2.4, label=f"LTV, {yr} customers")
        ax.axhline(cac, ls=ls, color="#EF4444", lw=1.4, alpha=.9 if yr == 2025 else .55, label=f"CAC {yr}: ${cac:.0f}")
    ax.set_title(chn); ax.set_xlabel("Months since first order (0 = first-order month)"); ax.grid(axis="y", alpha=.6); ax.legend(frameon=False, fontsize=8.5, loc="upper left")
axes[0].set_ylabel("Cumulative contribution margin per customer ($)")
fig.suptitle("Does a new customer pay back what it cost to win? (LTV vs CAC)", fontweight="bold", fontsize=14)
fig.tight_layout(); fig.savefig(CH / "04_ltv_vs_cac.png", dpi=150); plt.close(fig)

# 5 repeat rate by first discount code, within channel
fig, ax = plt.subplots(figsize=(12, 5))
codes = ["(none)", "FREESHIP", "WELCOME15", "WELCOME30"]
w = .2
for i, chn in enumerate(PAID + ["Email/Organic"]):
    d = dc[dc.acquisition_channel == chn].set_index("first_discount_code").reindex(codes)
    ax.bar(np.arange(len(codes)) + (i - 1.5) * w, d.repeat_rate_12m * 100, w, color=COLOR[chn], label=chn)
ax.set_xticks(range(len(codes)), codes); ax.set_ylabel("% who order again within 12 months"); ax.grid(axis="y", alpha=.6)
ax.set_title("Customers who joined with 30% off come back far less, in every channel"); ax.legend(frameon=False, ncol=4)
fig.tight_layout(); fig.savefig(CH / "05_repeat_by_discount_code.png", dpi=150); plt.close(fig)

# 6 profit after marketing by channel, 2025
d = chs[chs.cohort_year == 2025].set_index("channel").reindex(CHANNELS)
fig, ax = plt.subplots(figsize=(12, 4.6))
vals = d.profit_after_marketing_in_year
ax.barh(CHANNELS[::-1], vals[::-1] / 1e3, color=["#22C55E" if v > 0 else "#EF4444" for v in vals[::-1]])
for i, v in enumerate(vals[::-1]):
    ax.text(v / 1e3 + (8 if v > 0 else -8), i, k(v) if v > 0 else "-" + k(-v), va="center", ha="left" if v > 0 else "right")
ax.axvline(0, color=MUT, lw=1); ax.set_xlabel("$K, contribution margin of the channel's customers in 2025 minus 2025 ad spend"); ax.grid(axis="x", alpha=.6)
ax.set_title("2025 profit after marketing by acquisition channel")
fig.tight_layout(); fig.savefig(CH / "06_profit_by_channel_2025.png", dpi=150); plt.close(fig)

# =========================================================================== findings
P = lambda v: f"{v:.1%}"
y4, y5 = pl.loc[2024], pl.loc[2025]
row = lambda ch, yr: chs[(chs.channel == ch) & (chs.cohort_year == yr)].iloc[0]
me24, me25, go25, tk24, tk25, org25 = row("Meta Ads", 2024), row("Meta Ads", 2025), row("Google Ads", 2025), row("TikTok Ads", 2024), row("TikTok Ads", 2025), row("Email/Organic", 2025)
go24 = row("Google Ads", 2024)
pb = lambda v: "not within 12 months" if np.isnan(v) else f"{int(v)} months"
r24 = pd.DataFrame(rc).set_index("channel")
m1 = o[o.months_since_first == 1].groupby(o.customer_id.map(c.set_index("customer_id").cohort_year)).customer_id.nunique()
m1_24 = m1[2024] / len(c[c.cohort_year == 2024])
m1_25 = m1[2025] / len(c[(c.cohort_year == 2025) & (c.months_observed >= 2)])
tk_share_24 = (c[c.cohort_year == 2024].acquisition_channel == "TikTok Ads").mean()
tk_share_25 = (c[c.cohort_year == 2025].acquisition_channel == "TikTok Ads").mean()
f = f"""# Findings: Bramble & Co. store profit and retention (simulated data)

All numbers are produced by `python/03_analysis.py` from `data/clean/`. Years are calendar years; 2025 is the focus.

## 1. Selling more, earning less per dollar
- Net revenue grew **{y5.net_revenue / y4.net_revenue - 1:.0%}** in 2025 ({k(y4.net_revenue)} -> {k(y5.net_revenue)}), but profit after marketing grew only **{y5.profit_after_marketing / y4.profit_after_marketing - 1:.0%}** ({k(y4.profit_after_marketing)} -> {k(y5.profit_after_marketing)}).
- Profit after marketing fell from **{P(y4.pam_pct)}** to **{P(y5.pam_pct)}** of revenue, because ad spend grew **{y5.ad_spend / y4.ad_spend - 1:.0%}** ({k(y4.ad_spend)} -> {k(y5.ad_spend)}). Contribution margin held steady at {P(y4.cm_pct)} -> {P(y5.cm_pct)} of revenue, so the problem is marketing efficiency, not product margins.
- Blended paid CAC rose from **${y4.blended_cac:.2f}** to **${y5.blended_cac:.2f}**.

## 2. Cost to win a customer (CAC)
| Channel | CAC 2024 | CAC 2025 | Change | New customers 2025 |
|---|---|---|---|---|
| Meta Ads | ${me24.cac:.2f} | ${me25.cac:.2f} | {me25.cac / me24.cac - 1:+.0%} | {int(me25.new_customers):,} |
| Google Ads | ${go24.cac:.2f} | ${go25.cac:.2f} | {go25.cac / go24.cac - 1:+.0%} | {int(go25.new_customers):,} |
| TikTok Ads | ${tk24.cac:.2f} | ${tk25.cac:.2f} | {tk25.cac / tk24.cac - 1:+.0%} | {int(tk25.new_customers):,} |

TikTok spend went from {k(tk24.ad_spend)} (2024 test) to {k(tk25.ad_spend)} in 2025 and its CAC rose {tk25.cac / tk24.cac - 1:.0%}.

## 3. Who comes back (2024 customers, observed for 12+ months)
Month-1 retention fell from **{m1_24:.1%}** for 2024 cohorts to **{m1_25:.1%}** for Jan-Nov 2025 cohorts, mostly because a much larger share of 2025 customers came from TikTok ({tk_share_24:.0%} of new customers in 2024 vs {tk_share_25:.0%} in 2025).

| Channel | Month 1 | Month 3 | Month 6 | Month 12 | Repeat within 12 months |
|---|---|---|---|---|---|
""" + "\n".join(f"| {chn} | {r24.loc[chn, 'm1']:.1%} | {r24.loc[chn, 'm3']:.1%} | {r24.loc[chn, 'm6']:.1%} | {r24.loc[chn, 'm12']:.1%} | {row(chn, 2024).repeat_rate_12m:.1%} |" for chn in CHANNELS) + f"""

## 4. Does a customer pay back what it cost? (LTV = contribution margin per customer)
| Channel | Cohort | CAC | LTV 3m | LTV 6m | LTV 12m | LTV12 : CAC | Payback |
|---|---|---|---|---|---|---|---|
""" + "\n".join(f"| {r.channel} | {r.cohort_year} | ${r.cac:.2f} | ${r.ltv_3:.2f} | ${r.ltv_6:.2f} | " + (f"${r.ltv_12:.2f} | {r.ltv12_to_cac:.2f}" if r.ltv_12_eligible >= .5 * r.new_customers else "too early | n/a") + f" | {pb(r.payback_months)} |"
               for r in chs[(chs.cohort_year >= 2024) & chs.channel.isin(PAID)].itertuples()) + f"""

- LTV 3m / 6m / 12m = contribution margin per customer in their first 3 / 6 / 12 months. Payback = months until that margin covers the CAC (the first-order month counts as month 1). 2025 customers have not had 12 months yet, so their payback is an early read from the oldest 2025 customers.
- **Google Ads** is the best paid channel: a 2025 customer costs ${go25.cac:.2f} and pays it back within {pb(go25.payback_months)}.
- **Meta Ads** paid back within {pb(me24.payback_months)} for 2024 customers; at the 2025 CAC it takes {pb(me25.payback_months)}.
- **TikTok Ads** does not pay back within 12 months: 2024 customers earned ${tk24.ltv_12:.2f} each in their first year against a ${tk24.cac:.2f} CAC, and 2025 customers cost ${tk25.cac:.2f}.
- **Profit after marketing by channel in 2025:** """ + ", ".join(f"{r.channel} {('-' if r.profit_after_marketing_in_year < 0 else '')}{k(abs(r.profit_after_marketing_in_year))}" for r in chs[chs.cohort_year == 2025].itertuples()) + f""" (contribution margin from each channel's customers of all years, minus that channel's 2025 spend).

## 5. First-order discount codes
- Across all channels, customers who joined with **WELCOME30** reordered within 12 months **{dc_all.set_index('first_discount_code').repeat_rate_12m['WELCOME30']:.1%}** of the time, against **{dc_all.set_index('first_discount_code').repeat_rate_12m['(none)']:.1%}** with no code. Part of that gap is channel mix (most WELCOME30 customers come from TikTok), so compare within one channel:
- **Within Meta Ads:** WELCOME30 customers reordered {m30.repeat_rate_12m:.1%} vs {m15.repeat_rate_12m:.1%} for WELCOME15, and earned ${m30.ltv_12:.2f} vs ${m15.ltv_12:.2f} of contribution margin in their first 12 months.
- {meta30_2025:,} Meta customers joined with WELCOME30 in 2025. If they had behaved like WELCOME15 customers, they would have earned about **{k(meta30_2025 * (m15.ltv_12 - m30.ltv_12))}** more in their first year (estimate; it assumes the same customers would still have converted at 15% off).

## What to do
1. **Cut TikTok back to a test budget** and only scale it again when a cohort shows LTV above CAC. Keeping TikTok at its 2024 budget in 2025 would have changed profit from new TikTok customers in 2025 from -{k(-act_profit)} to {('-' if alt_profit < 0 else '')}{k(abs(alt_profit))}, about **{k(alt_profit - act_profit)}** better (estimate: 2024 CAC, 2025 first-year margin per customer).
2. **Set a CAC ceiling per channel from LTV**: for example, pay no more than the 6-month LTV (Meta 2024 customers: ${me24.ltv_6:.2f}). Meta's 2025 CAC (${me25.cac:.2f}) is above that, so new Meta creative or audiences are needed before adding budget.
3. **Move budget toward Google Ads**, which pays back fastest; test whether more spend keeps its CAC near ${go25.cac:.0f}.
4. **Replace WELCOME30 with WELCOME15 or free shipping** in paid campaigns, and test the effect on conversion before rolling it out.
5. **Track profit after marketing monthly**, not revenue, and review cohort LTV against CAC every quarter.
"""
(ROOT / "outputs" / "findings.md").write_text(f)
print(f)
