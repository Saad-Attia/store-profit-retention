-- =====================================================================
-- 02_load_data.sql
-- Run with psql from the project root folder:
--   psql -d yourdb -f sql/02_load_data.sql
-- \copy reads the files from your computer, so no server permissions are needed.
-- =====================================================================
SET search_path TO store;

\copy dim_date         FROM 'data/clean/dim_date.csv'         WITH (FORMAT csv, HEADER true)
\copy dim_channel      FROM 'data/clean/dim_channel.csv'      WITH (FORMAT csv, HEADER true)
\copy dim_customers    FROM 'data/clean/dim_customers.csv'    WITH (FORMAT csv, HEADER true)
\copy dim_products     FROM 'data/clean/dim_products.csv'     WITH (FORMAT csv, HEADER true)
\copy fact_orders      FROM 'data/clean/fact_orders.csv'      WITH (FORMAT csv, HEADER true)
\copy fact_order_lines FROM 'data/clean/fact_order_lines.csv' WITH (FORMAT csv, HEADER true)
\copy fact_returns     FROM 'data/clean/fact_returns.csv'     WITH (FORMAT csv, HEADER true)
\copy fact_ad_spend    FROM 'data/clean/fact_ad_spend.csv'    WITH (FORMAT csv, HEADER true)

-- quick checks: row counts and the two totals every other tool must match
SELECT 'fact_orders' AS tbl, COUNT(*) AS n FROM fact_orders
UNION ALL SELECT 'dim_customers', COUNT(*) FROM dim_customers
UNION ALL SELECT 'fact_ad_spend', COUNT(*) FROM fact_ad_spend;

SELECT SUM(net_revenue) AS net_revenue_all_years, SUM(contribution_margin) AS cm_all_years FROM fact_orders;
