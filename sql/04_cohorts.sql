-- =====================================================================
-- 04_cohorts.sql
-- Q3: how many customers come back, and when?
-- Results match outputs/tables/t06_cohort_retention.csv and t07_retention_by_channel_2024.csv
-- =====================================================================
SET search_path TO store;

-- Q3a. Cohort retention matrix in long format: cohort month x month offset (0-12)
--      retention = customers of the cohort who ordered in that month / cohort size
WITH cohort_size AS (
    SELECT cohort_month, COUNT(*) AS customers
    FROM v_orders_cohort
    WHERE month_offset = 0 AND order_seq = 1
    GROUP BY cohort_month
),
active AS (
    SELECT cohort_month, month_offset, COUNT(DISTINCT customer_id) AS active_customers
    FROM v_orders_cohort
    WHERE month_offset BETWEEN 0 AND 12
    GROUP BY cohort_month, month_offset
)
SELECT a.cohort_month,
       s.customers                                          AS cohort_size,
       a.month_offset,
       a.active_customers,
       ROUND(a.active_customers::numeric / s.customers, 4)  AS retention
FROM active a
JOIN cohort_size s USING (cohort_month)
ORDER BY a.cohort_month, a.month_offset;

-- Q3b. Same matrix pivoted (one row per cohort, months 1-12 as columns), ready for a heatmap
WITH base AS (
    SELECT cohort_month, month_offset, COUNT(DISTINCT customer_id) AS active
    FROM v_orders_cohort
    GROUP BY 1, 2
)
SELECT cohort_month,
       MAX(active) FILTER (WHERE month_offset = 0) AS cohort_size,
       ROUND(100.0 * MAX(active) FILTER (WHERE month_offset = 1)  / MAX(active) FILTER (WHERE month_offset = 0), 1) AS m1_pct,
       ROUND(100.0 * MAX(active) FILTER (WHERE month_offset = 3)  / MAX(active) FILTER (WHERE month_offset = 0), 1) AS m3_pct,
       ROUND(100.0 * MAX(active) FILTER (WHERE month_offset = 6)  / MAX(active) FILTER (WHERE month_offset = 0), 1) AS m6_pct,
       ROUND(100.0 * MAX(active) FILTER (WHERE month_offset = 12) / MAX(active) FILTER (WHERE month_offset = 0), 1) AS m12_pct
FROM base
GROUP BY cohort_month
ORDER BY cohort_month;

-- Q3c. Retention by acquisition channel for 2024 customers (all observed for 12+ months)
WITH c AS (
    SELECT customer_id, acquisition_channel FROM dim_customers WHERE cohort_year = 2024
),
sizes AS (SELECT acquisition_channel, COUNT(*) AS customers FROM c GROUP BY 1)
SELECT c.acquisition_channel AS channel,
       ROUND(COUNT(DISTINCT o.customer_id) FILTER (WHERE o.months_since_first = 1)::numeric  / MAX(s.customers), 4) AS m1,
       ROUND(COUNT(DISTINCT o.customer_id) FILTER (WHERE o.months_since_first = 3)::numeric  / MAX(s.customers), 4) AS m3,
       ROUND(COUNT(DISTINCT o.customer_id) FILTER (WHERE o.months_since_first = 6)::numeric  / MAX(s.customers), 4) AS m6,
       ROUND(COUNT(DISTINCT o.customer_id) FILTER (WHERE o.months_since_first = 12)::numeric / MAX(s.customers), 4) AS m12
FROM c
JOIN fact_orders o ON o.customer_id = c.customer_id
JOIN sizes s       ON s.acquisition_channel = c.acquisition_channel
GROUP BY c.acquisition_channel
ORDER BY m1 DESC;

-- Q3d. 12-month repeat rate by channel and cohort year
--      (customers observed 12+ months who placed a 2nd order within months 0-11)
SELECT d.cohort_year,
       d.acquisition_channel AS channel,
       COUNT(*)                                       AS eligible_customers,
       ROUND(AVG(CASE WHEN EXISTS (
                     SELECT 1 FROM fact_orders o
                     WHERE o.customer_id = d.customer_id AND o.order_seq >= 2 AND o.months_since_first <= 11)
                 THEN 1 ELSE 0 END), 4)               AS repeat_rate_12m
FROM dim_customers d
WHERE d.months_observed >= 12
GROUP BY 1, 2
ORDER BY 1, 2;
