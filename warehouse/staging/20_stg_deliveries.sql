DROP TABLE IF EXISTS stg_deliveries;
CREATE TABLE stg_deliveries AS
SELECT
    d.order_id,
    d.promised_date,
    CAST(REPLACE(d.promised_date, '-', '') AS INTEGER)                                  AS promised_date_key,
    d.delivered_date,
    CASE WHEN d.delivered_date IS NULL THEN NULL
         ELSE CAST(REPLACE(d.delivered_date, '-', '') AS INTEGER) END                   AS delivered_date_key,
    d.courier,
    d.delivery_status,
    d.return_flag,
    d.refund_amount,
    d.days_late,
    CASE WHEN d.delivered_date IS NULL THEN NULL
         WHEN d.days_late <= 0 THEN 1 ELSE 0 END                                         AS is_on_time
FROM clean_deliveries d;
