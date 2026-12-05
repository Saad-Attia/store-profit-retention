"""
02_clean_data.py
----------------
Cleans the raw Shopify, 3PL and ad-platform exports into a star schema and logs
every fix (with row counts) in data/clean/data_quality_log.csv.

Run:  python 02_clean_data.py
Output: ../data/clean/*.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)
DATA_END = pd.Period("2025-12", freq="M")
log = []


def note(issue, source, rows, action, impact=""):
    log.append(dict(step=len(log) + 1, issue=issue, source_file=source, rows_affected=int(rows), action=action, impact=impact))
    print(f"[{len(log):02d}] {issue}: {rows:,}")


# =========================================================================== orders: two export formats
o24 = pd.read_csv(RAW / "shopify_orders_2023_2024.csv", dtype=str, keep_default_na=False)
o25 = pd.read_csv(RAW / "shopify_orders_2025.csv", dtype=str, keep_default_na=False).rename(columns={
    "Name": "order_id", "Customer ID": "customer_id", "Created at": "created_at", "UTM Source": "utm_source",
    "Discount Code": "discount_code", "Shipping": "shipping_charged", "Financial Status": "financial_status"})
# parse each file with its own explicit format (never let pandas guess day vs month)
o24["order_ts"] = pd.to_datetime(o24.created_at.str[:19], format="%Y-%m-%dT%H:%M:%S")
o25["order_ts"] = pd.to_datetime(o25.created_at, format="%m/%d/%Y %H:%M")
note("Two date formats: 2025 export uses US MM/DD/YYYY, 2023-2024 export uses ISO with timezone", "shopify_orders_2025.csv", len(o25),
     "Parsed each file with its own explicit format; dropped the timezone suffix (all orders are store-local time)",
     "Guessing the format would have swapped day and month for every 2025 date with day <= 12")
orders = pd.concat([o24, o25], ignore_index=True)
orders["shipping_charged"] = orders.shipping_charged.astype(float)
raw_orders = len(orders)

lines = pd.read_csv(RAW / "shopify_order_lines.csv")
raw_lines = len(lines)
customers = pd.read_csv(RAW / "customers.csv", dtype={"customer_id": str})

# =========================================================================== test orders
test_cust = set(customers[customers.email.str.contains("test", case=False)].customer_id)
is_test = orders.customer_id.isin(test_cust) | orders.discount_code.str.upper().str.contains("TEST")
test_ids = set(orders[is_test].order_id)
n_test_lines = lines.order_id.isin(test_ids).sum()
note("Staff test orders (QA account, STAFFTEST code, TEST-SKU at $0.01)", "shopify_orders_*.csv", is_test.sum(),
     f"Removed the orders and their {n_test_lines} lines", "Not real customers or sales")
orders = orders[~is_test]
lines = lines[~lines.order_id.isin(test_ids)]
customers = customers[~customers.customer_id.isin(test_cust)]

# =========================================================================== voided orders
voided = orders.financial_status.str.lower() != "paid"
void_ids = set(orders[voided].order_id)
n_void_lines = lines.order_id.isin(void_ids).sum()
note("Voided orders (payment cancelled, never shipped)", "shopify_orders_*.csv", voided.sum(),
     f"Removed the orders and their {n_void_lines} lines", "Would overstate sales and first purchases")
orders = orders[~voided]
lines = lines[~lines.order_id.isin(void_ids)]

# =========================================================================== duplicate customers
customers["email_norm"] = customers.email.str.strip().str.lower()
customers["created_at"] = pd.to_datetime(customers.created_at)
customers = customers.sort_values(["email_norm", "created_at", "customer_id"])
master = customers.groupby("email_norm").customer_id.transform("first")
id_map = dict(zip(customers.customer_id, master))
n_dup = (customers.customer_id != master).sum()
moved = (orders.customer_id.map(id_map) != orders.customer_id).sum()
note("Duplicate customer records: same email typed with different case or spaces (guest checkout)", "customers.csv", n_dup,
     f"Matched on trimmed lower-case email, kept the oldest record, re-pointed {moved:,} orders to it",
     f"Without this, {n_dup:,} returning customers would count as new customers and lower the repeat rate")
orders["customer_id"] = orders.customer_id.map(id_map)
customers = customers[customers.customer_id == master].drop(columns="email_norm")

# =========================================================================== channel labels
CH = {"facebook": "Meta Ads", "meta": "Meta Ads", "fb": "Meta Ads", "meta_ads": "Meta Ads", "instagram": "Meta Ads",
      "google": "Google Ads", "google ads": "Google Ads", "adwords": "Google Ads", "google_cpc": "Google Ads",
      "tiktok": "TikTok Ads", "tiktok ads": "TikTok Ads", "tt_ads": "TikTok Ads",
      "email": "Email/Organic", "klaviyo": "Email/Organic", "direct": "Email/Organic", "(none)": "Email/Organic", "organic": "Email/Organic"}
key = orders.utm_source.str.strip().str.lower()
assert key.map(CH).notna().all(), set(key[key.map(CH).isna()])
note(f"Channel written {key.nunique()} different ways in the UTM source (facebook, FB, Meta, adwords, tt_ads...)", "shopify_orders_*.csv",
     (orders.utm_source != key.map(CH)).sum(), "Mapped every label to 4 channels: Meta Ads, Google Ads, TikTok Ads, Email/Organic",
     "Spend and customers can only be matched per channel after this")
orders["order_channel"] = key.map(CH)

# =========================================================================== discount codes
clean_code = orders.discount_code.str.strip().str.upper()
note("Discount codes with different case or extra spaces (welcome30, ' WELCOME30', 'Welcome15 ')", "shopify_orders_*.csv",
     (orders.discount_code != clean_code).sum(), "Trimmed and upper-cased; empty code = (none)", "Each code now groups correctly")
orders["discount_code"] = clean_code.replace("", "(none)")

# =========================================================================== order lines: double export
dup = lines.duplicated(["order_id", "sku", "quantity", "unit_price", "line_discount"])
note("Order lines exported twice (10-12 March 2025)", "shopify_order_lines.csv", dup.sum(), "Removed exact duplicate lines",
     f"${(lines[dup].unit_price * lines[dup].quantity - lines[dup].line_discount).sum():,.0f} of sales would have been counted twice")
lines = lines[~dup].copy()

# =========================================================================== products: missing cost
products = pd.read_csv(RAW / "products.csv")
ratio = (products.unit_cost / products.list_price).groupby(products.category).transform("median")
miss = products.unit_cost.isna()
note("Products with no unit cost entered", "products.csv", miss.sum(),
     "Filled with list price x the median cost ratio of the same category; flagged cost_imputed = 1",
     ", ".join(products[miss].sku))
products["cost_imputed"] = miss.astype(int)
products["unit_cost"] = products.unit_cost.fillna((products.list_price * ratio).round(2))

# =========================================================================== reconciliation of lines
clean_lines = len(lines)
assert raw_lines - n_test_lines - n_void_lines - dup.sum() == clean_lines
note("Line reconciliation", "shopify_order_lines.csv", clean_lines,
     f"{raw_lines:,} raw - {n_test_lines} test - {n_void_lines} voided - {dup.sum()} duplicates = {clean_lines:,} clean lines", "Balances exactly")

# =========================================================================== returns: appended twice
ret = pd.read_csv(RAW / "returns.csv", parse_dates=["return_date"])
rdup = ret.duplicated("return_id")
note("Returns appended to the log twice", "returns.csv", rdup.sum(), "Kept one row per return_id",
     f"${ret[rdup].refund_amount.sum():,.0f} of refunds would have been counted twice")
ret = ret[~rdup]
ret = ret[ret.order_id.isin(orders.order_id)]

# =========================================================================== shipping costs: missing in 3PL invoice
ship = pd.read_csv(RAW / "3pl_shipping_costs.csv")
lines = lines.merge(products[["sku", "unit_cost"]], on="sku")
lines["gross_sales"] = (lines.unit_price * lines.quantity).round(2)
lines["discount"] = lines.line_discount
lines["net_sales"] = (lines.gross_sales - lines.discount).round(2)
lines["cogs"] = (lines.unit_cost * lines.quantity).round(2)
agg = lines.groupby("order_id").agg(gross_sales=("gross_sales", "sum"), discount=("discount", "sum"), net_sales=("net_sales", "sum"),
                                    cogs=("cogs", "sum"), units=("quantity", "sum"))
orders = orders.join(agg, on="order_id").merge(ship, on="order_id", how="left")
orders["country"] = orders.customer_id.map(customers.set_index("customer_id").country)
orders["units_band"] = orders.units.clip(upper=4)
med = orders.groupby(["country", "units_band"]).carrier_cost.transform("median")
miss = orders.carrier_cost.isna()
note("Orders missing from the 3PL shipping invoice", "3pl_shipping_costs.csv", miss.sum(),
     "Imputed the median shipping cost for the same country and number of units; flagged shipping_cost_imputed = 1",
     f"${med[miss].sum():,.0f} of shipping cost added")
orders["shipping_cost_imputed"] = miss.astype(int)
orders["shipping_cost"] = orders.carrier_cost.fillna(med).round(2)

# =========================================================================== ad spend: three layouts
meta = pd.read_csv(RAW / "ads_meta.csv", parse_dates=["Day"]).rename(columns={"Day": "date", "Amount spent (USD)": "spend", "Link clicks": "clicks"})
goog = pd.read_csv(RAW / "ads_google.csv", parse_dates=["Day"]).rename(columns={"Day": "date", "Cost": "spend", "Clicks": "clicks"})
tik = pd.read_csv(RAW / "ads_tiktok.csv").rename(columns={"Date": "date", "Cost": "spend", "Clicks": "clicks"})
note("Google Ads cost stored as text ('$1,234.56')", "ads_google.csv", len(goog), "Removed $ and thousands separators, converted to number")
goog["spend"] = goog.spend.str.replace(r"[$,]", "", regex=True).astype(float)
tik["date"] = pd.to_datetime(tik.date, format="%d/%m/%Y")
note("TikTok export uses DD/MM/YYYY dates", "ads_tiktok.csv", len(tik), "Parsed with an explicit day-first format")

inv = pd.read_csv(RAW / "meta_monthly_invoices.csv")
cal = pd.DataFrame({"date": pd.date_range("2023-01-01", "2025-12-31")})
meta = cal.merge(meta, on="date", how="left")
gap = meta.spend.isna()
meta["month"] = meta.date.dt.to_period("M").astype(str)
remainder = inv.set_index("invoice_month").amount_billed_usd - meta.groupby("month").spend.sum()
n_gap = gap.groupby(meta.month).transform("sum")
meta.loc[gap, "spend"] = (meta.loc[gap, "month"].map(remainder) / n_gap[gap]).round(2)
meta.loc[gap, "clicks"] = (meta.loc[gap, "spend"] / (meta.spend.sum() / meta.clicks.sum())).round()
note("Meta daily export missing 8 days (11-18 Aug 2025)", "ads_meta.csv", gap.sum(),
     "Filled from the Meta monthly invoice: invoice total minus the days we have, split evenly over the missing days; flagged imputed = 1",
     f"${meta.loc[gap, 'spend'].sum():,.0f} of spend recovered; monthly totals now match the invoice to the cent")
meta["imputed"] = gap.astype(int)
assert np.allclose(meta.groupby("month").spend.sum().values, inv.set_index("invoice_month").amount_billed_usd.loc[sorted(meta.month.unique())].values, atol=0.05)

ads = pd.concat([meta.assign(channel="Meta Ads")[["date", "channel", "spend", "clicks", "imputed"]],
                 goog.assign(channel="Google Ads", imputed=0)[["date", "channel", "spend", "clicks", "imputed"]],
                 tik.assign(channel="TikTok Ads", imputed=0)[["date", "channel", "spend", "clicks", "imputed"]]], ignore_index=True)
ads["clicks"] = ads.clicks.astype(int)

# =========================================================================== customer facts: first order, cohort, sequence
orders = orders.sort_values(["customer_id", "order_ts", "order_id"]).reset_index(drop=True)
orders["order_date"] = orders.order_ts.dt.normalize()
orders["order_seq"] = orders.groupby("customer_id").cumcount() + 1
orders["is_first_order"] = (orders.order_seq == 1).astype(int)
first = orders[orders.is_first_order == 1].set_index("customer_id")
orders["acquisition_channel"] = orders.customer_id.map(first.order_channel)
fp = orders.customer_id.map(first.order_date).dt.to_period("M")
orders["months_since_first"] = (orders.order_date.dt.to_period("M") - fp).apply(lambda x: x.n)

refunds = ret.groupby("order_id").refund_amount.sum()
orders["refunds"] = orders.order_id.map(refunds).fillna(0).round(2)
orders["net_revenue"] = (orders.net_sales - orders.refunds).round(2)
# payment processing: Shopify Payments standard online rate, 2.9% + $0.30 per order (assumption, documented in README)
orders["payment_fees"] = (0.029 * (orders.net_sales + orders.shipping_charged) + 0.30).round(2)
# contribution margin = net revenue + shipping charged - cost of goods - shipping cost - payment fees
# (returned goods are written off, so their cost is not recovered)
orders["contribution_margin"] = (orders.net_revenue + orders.shipping_charged - orders.cogs - orders.shipping_cost - orders.payment_fees).round(2)

dim_customers = first.reset_index()[["customer_id", "order_date", "order_channel", "discount_code", "country"]].rename(columns={
    "order_date": "first_order_date", "order_channel": "acquisition_channel", "discount_code": "first_discount_code"})
dim_customers["cohort_month"] = dim_customers.first_order_date.dt.to_period("M").dt.start_time
dim_customers["cohort_year"] = dim_customers.first_order_date.dt.year
dim_customers["months_observed"] = (DATA_END - dim_customers.first_order_date.dt.to_period("M")).apply(lambda x: x.n) + 1
tot = orders.groupby("customer_id").agg(total_orders=("order_id", "count"), lifetime_cm=("contribution_margin", "sum"))
dim_customers = dim_customers.join(tot, on="customer_id")
dim_customers["is_repeat_customer"] = (dim_customers.total_orders > 1).astype(int)
dim_customers["accepts_marketing"] = dim_customers.customer_id.map(customers.set_index("customer_id").accepts_marketing)
dim_customers["lifetime_cm"] = dim_customers.lifetime_cm.round(2)
dim_customers["cohort_label"] = dim_customers.cohort_month.dt.strftime("%Y-%m")   # text label for matrix rows

# =========================================================================== write the star schema
dates = pd.DataFrame({"date": pd.date_range("2023-01-01", "2025-12-31")})
dates["year"] = dates.date.dt.year
dates["quarter"] = "Q" + dates.date.dt.quarter.astype(str)
dates["month_no"] = dates.date.dt.month
dates["month_name"] = dates.date.dt.strftime("%b")
dates["month_start"] = dates.date.dt.to_period("M").dt.start_time
dates["year_month"] = dates.date.dt.strftime("%Y-%m")
dates["month_label"] = dates.date.dt.strftime("%b %Y")
dates["day_of_week"] = dates.date.dt.strftime("%a")

dim_channel = pd.DataFrame(dict(channel=["Meta Ads", "Google Ads", "TikTok Ads", "Email/Organic"], channel_order=[1, 2, 3, 4],
                                is_paid=[1, 1, 1, 0], channel_color=["#3B82F6", "#22C55E", "#F97316", "#A78BFA"]))

fo = orders[["order_id", "order_date", "customer_id", "order_channel", "acquisition_channel", "discount_code", "order_seq", "is_first_order",
             "months_since_first", "units", "gross_sales", "discount", "net_sales", "refunds", "net_revenue", "shipping_charged",
             "cogs", "shipping_cost", "payment_fees", "contribution_margin", "shipping_cost_imputed"]].copy()
for c in ["gross_sales", "discount", "net_sales", "cogs"]:
    fo[c] = fo[c].round(2)
fl = lines.merge(orders[["order_id", "order_date", "customer_id", "acquisition_channel"]], on="order_id")
fl = fl.sort_values(["order_date", "order_id", "sku"]).reset_index(drop=True)
fl["line_id"] = np.arange(1, len(fl) + 1)
fl = fl[["line_id", "order_id", "order_date", "customer_id", "acquisition_channel", "sku", "quantity", "unit_price", "gross_sales", "discount", "net_sales", "cogs"]]
fr = ret.merge(orders[["order_id", "order_date", "customer_id", "acquisition_channel"]], on="order_id")
fr = fr[["return_id", "order_id", "order_date", "return_date", "customer_id", "acquisition_channel", "sku", "return_qty", "refund_amount"]]

out = {"dim_date": dates, "dim_channel": dim_channel, "dim_customers": dim_customers, "dim_products": products,
       "fact_orders": fo, "fact_order_lines": fl, "fact_returns": fr, "fact_ad_spend": ads.sort_values(["date", "channel"])}
for name, df in out.items():
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d")
    df.to_csv(CLEAN / f"{name}.csv", index=False)
    print(f"  {name:18s} {len(df):>8,} rows")

# final checks
assert abs(fl.net_sales.sum() - fo.net_sales.sum()) < 1
assert fo.order_id.is_unique and dim_customers.customer_id.is_unique
assert (fo.groupby("customer_id").is_first_order.sum() == 1).all()
note("Order reconciliation", "shopify_orders_*.csv", len(fo),
     f"{raw_orders:,} raw - {is_test.sum()} test - {voided.sum()} voided = {len(fo):,} clean orders; line and order net sales match (${fo.net_sales.sum():,.2f})", "Balances exactly")
pd.DataFrame(log).to_csv(CLEAN / "data_quality_log.csv", index=False)
print(f"\n{len(log)} log entries written")
