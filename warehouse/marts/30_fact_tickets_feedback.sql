DROP TABLE IF EXISTS fact_tickets;
CREATE TABLE fact_tickets AS
SELECT
    t.ticket_id,
    t.created_date_key                                 AS date_key,
    t.resolved_date_key,
    dc.customer_key,
    COALESCE(rg.region_key, -1)                        AS region_key,
    t.order_id,
    t.contact_channel,
    t.issue_category,
    t.priority,
    t.status,
    t.csat_score,
    t.reopened_flag,
    t.resolution_hours,
    CASE WHEN t.ticket_text IS NULL THEN 0 ELSE 1 END  AS has_text,
    t.ticket_text
FROM stg_tickets t
JOIN dim_customer dc    ON dc.customer_id = t.customer_id
LEFT JOIN dim_region rg ON rg.region = dc.region;

-- fact_feedback: one row per genuine (clean, de-duplicated, PII-masked) piece of customer voice.
-- Theme / sentiment columns are added by the NLP phase through a separate fact_feedback_theme bridge.
DROP TABLE IF EXISTS fact_feedback;
CREATE TABLE fact_feedback AS
SELECT
    f.feedback_id,
    f.created_date_key                                 AS date_key,
    f.created_hour,
    s.source_key,
    l.language_key,
    COALESCE(dc.customer_key, -1)                      AS customer_key,
    COALESCE(dp.product_key, -1)                       AS product_key,
    f.order_id,
    COALESCE(o.channel_key, -1)                        AS channel_key,
    COALESCE(o.region_key, COALESCE(rg.region_key, -1)) AS region_key,
    f.rating,
    f.nps_score,
    f.text_length,
    f.feedback_text
FROM stg_feedback f
JOIN dim_source s            ON s.source = f.source
JOIN dim_language l          ON l.language = f.language
LEFT JOIN dim_customer dc    ON dc.customer_id = f.customer_id
LEFT JOIN dim_product dp     ON dp.product_id = f.product_id
LEFT JOIN fact_orders o      ON o.order_id = f.order_id
LEFT JOIN dim_region rg      ON rg.region = dc.region;
