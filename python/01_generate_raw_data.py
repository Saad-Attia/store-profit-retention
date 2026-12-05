"""
01_generate_raw_data.py
-----------------------
Generates a SIMULATED dataset for Bramble & Co., a fictional direct-to-consumer
skincare store selling online in the US and Canada (launched Jan 2023; data to Dec 2025).

The data is built to behave like real Shopify + ad-platform exports:
  * four acquisition channels (Meta Ads, Google Ads, TikTok Ads, Email/Organic)
  * paid-channel CAC that changes with spend (TikTok scaled up in 2025)
  * first-order discount codes that change how often customers come back
  * repeat purchases that decay month by month (cohort behaviour)
  * returns, shipping costs and free-shipping thresholds
  * 12 kinds of data-quality problems found in real exports (see README)

Run:  python 01_generate_raw_data.py
Output: ../data/raw/*.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2025-12-31")
MONTHS = pd.period_range("2023-01", "2025-12", freq="M")
SEASON = {1: .90, 2: .85, 3: .95, 4: 1.0, 5: 1.0, 6: .95, 7: .90, 8: .95, 9: 1.0, 10: 1.05, 11: 1.45, 12: 1.30}
CHANNELS = ["Meta Ads", "Google Ads", "TikTok Ads", "Email/Organic"]

# --------------------------------------------------------------------------- products
CATS = {  # category: (price range, cost ratio range, weight)
    "Cleansers": ((18, 28), (.32, .40), .20),
    "Serums": ((34, 58), (.28, .36), .22),
    "Moisturizers": ((28, 44), (.31, .38), .20),
    "Body": ((16, 26), (.36, .44), .16),
    "Bundles": ((62, 88), (.36, .42), .10),
    "Accessories": ((9, 15), (.40, .48), .12),
}
NAMES = {
    "Cleansers": ["Gentle Foam Cleanser", "Oat Milk Cleanser", "Clay Detox Cleanser", "Micellar Water", "Cleansing Balm", "Gel Cleanser"],
    "Serums": ["Vitamin C Serum", "Niacinamide Serum", "Retinol Night Serum", "Hyaluronic Serum", "Peptide Serum", "Brightening Drops", "Bakuchiol Serum"],
    "Moisturizers": ["Daily Moisturizer", "Barrier Cream", "Gel Moisturizer", "Night Cream", "SPF 30 Day Cream", "Eye Cream"],
    "Body": ["Body Lotion", "Body Wash", "Hand Cream", "Body Scrub", "Body Oil", "Foot Balm"],
    "Bundles": ["Starter Routine Set", "Glow Set", "Night Routine Set", "Travel Kit", "Barrier Repair Set"],
    "Accessories": ["Bamboo Headband", "Silicone Brush", "Cotton Rounds", "Gua Sha Stone", "Travel Pouch", "Jade Roller"],
}
rows = []
for cat, ((lo, hi), (clo, chi), _) in CATS.items():
    for i, name in enumerate(NAMES[cat]):
        price = round(rng.uniform(lo, hi)) - 0.01 + 1
        rows.append(dict(sku=f"{cat[:3].upper()}-{i + 1:02d}", product_name=name, category=cat,
                         list_price=round(price, 2), unit_cost=round(price * rng.uniform(clo, chi), 2)))
products = pd.DataFrame(rows)
cat_weight = products.category.map({c: w for c, (_, _, w) in CATS.items()})
SKU_W_DEFAULT = (cat_weight / cat_weight.sum()).values
# Google searchers buy more serums and sets; TikTok buyers buy cheap single items
tilt_g = products.category.map({"Serums": 1.6, "Bundles": 1.8, "Accessories": .5}).fillna(1.0).values
tilt_t = products.category.map({"Accessories": 2.2, "Body": 1.5, "Bundles": .35, "Serums": .8}).fillna(1.0).values
SKU_W = {"Google Ads": (SKU_W_DEFAULT * tilt_g) / (SKU_W_DEFAULT * tilt_g).sum(),
         "TikTok Ads": (SKU_W_DEFAULT * tilt_t) / (SKU_W_DEFAULT * tilt_t).sum()}
PRICE = products.set_index("sku").list_price
SKUS = products.sku.values

# --------------------------------------------------------------------------- ad spend + new customers per day
def monthly_spend(ch, p):
    s = SEASON[p.month]
    if ch == "Meta Ads":
        return {2023: 16000, 2024: 20000, 2025: 26000}[p.year] * s
    if ch == "Google Ads":
        return (8000 if p.year == 2023 else 9000) * s
    if ch == "TikTok Ads":                       # tested in 2024, scaled hard in 2025
        if p.year == 2023:
            return 0.0
        if p.year == 2024:
            return 4000 * s
        return {1: 10000, 2: 18000}.get(p.month, 30000) * s
    return 0.0


def target_cac(ch, p, spend):
    if ch == "Meta Ads":  # creative fatigue: CAC climbs through 2025 as spend rises
        return {2023: 30.0, 2024: 32.0}.get(p.year, 34 + 12 * (p.month - 1) / 11)
    if ch == "Google Ads":
        return {2023: 37.0, 2024: 38.0}.get(p.year, 40.0)
    if ch == "TikTok Ads":  # diminishing returns as spend scales
        return 19 + 0.6 * (spend / SEASON[p.month]) / 1000
    return None


spend_rows, new_cust = [], []  # new_cust: (date, channel)
for p in MONTHS:
    days = pd.date_range(p.start_time, p.end_time.normalize(), freq="D")
    wk = np.where(days.dayofweek >= 5, 1.12, 0.96) * rng.normal(1, .08, len(days))
    wk = wk / wk.sum()
    for ch in CHANNELS:
        if ch == "Email/Organic":
            n = int(230 * SEASON[p.month] * (1 + 0.010 * (p.ordinal - MONTHS[0].ordinal)) * rng.normal(1, .05))
            share = np.ones(len(days)) / len(days)
        else:
            spend = monthly_spend(ch, p)
            if spend == 0:
                continue
            cac = target_cac(ch, p, spend) * rng.normal(1, .05)
            n = int(round(spend / cac))
            daily = spend * wk
            clicks = (daily / {"Meta Ads": 0.85, "Google Ads": 1.45, "TikTok Ads": 0.48}[ch] * rng.normal(1, .07, len(days))).astype(int)
            for d, sp, ck in zip(days, daily, clicks):
                spend_rows.append((d, ch, round(sp, 2), ck))
            share = wk
        counts = rng.multinomial(n, share)
        for d, c in zip(days, counts):
            new_cust += [(d, ch)] * c

spend = pd.DataFrame(spend_rows, columns=["date", "channel", "spend", "clicks"])
nc = pd.DataFrame(new_cust, columns=["first_date", "channel"])
nc["customer_id"] = [f"C{100000 + i}" for i in range(len(nc))]

# --------------------------------------------------------------------------- first-order discount codes
CODE_MIX = {
    "TikTok Ads": (["WELCOME30", "", "FREESHIP"], [.70, .20, .10]),
    "Meta Ads": (["WELCOME15", "WELCOME30", ""], [.55, .15, .30]),
    "Google Ads": (["WELCOME15", "", "FREESHIP"], [.25, .65, .10]),
    "Email/Organic": (["", "WELCOME15", "FREESHIP"], [.70, .20, .10]),
}
codes = np.empty(len(nc), dtype=object)
for ch, (opts, w) in CODE_MIX.items():
    m = (nc.channel == ch).values
    codes[m] = rng.choice(opts, size=m.sum(), p=w)
in_bfcm = lambda d: (d.month == 11 and d.day >= 20) or (d.month == 12 and d.day <= 2)
bf = nc.first_date.map(in_bfcm).values & (rng.random(len(nc)) < .40)
codes[bf] = "BFCM25"
nc["first_code"] = codes
nc["country"] = rng.choice(["US", "CA"], size=len(nc), p=[.88, .12])

# --------------------------------------------------------------------------- repeat purchases
BASE = {"Google Ads": .118, "Email/Organic": .128, "Meta Ads": .078, "TikTok Ads": .036}
CODE_MOD = {"WELCOME30": .60, "WELCOME15": .95, "BFCM25": .75, "FREESHIP": 1.0, "": 1.0}
orders = []  # (customer_id, date, is_first, code, acq_channel, order_channel)
end_p = MONTHS[-1]
for cid, d0, ch, code in zip(nc.customer_id, nc.first_date, nc.channel, nc.first_code):
    orders.append((cid, d0, 1, code, ch, ch))
    p0 = d0.to_period("M")
    base = BASE[ch] * CODE_MOD[code]
    for m in range(1, end_p.ordinal - p0.ordinal + 1):
        p = p0 + m
        prob = base * (0.42 + 0.58 * 0.74 ** (m - 1)) * (1.2 if p.month in (11, 12) else 1.0)
        if rng.random() < prob:
            day = pd.Timestamp(year=p.year, month=p.month, day=int(rng.integers(1, p.days_in_month + 1)))
            rc = "BFCM25" if in_bfcm(day) and rng.random() < .5 else ("RETURN10" if rng.random() < .20 else "")
            och = rng.choice(["Email/Organic", ch], p=[.85, .15]) if ch != "Email/Organic" else "Email/Organic"
            orders.append((cid, day, 0, rc, ch, och))

od = pd.DataFrame(orders, columns=["customer_id", "order_date", "is_first", "code", "acq_channel", "order_channel"])
od = od.sort_values(["order_date", "customer_id"]).reset_index(drop=True)
od["order_id"] = [f"#{1001 + i}" for i in range(len(od))]
secs = rng.integers(7 * 3600, 23 * 3600, len(od))
od["order_ts"] = od.order_date + pd.to_timedelta(secs, unit="s")

# --------------------------------------------------------------------------- order lines
PCT = {"WELCOME30": .30, "WELCOME15": .15, "RETURN10": .10, "BFCM25": .25, "FREESHIP": 0, "": 0}
line_rows = []
for oid, och, acq, first, code in zip(od.order_id, od.order_channel, od.acq_channel, od.is_first, od.code):
    n_lines = rng.choice([1, 2, 3, 4], p=[.75, .18, .06, .01] if (acq == "TikTok Ads" and first) else [.52, .31, .13, .04])
    w = SKU_W.get(acq, SKU_W_DEFAULT)
    for sku in rng.choice(SKUS, size=n_lines, replace=False, p=w):
        qty = 2 if rng.random() < .09 else 1
        gross = PRICE[sku] * qty
        line_rows.append((oid, sku, qty, PRICE[sku], round(gross * PCT[code], 2)))
lines = pd.DataFrame(line_rows, columns=["order_id", "sku", "quantity", "unit_price", "line_discount"])
lines["line_id"] = np.arange(1, len(lines) + 1)

sub = lines.assign(net=lines.unit_price * lines.quantity - lines.line_discount).groupby("order_id").agg(net=("net", "sum"), units=("quantity", "sum"))
od = od.join(sub, on="order_id")
od["shipping_charged"] = np.where((od.net >= 50) | (od.code == "FREESHIP"), 0.0, 5.95)
ctry = od.customer_id.map(nc.set_index("customer_id").country)
od["carrier_cost"] = (6.20 + 0.9 * (od.units - 1) + np.where(ctry == "CA", 3.5, 0) + rng.normal(0, .6, len(od))).round(2)

# --------------------------------------------------------------------------- returns (refund of the line, goods written off)
L = lines.merge(od[["order_id", "order_date", "is_first", "acq_channel"]], on="order_id")
L = L.merge(products[["sku", "category"]], on="sku")
pr = np.where((L.acq_channel == "TikTok Ads") & (L.is_first == 1), .09, .035) * np.where(L.category == "Bundles", 1.4, 1.0)
R = L[rng.random(len(L)) < pr].copy()
R["return_id"] = [f"RT{50000 + i}" for i in range(len(R))]
R["return_date"] = R.order_date + pd.to_timedelta(rng.integers(5, 26, len(R)), unit="D")
R["refund_amount"] = (R.unit_price * R.quantity - R.line_discount).round(2)
returns = R[["return_id", "order_id", "sku", "quantity", "refund_amount", "return_date"]].rename(columns={"quantity": "return_qty"})

# =========================================================================== write raw files WITH data-quality problems
# 1) duplicate customer records (guest checkout created a second account, email typed differently)
cust = nc.rename(columns={"first_date": "created_at"})[["customer_id", "created_at", "country"]].copy()
cust["email"] = [f"customer{i}@example.com" for i in range(len(cust))]
cust["accepts_marketing"] = rng.choice(["yes", "no"], size=len(cust), p=[.62, .38])
repeaters = od[od.is_first == 0].customer_id.unique()
dup_src = rng.choice(repeaters, size=int(len(repeaters) * .06), replace=False)
dups = cust[cust.customer_id.isin(dup_src)].copy()
dups["email"] = dups.email.map(lambda e: rng.choice([e.upper(), e.capitalize(), " " + e, e + " "]))
dups["new_id"] = [f"C{900000 + i}" for i in range(len(dups))]
dup_map = dict(zip(dups.customer_id, dups.new_id))
# that customer's repeat orders after the first repeat point to the duplicate id
od["raw_customer_id"] = od.customer_id
for cid, nid in dup_map.items():
    rep = od.index[(od.customer_id == cid) & (od.is_first == 0)]
    od.loc[rep, "raw_customer_id"] = nid
    dups.loc[dups.customer_id == cid, "created_at"] = od.loc[rep[0], "order_date"]
dups = dups.drop(columns="customer_id").rename(columns={"new_id": "customer_id"})
customers_raw = pd.concat([cust, dups[cust.columns]], ignore_index=True)

# 2) channel labels written many ways (UTM source as typed by different people/tools)
LABELS = {
    "Meta Ads": ["facebook", "Meta", "FB", "meta_ads", "instagram"],
    "Google Ads": ["google", "Google Ads", "adwords", "google_cpc"],
    "TikTok Ads": ["tiktok", "TikTok Ads", "tt_ads"],
    "Email/Organic": ["email", "klaviyo", "direct", "(none)", "organic"],
}
od["utm_source"] = [rng.choice(LABELS[c]) for c in od.order_channel]

# 3) discount codes typed with case/space variations
def messy_code(c):
    if not c:
        return ""
    return rng.choice([c, c, c.lower(), " " + c, c.capitalize() + " "])
od["discount_code"] = od.code.map(messy_code)

# 4) cancelled orders (never shipped, never paid)
od["financial_status"] = np.where(rng.random(len(od)) < .006, "voided", "paid")

# 5) test orders placed by staff
test_ids = [f"#T{900 + i}" for i in range(36)]
test_dates = rng.choice(pd.date_range(START, END), size=36)
test_orders = pd.DataFrame(dict(order_id=test_ids, raw_customer_id="C999999", order_ts=pd.to_datetime(test_dates) + pd.Timedelta(hours=10),
                                utm_source="direct", discount_code="STAFFTEST", shipping_charged=0.0, financial_status="paid"))
test_lines = pd.DataFrame(dict(order_id=test_ids, sku="TEST-SKU", quantity=1, unit_price=0.01, line_discount=0.0))
customers_raw = pd.concat([customers_raw, pd.DataFrame([dict(customer_id="C999999", created_at=START, country="US",
                                                             email="qa+test@brambleco.com", accepts_marketing="no")])], ignore_index=True)

orders_out = pd.concat([od.rename(columns={})[["order_id", "raw_customer_id", "order_ts", "utm_source", "discount_code", "shipping_charged", "financial_status"]],
                        test_orders], ignore_index=True).rename(columns={"raw_customer_id": "customer_id"})

# 6) two export formats: 2023-2024 file from the old app (ISO + timezone), 2025 file from the new app (US MM/DD/YYYY)
y = orders_out.order_ts.dt.year
o24 = orders_out[y <= 2024].copy()
o25 = orders_out[y == 2025].copy()
o24["created_at"] = o24.order_ts.dt.strftime("%Y-%m-%dT%H:%M:%S-05:00")
o25["created_at"] = o25.order_ts.dt.strftime("%m/%d/%Y %H:%M")
cols = ["order_id", "customer_id", "created_at", "utm_source", "discount_code", "shipping_charged", "financial_status"]
o24[cols].to_csv(RAW / "shopify_orders_2023_2024.csv", index=False)
o25[cols].rename(columns={"created_at": "Created at", "order_id": "Name", "customer_id": "Customer ID", "utm_source": "UTM Source",
                          "discount_code": "Discount Code", "shipping_charged": "Shipping", "financial_status": "Financial Status"}).to_csv(RAW / "shopify_orders_2025.csv", index=False)

# 7) order lines exported twice for part of a week
lines_out = pd.concat([lines.drop(columns="line_id"), test_lines], ignore_index=True)
dup_lines = lines_out[lines_out.order_id.isin(od[(od.order_date >= "2025-03-10") & (od.order_date <= "2025-03-12")].order_id)]
lines_out = pd.concat([lines_out, dup_lines], ignore_index=True)
lines_out.to_csv(RAW / "shopify_order_lines.csv", index=False)

# 8) products: three new SKUs had no cost entered
prod_out = products.copy()
prod_out.loc[prod_out.sample(3, random_state=SEED).index, "unit_cost"] = np.nan
prod_out.to_csv(RAW / "products.csv", index=False)

# 9) returns: part of the returns log was appended twice
ret_out = pd.concat([returns, returns.sample(260, random_state=SEED)], ignore_index=True)
ret_out["return_date"] = pd.to_datetime(ret_out.return_date).dt.strftime("%Y-%m-%d")
ret_out.to_csv(RAW / "returns.csv", index=False)

# 10) 3PL shipping invoice: some orders missing
ship = od[od.financial_status == "paid"][["order_id", "carrier_cost"]]
ship = ship.drop(ship.sample(180, random_state=SEED).index)
ship.to_csv(RAW / "3pl_shipping_costs.csv", index=False)

customers_raw["created_at"] = pd.to_datetime(customers_raw.created_at).dt.strftime("%Y-%m-%d")
customers_raw.to_csv(RAW / "customers.csv", index=False)

# 11) three ad platforms, three different export layouts
meta = spend[spend.channel == "Meta Ads"].copy()
gap = (meta.date >= "2025-08-11") & (meta.date <= "2025-08-18")          # export gap
inv = meta.assign(month=meta.date.dt.to_period("M").astype(str)).groupby("month").spend.sum().round(2).reset_index()
inv.columns = ["invoice_month", "amount_billed_usd"]
inv.to_csv(RAW / "meta_monthly_invoices.csv", index=False)
meta[~gap].rename(columns={"date": "Day", "spend": "Amount spent (USD)", "clicks": "Link clicks"})[["Day", "Amount spent (USD)", "Link clicks"]] \
    .assign(Day=lambda d: d.Day.dt.strftime("%Y-%m-%d")).to_csv(RAW / "ads_meta.csv", index=False)
g = spend[spend.channel == "Google Ads"].copy()
g["Cost"] = g.spend.map(lambda v: f"${v:,.2f}")                           # 12) money stored as text
g.assign(Day=g.date.dt.strftime("%Y-%m-%d"), Clicks=g.clicks)[["Day", "Cost", "Clicks"]].to_csv(RAW / "ads_google.csv", index=False)
t = spend[spend.channel == "TikTok Ads"].copy()
t.assign(Date=t.date.dt.strftime("%d/%m/%Y"), Cost=t.spend, Clicks=t.clicks)[["Date", "Cost", "Clicks"]].to_csv(RAW / "ads_tiktok.csv", index=False)

print(f"customers: {len(nc):,} (+{len(dups)} duplicate records)  orders: {len(od):,}  lines: {len(lines):,}  returns: {len(returns):,}")
print(f"ad spend: ${spend.spend.sum():,.0f}")
for f in sorted(RAW.glob("*.csv")):
    print(f"  {f.name:28s} {sum(1 for _ in open(f)) - 1:>8,} rows")
