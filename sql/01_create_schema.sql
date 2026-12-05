-- =====================================================================
-- 01_create_schema.sql
-- Star schema for the Bramble & Co. store profit & retention project
-- (PostgreSQL 14+). Simulated data.
--
--   dim_date ─┬─< fact_orders >── dim_customers >── dim_channel
--             └─< fact_ad_spend >──────────────────── dim_channel
--   dim_products ─< fact_order_lines , fact_returns
-- =====================================================================
DROP SCHEMA IF EXISTS store CASCADE;
CREATE SCHEMA store;
SET search_path TO store;

CREATE TABLE dim_date (
    date         DATE PRIMARY KEY,
    year         SMALLINT NOT NULL,
    quarter      CHAR(2)  NOT NULL,
    month_no     SMALLINT NOT NULL,
    month_name   CHAR(3)  NOT NULL,
    month_start  DATE     NOT NULL,
    year_month   CHAR(7)  NOT NULL,
    month_label  VARCHAR(8) NOT NULL,
    day_of_week  CHAR(3)  NOT NULL
);

CREATE TABLE dim_channel (
    channel        VARCHAR(20) PRIMARY KEY,
    channel_order  SMALLINT NOT NULL,
    is_paid        SMALLINT NOT NULL,      -- 1 = paid ads, 0 = email/organic
    channel_color  CHAR(7)  NOT NULL
);

CREATE TABLE dim_customers (
    customer_id          VARCHAR(10) PRIMARY KEY,
    first_order_date     DATE NOT NULL,
    acquisition_channel  VARCHAR(20) NOT NULL REFERENCES dim_channel(channel),
    first_discount_code  VARCHAR(20) NOT NULL,
    country              CHAR(2) NOT NULL,
    cohort_month         DATE NOT NULL,      -- first day of the month of the first order
    cohort_year          SMALLINT NOT NULL,
    months_observed      SMALLINT NOT NULL,  -- months from cohort month to Dec 2025, inclusive
    total_orders         INT NOT NULL,
    lifetime_cm          NUMERIC(12,2) NOT NULL,
    is_repeat_customer   SMALLINT NOT NULL,
    accepts_marketing    VARCHAR(3),
    cohort_label         CHAR(7) NOT NULL    -- '2024-01', for matrix rows
);

CREATE TABLE dim_products (
    sku           VARCHAR(10) PRIMARY KEY,
    product_name  VARCHAR(60) NOT NULL,
    category      VARCHAR(20) NOT NULL,
    list_price    NUMERIC(8,2) NOT NULL,
    unit_cost     NUMERIC(8,2) NOT NULL,
    cost_imputed  SMALLINT NOT NULL
);

CREATE TABLE fact_orders (
    order_id              VARCHAR(10) PRIMARY KEY,
    order_date            DATE NOT NULL REFERENCES dim_date(date),
    customer_id           VARCHAR(10) NOT NULL REFERENCES dim_customers(customer_id),
    order_channel         VARCHAR(20) NOT NULL,   -- channel of this order (repeat orders mostly email)
    acquisition_channel   VARCHAR(20) NOT NULL,   -- channel that won the customer (used for all channel analysis)
    discount_code         VARCHAR(20) NOT NULL,
    order_seq             INT NOT NULL,           -- 1 = first order of the customer
    is_first_order        SMALLINT NOT NULL,
    months_since_first    SMALLINT NOT NULL,      -- calendar months since the first order (first month = 0)
    units                 INT NOT NULL,
    gross_sales           NUMERIC(12,2) NOT NULL,
    discount              NUMERIC(12,2) NOT NULL,
    net_sales             NUMERIC(12,2) NOT NULL,
    refunds               NUMERIC(12,2) NOT NULL,
    net_revenue           NUMERIC(12,2) NOT NULL, -- net_sales - refunds
    shipping_charged      NUMERIC(8,2) NOT NULL,
    cogs                  NUMERIC(12,2) NOT NULL,
    shipping_cost         NUMERIC(8,2) NOT NULL,
    payment_fees          NUMERIC(8,2) NOT NULL,
    contribution_margin   NUMERIC(12,2) NOT NULL, -- net_revenue + shipping_charged - cogs - shipping_cost - payment_fees
    shipping_cost_imputed SMALLINT NOT NULL
);

CREATE TABLE fact_order_lines (
    line_id              INT PRIMARY KEY,
    order_id             VARCHAR(10) NOT NULL REFERENCES fact_orders(order_id),
    order_date           DATE NOT NULL,
    customer_id          VARCHAR(10) NOT NULL,
    acquisition_channel  VARCHAR(20) NOT NULL,
    sku                  VARCHAR(10) NOT NULL REFERENCES dim_products(sku),
    quantity             INT NOT NULL,
    unit_price           NUMERIC(8,2) NOT NULL,
    gross_sales          NUMERIC(12,2) NOT NULL,
    discount             NUMERIC(12,2) NOT NULL,
    net_sales            NUMERIC(12,2) NOT NULL,
    cogs                 NUMERIC(12,2) NOT NULL
);

CREATE TABLE fact_returns (
    return_id            VARCHAR(10) PRIMARY KEY,
    order_id             VARCHAR(10) NOT NULL REFERENCES fact_orders(order_id),
    order_date           DATE NOT NULL,
    return_date          DATE NOT NULL,
    customer_id          VARCHAR(10) NOT NULL,
    acquisition_channel  VARCHAR(20) NOT NULL,
    sku                  VARCHAR(10) NOT NULL REFERENCES dim_products(sku),
    return_qty           INT NOT NULL,
    refund_amount        NUMERIC(10,2) NOT NULL
);

CREATE TABLE fact_ad_spend (
    date      DATE NOT NULL REFERENCES dim_date(date),
    channel   VARCHAR(20) NOT NULL REFERENCES dim_channel(channel),
    spend     NUMERIC(10,2) NOT NULL,
    clicks    INT NOT NULL,
    imputed   SMALLINT NOT NULL,       -- 1 = filled from the Meta monthly invoice
    PRIMARY KEY (date, channel)
);

CREATE INDEX ix_orders_customer ON fact_orders (customer_id);
CREATE INDEX ix_orders_date     ON fact_orders (order_date);
CREATE INDEX ix_cust_cohort     ON dim_customers (acquisition_channel, cohort_year);
