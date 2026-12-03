-- Analyst-facing denormalised view: everything needed to slice customer voice without writing joins.
DROP VIEW IF EXISTS v_feedback_enriched;
CREATE VIEW v_feedback_enriched AS
SELECT
    f.feedback_id, d.date, d.year_month, d.week_start,
    s.source, l.language,
    c.customer_id, c.loyalty_tier, c.city_tier,
    r.region, ch.channel,
    p.category, p.sub_category, p.brand,
    f.order_id, f.rating, f.nps_score, f.feedback_text, f.text_length
FROM fact_feedback f
JOIN dim_date d       ON d.date_key = f.date_key
JOIN dim_source s     ON s.source_key = f.source_key
JOIN dim_language l   ON l.language_key = f.language_key
JOIN dim_customer c   ON c.customer_key = f.customer_key
JOIN dim_region r     ON r.region_key = f.region_key
JOIN dim_channel ch   ON ch.channel_key = f.channel_key
JOIN dim_product p    ON p.product_key = f.product_key;
