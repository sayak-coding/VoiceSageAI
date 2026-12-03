DROP TABLE IF EXISTS stg_tickets;
CREATE TABLE stg_tickets AS
SELECT
    t.*,
    CAST(REPLACE(SUBSTR(t.created_ts, 1, 10), '-', '') AS INTEGER)                      AS created_date_key,
    CASE WHEN t.resolved_ts IS NULL THEN NULL
         ELSE CAST(REPLACE(SUBSTR(t.resolved_ts, 1, 10), '-', '') AS INTEGER) END       AS resolved_date_key
FROM clean_support_tickets t;

DROP TABLE IF EXISTS stg_feedback;
CREATE TABLE stg_feedback AS
SELECT
    f.*,
    CAST(REPLACE(SUBSTR(f.created_ts, 1, 10), '-', '') AS INTEGER)                      AS created_date_key,
    CAST(SUBSTR(f.created_ts, 12, 2) AS INTEGER)                                        AS created_hour,
    LENGTH(f.feedback_text)                                                              AS text_length
FROM clean_feedback f;
