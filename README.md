# Store Profit & Retention: Which Ad Channels Bring Customers Who Actually Make Money

**Revenue grew 49% in 2025. Profit after marketing grew 2%. This project finds which channels and offers are buying growth at a loss, and what to change.**

`Python` · `SQL (PostgreSQL)` · `Excel` · `Power BI` · `DAX` · **Simulated data**
 
> **About the data:** Bramble & Co. is a fictional direct-to-consumer skincare store selling online in the US and Canada (launched January 2023). The dataset is simulated (`python/01_generate_raw_data.py`): 52,232 customers, 88,489 orders and $1.47M of ad spend across Meta, Google and TikTok, from January 2023 to December 2025. It was built to behave like real Shopify and ad-platform exports, including channel CAC that rises with spend, discount codes that change repeat behaviour, returns, shipping costs and 12 kinds of data-quality problems. Every number below is produced by the code in this repository.

---

## The business problem

The founder sees revenue up 49% and wants to keep scaling paid ads. Finance sees profit flat and can't say why. The analysis answers five questions:

1. Is the store more profitable, or just selling more?
2. What does a new customer cost in each channel (CAC), and how is that changing?
3. How many customers come back, and when?
4. Does a customer earn back what it cost to win them, and how fast (LTV and payback)?
5. Do first-order discount codes bring customers who never come back?

The key measures are **contribution margin** (revenue after refunds, plus shipping charged, minus cost of goods, shipping cost and payment fees) and **profit after marketing** (contribution margin minus ad spend). LTV is measured in **margin**, not revenue: a customer who only buys at 30% off is worth less than their revenue suggests.

![Revenue vs profit](outputs/charts/01_revenue_vs_profit.png)

## What I found

| | |
|---|---|
| **Selling more, earning less per dollar** | Net revenue $1.64M → $2.44M (+49%) in 2025, but profit after marketing only $403K → $411K (+2%). It fell from 24.6% to 16.8% of revenue because ad spend grew 90%. Contribution margin stayed at about 48-49% of revenue, so the problem is marketing efficiency, not product margins. |
| **TikTok scaled into a loss** | TikTok spend went from $49K (2024 test) to $341K. Its CAC rose 62% ($22.14 → $35.82), and its customers earn only $16 of margin in their first 12 months. It lost **$207K** after ad spend in 2025. |
| **Meta is getting expensive** | Meta CAC rose 22% ($32.67 → $39.72). 2024 customers paid back their CAC in 5 months; 2025 customers take about 11 (early read). |
| **Google pays back fastest** | A Google customer costs $40.64 but earns $65 of margin in a year (1.71x CAC for 2024 customers) and pays back in 2-3 months. |
| **Who comes back** | 12-month repeat rate (2024 customers): Email/Organic 58.2%, Google 57.3%, Meta 39.7%, TikTok 17.7%. Month-1 retention fell from 8.7% (2024 cohorts) to 7.0% (2025), because 40% of 2025's new customers came from TikTok (14% in 2024). |
| **30% off brings one-time buyers** | Within Meta, customers who joined with WELCOME30 reordered 28.5% of the time vs 40.4% with WELCOME15, and earned $26.58 vs $40.50 of margin in their first year. Compared within one channel, so channel mix doesn't distort it. |

![LTV vs CAC](outputs/charts/04_ltv_vs_cac.png)

![Profit by channel](outputs/charts/06_profit_by_channel_2025.png)

![Cohort retention](outputs/charts/03_cohort_retention.png)

![Discount codes](outputs/charts/05_repeat_by_discount_code.png)

## What to do

| Action | Why | Estimated impact |
|---|---|---|
| **Cut TikTok back to a test budget**; scale again only when a cohort's LTV beats its CAC | It doesn't pay back within 12 months, even at test scale | About **+$196K** in 2025 (profit from new TikTok customers: -$216K → -$20K at the 2024 budget and CAC) |
| **Set a CAC ceiling per channel from LTV**, e.g. no more than 6-month LTV | Meta's 2025 CAC ($39.72) is above what a Meta customer earns in 6 months ($34.44) | Stops adding budget where it no longer pays back |
| **Shift budget toward Google Ads** and test whether CAC holds near $41 at higher spend | Fastest payback, highest LTV | Test before scaling |
| **Replace WELCOME30 with WELCOME15 or free shipping** in paid campaigns; A/B test conversion first | 30% off customers come back far less in every channel | About +$16K a year from Meta alone if they behaved like WELCOME15 customers |
| **Report profit after marketing monthly, and cohort LTV vs CAC every quarter** | Revenue hid the problem for a year | Earlier warning next time |

Estimates are on the 2025 data and assume the same customers would still convert; they should be tested, not taken as forecasts.

## The dashboard

Three Power BI pages (star schema, DAX measures, cohort matrix, LTV curves, SVG status pills). The full build guide, with every measure, visual position and the values each measure must show, is in [`docs/POWER_BI_BUILD_GUIDE.md`](docs/POWER_BI_BUILD_GUIDE.md). The design mockups the build started from are in [`docs/mockups/`](docs/mockups/).

**1. Overview**: revenue vs profit after marketing, profit by channel, new vs returning customers, management attention list.
![Overview](docs/mockups/page1_overview.png)

**2. Channels**: CAC, LTV 3/6/12 months, LTV:CAC and payback per channel; CAC trend; LTV curves against CAC.
![Channels](docs/mockups/page2_channels.png)

**3. Retention**: cohort matrix, retention curve by channel, repeat rate by first-order discount code.
![Retention](docs/mockups/page3_retention.png)

## Excel workbook

[`excel/Store_Profit_Retention_Analysis.xlsx`](excel/Store_Profit_Retention_Analysis.xlsx): P&L by year, monthly KPIs, channel scorecard, LTV curves, cohort retention heatmap, discount codes, a TikTok budget scenario with editable inputs, and the data-quality log. Inputs are blue, formulas are black (227 formulas, no hard-coded results). `Monthly_KPIs` and `Channel_Summary` are flat tables ready to upload to Google Sheets for a Looker Studio version.

## Data cleaning

Each fix is logged with its row count in [`data/clean/data_quality_log.csv`](data/clean/data_quality_log.csv). The most important ones:

- **1,383 duplicate customer records** (same email typed with different case or spaces at guest checkout), merged on the cleaned email. Left in, they would count returning customers as new ones and understate retention.
- **Channel written 17 ways** in the UTM source (facebook, FB, Meta, adwords, tt_ads…), mapped to 4 channels so spend and customers can be matched.
- **Two date formats**: the 2025 export uses US MM/DD/YYYY and TikTok uses DD/MM/YYYY. Each file is parsed with its own explicit format instead of letting the tool guess.
- **8 missing days of Meta spend**, recovered from the monthly invoices ($6,084): monthly spend now matches the invoices to the cent.
- **559 order lines exported twice** ($20,053) and **260 returns logged twice** ($9,432) removed; **36 staff test orders** and **537 voided orders** excluded.
- Every clean line reconciles to the raw file: 146,723 raw lines − 36 test − 872 voided − 559 duplicates = 145,256 clean lines. Python, SQL and Excel produce the same totals.

## Definitions

| Measure | Definition |
|---|---|
| Contribution margin | Net revenue (sales after discounts and refunds) + shipping charged − cost of goods − shipping cost − payment fees (2.9% + $0.30 per order, Shopify Payments standard rate; an assumption) |
| Profit after marketing | Contribution margin − ad spend |
| CAC | Channel ad spend in the period ÷ new customers that channel won in the period |
| Cohort | Customers grouped by the month of their first order |
| LTV 3m / 6m / 12m | Contribution margin per customer in their first 3 / 6 / 12 months, counting only customers observed that long |
| Payback | Months until cumulative LTV covers CAC (the first-order month counts as month 1) |
| 12-month repeat rate | Share of customers who placed a second order within their first 12 months |
| Channel attribution | Every order is credited to the channel that won the customer (first order) |

## Repository

```
data/raw/          11 messy exports: Shopify orders (2 formats), lines, customers, products, returns, 3PL, Meta/Google/TikTok ads
data/clean/        star schema: dim_date, dim_channel, dim_customers, dim_products, fact_orders, fact_order_lines,
                   fact_returns, fact_ad_spend + data_quality_log.csv
python/            01 generate · 02 clean · 03 analyse · 04 Excel workbook · 05 dashboard mockups
sql/               01 schema · 02 load · 03 views · 04 cohorts · 05 channels, LTV and payback
excel/             analysis workbook (formulas, scenario, Looker Studio source)
outputs/           findings.md, result tables, charts
powerbi/           Store_Profit_Retention.pbix + black theme JSON
docs/              dashboard screenshots, Power BI build guide, mockups, data dictionary
```

## How to run

```bash
pip install -r requirements.txt
cd python
python 01_generate_raw_data.py   # optional: the raw data is already included
python 02_clean_data.py
python 03_analysis.py
python 04_build_excel.py
python 05_render_mockups.py      # optional: needs playwright + chromium
```

SQL (PostgreSQL 14+), from the project folder:

```bash
createdb store
psql -d store -f sql/01_create_schema.sql -f sql/02_load_data.sql -f sql/03_views.sql
psql -d store -f sql/04_cohorts.sql -f sql/05_channels.sql
```

`03_views.sql` rebuilds the cohort fields from the order dates with window functions and checks that they match the columns used by Power BI (0 mismatches).
