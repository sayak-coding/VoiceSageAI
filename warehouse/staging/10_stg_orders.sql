-- Staging: clean_* tables (loaded from the quality layer) -> stg_* with surrogate-free, join-ready keys.
-- Portable SQL: runs unchanged on DuckDB and SQLite.
DROP TABLE IF EXISTS stg_orders;
CREATE TABLE stg_orders AS
SELECT
    o.order_id,
    o.customer_id,
    SUBSTR(o.order_ts, 1, 10)                                        AS order_date,
    CAST(REPLACE(SUBSTR(o.order_ts, 1, 10), '-', '') AS INTEGER)     AS order_date_key,
    o.order_ts,
    o.channel,
    o.status,
    o.payment_method,
    o.order_value,
    o.discount,
    o.shipping_fee,
    o.repeat_90d,
    o.repeat_90d_eligible,
    CASE WHEN o.status IN ('Cancelled', 'Returned') OR o.status IS NULL THEN 0.0
         ELSE o.order_value - o.discount END                          AS net_revenue
FROM clean_orders o;
