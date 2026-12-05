-- =====================================================================
-- 05_channels.sql
-- Q1, Q2, Q4, Q5: profit after marketing, CAC, LTV, payback, discount codes.
-- Results match outputs/tables/t01, t04, t05, t08 and t10.
-- =====================================================================
SET search_path TO store;

-- Q1. Are we more profitable, or just selling more?
WITH y AS (
    SELECT EXTRACT(YEAR FROM order_date)::int AS year,
           SUM(net_revenue)         AS net_revenue,
           SUM(contribution_margin) AS contribution_margin
    FROM fact_orders GROUP BY 1
),
a AS (SELECT EXTRACT(YEAR FROM date)::int AS year, SUM(spend) AS ad_spend FROM fact_ad_spend GROUP BY 1)
SELECT y.year,
       y.net_revenue,
       y.contribution_margin,
       a.ad_spend,
       y.contribution_margin - a.ad_spend                                        AS profit_after_marketing,
       ROUND((y.contribution_margin - a.ad_spend) / y.net_revenue, 4)            AS pam_pct_of_revenue,
       ROUND(y.net_revenue / LAG(y.net_revenue) OVER (ORDER BY y.year) - 1, 4)   AS revenue_growth,
       ROUND((y.contribution_margin - a.ad_spend)
           / LAG(y.contribution_margin - a.ad_spend) OVER (ORDER BY y.year) - 1, 4) AS pam_growth
FROM y JOIN a USING (year)
ORDER BY y.year;

-- Q2. CAC by channel and year (see view v_cac_channel_year), with change vs prior year
SELECT channel, year, ad_spend, new_customers, ROUND(cac, 2) AS cac,
       ROUND(cac / LAG(cac) OVER (PARTITION BY channel ORDER BY year) - 1, 4) AS cac_change
FROM v_cac_channel_year
WHERE cac IS NOT NULL
ORDER BY channel, year;

-- Q4a. LTV curve: cumulative contribution margin per customer for months 0-12,
--      by channel and cohort year. Only customers observed for n+1 months count for month n,
--      so young cohorts do not pull the curve down.
CREATE OR REPLACE VIEW v_ltv_curve AS
WITH n AS (SELECT generate_series(0, 12) AS month_offset),
elig AS (   -- customers that can be measured at month n
    SELECT n.month_offset, d.customer_id, d.acquisition_channel, d.cohort_year
    FROM n
    JOIN dim_customers d ON d.months_observed >= n.month_offset + 1
),
cm AS (     -- their contribution margin from months 0..n
    SELECT e.month_offset, e.acquisition_channel, e.cohort_year, e.customer_id,
           COALESCE(SUM(o.contribution_margin), 0) AS cm
    FROM elig e
    LEFT JOIN fact_orders o
           ON o.customer_id = e.customer_id
          AND o.months_since_first <= e.month_offset
    GROUP BY 1, 2, 3, 4
)
SELECT acquisition_channel AS channel,
       cohort_year,
       month_offset,
       COUNT(*)                     AS eligible_customers,
       AVG(cm)                      AS ltv      -- unrounded; round only for display
FROM cm
GROUP BY 1, 2, 3;

SELECT channel, cohort_year, month_offset, eligible_customers, ROUND(ltv, 2) AS ltv
FROM v_ltv_curve
WHERE cohort_year = 2024
ORDER BY channel, month_offset;

-- Q4b. Channel scorecard: CAC, LTV 3/6/12, LTV:CAC and payback month
SELECT c.year                                                             AS cohort_year,
       c.channel,
       c.ad_spend,
       c.new_customers,
       ROUND(c.cac, 2)                                                    AS cac,
       -- LTV 3m / 6m / 12m = the customer's first 3 / 6 / 12 months = month offsets 0-2 / 0-5 / 0-11
       ROUND(MAX(l.ltv) FILTER (WHERE l.month_offset = 2), 2)             AS ltv_3,
       ROUND(MAX(l.ltv) FILTER (WHERE l.month_offset = 5), 2)             AS ltv_6,
       ROUND(MAX(l.ltv) FILTER (WHERE l.month_offset = 11), 2)            AS ltv_12,
       ROUND(MAX(l.ltv) FILTER (WHERE l.month_offset = 11) / c.cac, 2)    AS ltv12_to_cac,
       -- payback = months until cumulative LTV covers CAC, first-order month = month 1 (NULL = not within 12 months)
       MIN(l.month_offset) FILTER (WHERE l.ltv >= c.cac AND l.month_offset <= 11) + 1 AS payback_months
FROM v_cac_channel_year c
JOIN v_ltv_curve l ON l.channel = c.channel AND l.cohort_year = c.year
WHERE c.cac IS NOT NULL
GROUP BY c.year, c.channel, c.ad_spend, c.new_customers, c.cac
ORDER BY c.year, c.channel;

-- Q4c. Profit after marketing by acquisition channel in 2025
--      = contribution margin from the channel's customers (any cohort) in 2025 - 2025 spend
WITH cm AS (
    SELECT acquisition_channel AS channel, SUM(contribution_margin) AS cm_2025
    FROM fact_orders WHERE order_date BETWEEN '2025-01-01' AND '2025-12-31'
    GROUP BY 1
),
sp AS (
    SELECT channel, SUM(spend) AS spend_2025
    FROM fact_ad_spend WHERE date BETWEEN '2025-01-01' AND '2025-12-31'
    GROUP BY 1
)
SELECT cm.channel, cm.cm_2025, COALESCE(sp.spend_2025, 0) AS spend_2025,
       cm.cm_2025 - COALESCE(sp.spend_2025, 0)            AS profit_after_marketing_2025
FROM cm LEFT JOIN sp USING (channel)
ORDER BY profit_after_marketing_2025 DESC;

-- Q5. First-order discount codes, compared WITHIN each channel
--     (channel mix would otherwise exaggerate the gap: most WELCOME30 customers come from TikTok)
WITH elig AS (
    SELECT d.customer_id, d.acquisition_channel, d.first_discount_code,
           SUM(o.contribution_margin) FILTER (WHERE o.months_since_first <= 11)                       AS ltv_12,
           MAX(CASE WHEN o.order_seq >= 2 AND o.months_since_first <= 11 THEN 1 ELSE 0 END)           AS repeated
    FROM dim_customers d
    JOIN fact_orders o USING (customer_id)
    WHERE d.months_observed >= 12
    GROUP BY 1, 2, 3
)
SELECT acquisition_channel AS channel,
       first_discount_code,
       COUNT(*)                    AS customers,
       ROUND(AVG(repeated), 4)     AS repeat_rate_12m,
       ROUND(AVG(ltv_12), 2)       AS ltv_12
FROM elig
GROUP BY 1, 2
HAVING COUNT(*) >= 100
ORDER BY 1, repeat_rate_12m DESC;

-- Scenario: TikTok kept at its 2024 test budget in 2025 (estimate)
--   budget = 2024 spend, CAC = 2024 CAC  -> the same number of new customers as in 2024,
--   each earning the 2025 in-year contribution margin of an actual 2025 TikTok customer
WITH t AS (
    SELECT MAX(ad_spend)      FILTER (WHERE year = 2024) AS spend_24,
           MAX(new_customers) FILTER (WHERE year = 2024) AS new_24,
           MAX(ad_spend)      FILTER (WHERE year = 2025) AS spend_25,
           MAX(new_customers) FILTER (WHERE year = 2025) AS new_25
    FROM v_cac_channel_year WHERE channel = 'TikTok Ads'
),
cm AS (
    SELECT SUM(o.contribution_margin) AS cm_new_25
    FROM fact_orders o JOIN dim_customers d USING (customer_id)
    WHERE d.acquisition_channel = 'TikTok Ads' AND d.cohort_year = 2025
      AND o.order_date BETWEEN '2025-01-01' AND '2025-12-31'
),
s AS (
    SELECT cm.cm_new_25 - t.spend_25                              AS actual_profit,
           t.new_24 * (cm.cm_new_25 / t.new_25) - t.spend_24      AS scenario_profit
    FROM t, cm
)
SELECT ROUND(actual_profit)                     AS actual_profit_new_tiktok_2025,
       ROUND(scenario_profit)                   AS scenario_profit_at_2024_budget,
       ROUND(scenario_profit - actual_profit)   AS difference
FROM s;
