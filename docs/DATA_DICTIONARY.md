# Data dictionary (data/clean)

Simulated data. One row per grain listed below. Money in USD.

## fact_orders (one row per order, 88,489 rows)
| Column | Meaning |
|---|---|
| order_id | Shopify order number |
| order_date | Date of the order (store-local) |
| customer_id | Customer, after merging duplicate records |
| order_channel | Channel of this order (repeat orders mostly come from email) |
| acquisition_channel | Channel that won the customer (their first order's channel). All channel analysis uses this |
| discount_code | Code used on this order, `(none)` if none |
| order_seq | 1 = the customer's first order, 2 = second, ... |
| is_first_order | 1 for the first order |
| months_since_first | Calendar months between the customer's first order and this order (first month = 0) |
| units | Items in the order |
| gross_sales | List price x quantity |
| discount | Discount given |
| net_sales | gross_sales - discount |
| refunds | Refunds on this order's returned lines |
| net_revenue | net_sales - refunds |
| shipping_charged | Shipping paid by the customer ($5.95 under $50, free above or with FREESHIP) |
| cogs | Cost of goods (returned goods are written off, so cost is not recovered) |
| shipping_cost | 3PL cost to ship the order |
| payment_fees | 2.9% x (net_sales + shipping_charged) + $0.30 (assumption: Shopify Payments standard rate) |
| contribution_margin | net_revenue + shipping_charged - cogs - shipping_cost - payment_fees |
| shipping_cost_imputed | 1 = order missing from the 3PL invoice, cost imputed |

## dim_customers (one row per customer, 52,232 rows)
| Column | Meaning |
|---|---|
| customer_id | Customer key |
| first_order_date | Date of first order |
| acquisition_channel | Channel of the first order |
| first_discount_code | Code used on the first order |
| country | US or CA |
| cohort_month / cohort_label / cohort_year | Month (date / `2024-01` text) and year of the first order |
| months_observed | Months from the cohort month to Dec 2025, inclusive (how long the customer can be followed) |
| total_orders, lifetime_cm, is_repeat_customer | Orders, total contribution margin, 1 if 2+ orders |
| accepts_marketing | Email opt-in |

## fact_ad_spend (one row per day per paid channel, 2,923 rows)
| Column | Meaning |
|---|---|
| date, channel | Day and channel (Meta Ads, Google Ads, TikTok Ads) |
| spend, clicks | Spend in USD and clicks |
| imputed | 1 = filled from the Meta monthly invoice (8 days in Aug 2025) |

## dim_channel (4 rows)
channel, channel_order (sort), is_paid (1 = paid ads), channel_color (hex used in charts).

## dim_date (one row per day, 2023-01-01 to 2025-12-31)
date, year, quarter, month_no, month_name, month_start, year_month, month_label, day_of_week.

## dim_products, fact_order_lines, fact_returns
Product master (36 SKUs, `cost_imputed` = 1 for 3 SKUs with no cost entered), one row per order line, one row per returned line. Used by Python and SQL; not needed in the Power BI report.
