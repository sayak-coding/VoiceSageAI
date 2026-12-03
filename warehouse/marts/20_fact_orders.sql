-- fact_orders: one row per order (delivery attributes folded in: 0..1 delivery per order).
DROP TABLE IF EXISTS fact_orders;
CREATE TABLE fact_orders AS
WITH lines AS (
    SELECT order_id, COUNT(*) AS line_count, SUM(quantity) AS units
    FROM clean_order_items GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_date_key                                  AS date_key,
    dc.customer_key,
    COALESCE(ch.channel_key, -1)                      AS channel_key,
    COALESCE(rg.region_key, -1)                       AS region_key,
    COALESCE(cr.courier_key, -1)                      AS courier_key,
    o.status,
    o.payment_method,
    o.order_value,
    o.discount,
    o.shipping_fee,
    o.net_revenue,
    o.repeat_90d,
    o.repeat_90d_eligible,
    COALESCE(l.line_count, 0)                         AS line_count,
    COALESCE(l.units, 0)                              AS units,
    d.promised_date_key,
    d.delivered_date_key,
    d.delivery_status,
    d.days_late,
    d.is_on_time,
    COALESCE(d.return_flag, 0)                        AS return_flag,
    COALESCE(d.refund_amount, 0.0)                    AS refund_amount,
    CASE WHEN d.order_id IS NULL THEN 0 ELSE 1 END    AS has_delivery
FROM stg_orders o
JOIN dim_customer dc      ON dc.customer_id = o.customer_id
LEFT JOIN dim_channel ch  ON ch.channel = o.channel
LEFT JOIN dim_region rg   ON rg.region = dc.region
LEFT JOIN lines l         ON l.order_id = o.order_id
LEFT JOIN stg_deliveries d ON d.order_id = o.order_id
LEFT JOIN dim_courier cr  ON cr.courier = d.courier;

DROP TABLE IF EXISTS fact_order_items;
CREATE TABLE fact_order_items AS
SELECT
    i.order_id,
    p.product_key,
    o.date_key,
    o.customer_key,
    o.channel_key,
    o.region_key,
    i.quantity,
    i.unit_price,
    i.quantity * i.unit_price AS line_amount
FROM clean_order_items i
JOIN fact_orders o ON o.order_id = i.order_id
JOIN dim_product p ON p.product_id = i.product_id;
