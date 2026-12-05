-- =====================================================================
-- 03_views.sql
-- Reusable views. The cohort fields are rebuilt here from the raw order
-- dates (not read from the precomputed columns), and a check at the end
-- proves they match the columns that Power BI uses.
-- =====================================================================
SET search_path TO store;

-- 1. Orders with the customer's first order and cohort, built with window functions
CREATE OR REPLACE VIEW v_orders_cohort AS
WITH first_order AS (
    SELECT
        o.*,
        MIN(o.order_date) OVER (PARTITION BY o.customer_id)                        AS first_order_date,
        ROW_NUMBER()      OVER (PARTITION BY o.customer_id ORDER BY o.order_date, o.order_seq) AS seq_check
    FROM fact_orders o
)
SELECT
    f.*,
    DATE_TRUNC('month', f.first_order_date)::date                                AS cohort_month,
    EXTRACT(YEAR FROM f.first_order_date)::int                                   AS cohort_year,
    -- calendar months between the first order month and this order month (first month = 0)
    ( (EXTRACT(YEAR FROM f.order_date) * 12 + EXTRACT(MONTH FROM f.order_date))
    - (EXTRACT(YEAR FROM f.first_order_date) * 12 + EXTRACT(MONTH FROM f.first_order_date)) )::int AS month_offset
FROM first_order f;

-- 2. Monthly KPIs: revenue, contribution margin, ad spend, profit after marketing
CREATE OR REPLACE VIEW v_monthly_kpis AS
WITH sales AS (
    SELECT DATE_TRUNC('month', order_date)::date AS month,
           COUNT(*)                              AS orders,
           SUM(net_revenue)                      AS net_revenue,
           SUM(contribution_margin)              AS contribution_margin,
           SUM(is_first_order)                   AS new_customers,
           COUNT(DISTINCT customer_id) FILTER (WHERE is_first_order = 0) AS returning_customers
    FROM fact_orders
    GROUP BY 1
),
ads AS (
    SELECT DATE_TRUNC('month', date)::date AS month, SUM(spend) AS ad_spend
    FROM fact_ad_spend
    GROUP BY 1
)
SELECT s.*,
       COALESCE(a.ad_spend, 0)                              AS ad_spend,
       s.contribution_margin - COALESCE(a.ad_spend, 0)      AS profit_after_marketing
FROM sales s
LEFT JOIN ads a USING (month);

-- 3. CAC by channel and year (spend in the year / customers won in the year)
CREATE OR REPLACE VIEW v_cac_channel_year AS
WITH spend AS (
    SELECT channel, EXTRACT(YEAR FROM date)::int AS year, SUM(spend) AS ad_spend
    FROM fact_ad_spend GROUP BY 1, 2
),
won AS (
    SELECT acquisition_channel AS channel, cohort_year AS year, COUNT(*) AS new_customers
    FROM dim_customers GROUP BY 1, 2
)
SELECT w.channel, w.year, COALESCE(s.ad_spend, 0) AS ad_spend, w.new_customers,
       CASE WHEN s.ad_spend > 0 THEN s.ad_spend / w.new_customers END AS cac   -- unrounded: payback compares exact values
FROM won w
LEFT JOIN spend s USING (channel, year);

-- ---------------------------------------------------------------------
-- Check: the cohort fields rebuilt in SQL match the columns in the CSV.
-- Both counts must be 0.
-- ---------------------------------------------------------------------
SELECT COUNT(*) FILTER (WHERE month_offset <> months_since_first) AS offset_mismatches,
       COUNT(*) FILTER (WHERE seq_check    <> order_seq)          AS sequence_mismatches
FROM v_orders_cohort;
