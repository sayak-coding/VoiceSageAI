-- theme_monthly = KPI 5 (theme prevalence): share of the month's feedback assigned to each theme, per slice.
-- Grain: year_month x dimension x member x theme. Cells whose slice has fewer than 30 feedback rows are suppressed.
DROP TABLE IF EXISTS theme_monthly;
CREATE TABLE theme_monthly AS
WITH base AS (
    SELECT e.year_month, e.region, e.channel, e.category, n.theme
    FROM v_feedback_enriched e JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id
), u AS (
    SELECT year_month, 'overall' AS dimension, 'All' AS member, theme, COUNT(*) AS mentions FROM base GROUP BY year_month, theme
    UNION ALL SELECT year_month, 'region', region, theme, COUNT(*) FROM base GROUP BY year_month, region, theme
    UNION ALL SELECT year_month, 'channel', channel, theme, COUNT(*) FROM base GROUP BY year_month, channel, theme
    UNION ALL SELECT year_month, 'category', category, theme, COUNT(*) FROM base GROUP BY year_month, category, theme
), t AS (
    SELECT *, SUM(mentions) OVER (PARTITION BY year_month, dimension, member) AS total FROM u
)
SELECT year_month, dimension, member, theme, mentions, total,
       CASE WHEN total < 30 THEN 1 ELSE 0 END AS suppressed,
       CASE WHEN total < 30 THEN NULL ELSE 1.0 * mentions / total END AS share
FROM t;
