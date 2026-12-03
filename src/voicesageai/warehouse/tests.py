"""SQL data tests for the warehouse. Each test is a query that must return a violation count of 0."""

from __future__ import annotations

import pandas as pd

from .engine import Warehouse

FACT_KEYS = {
    "fact_orders": [("customer_key", "dim_customer"), ("channel_key", "dim_channel"), ("region_key", "dim_region"),
                    ("courier_key", "dim_courier"), ("date_key", "dim_date")],
    "fact_order_items": [("product_key", "dim_product"), ("customer_key", "dim_customer"), ("date_key", "dim_date")],
    "fact_tickets": [("customer_key", "dim_customer"), ("region_key", "dim_region"), ("date_key", "dim_date")],
    "fact_feedback": [("source_key", "dim_source"), ("language_key", "dim_language"), ("customer_key", "dim_customer"),
                      ("product_key", "dim_product"), ("channel_key", "dim_channel"), ("region_key", "dim_region"),
                      ("date_key", "dim_date")],
}  # fmt: skip
GRAIN = {
    "fact_orders": "order_id", "fact_tickets": "ticket_id", "fact_feedback": "feedback_id",
    "dim_customer": "customer_key", "dim_product": "product_key", "dim_date": "date_key",
    "dim_channel": "channel_key", "dim_region": "region_key", "dim_courier": "courier_key",
    "dim_source": "source_key", "dim_language": "language_key", "dim_theme": "theme_key",
}  # fmt: skip


def _tests(clean_counts: dict) -> list[tuple[str, str]]:
    t: list[tuple[str, str]] = []
    for table, key in GRAIN.items():
        t.append((f"unique_key:{table}.{key}", f"SELECT COUNT(*) - COUNT(DISTINCT {key}) FROM {table}"))
        t.append((f"not_null:{table}.{key}", f"SELECT COUNT(*) FROM {table} WHERE {key} IS NULL"))
    t.append(("unique_key:fact_order_items(order_id,product_key)",
              "SELECT COUNT(*) - COUNT(DISTINCT order_id || '|' || product_key) FROM fact_order_items"))  # fmt: skip
    for fact, links in FACT_KEYS.items():
        for col, dim in links:
            t.append((f"fk:{fact}.{col}->{dim}",
                      f"SELECT COUNT(*) FROM {fact} f LEFT JOIN {dim} d ON d.{col} = f.{col} WHERE d.{col} IS NULL"))  # fmt: skip
    for fact, src in (("fact_orders", "orders"), ("fact_order_items", "order_items"),
                      ("fact_tickets", "support_tickets"), ("fact_feedback", "feedback")):  # fmt: skip
        t.append((f"row_count:{fact}=clean_{src}", f"SELECT ABS((SELECT COUNT(*) FROM {fact}) - {clean_counts[src]})"))
    t += [
        ("range:fact_feedback.rating 1..5", "SELECT COUNT(*) FROM fact_feedback WHERE rating < 1 OR rating > 5"),
        ("range:fact_feedback.nps 0..10", "SELECT COUNT(*) FROM fact_feedback WHERE nps_score < 0 OR nps_score > 10"),
        ("range:fact_tickets.csat 1..5", "SELECT COUNT(*) FROM fact_tickets WHERE csat_score < 1 OR csat_score > 5"),
        ("range:fact_tickets.resolution_hours >= 0", "SELECT COUNT(*) FROM fact_tickets WHERE resolution_hours < 0"),
        ("range:fact_orders.net_revenue >= 0", "SELECT COUNT(*) FROM fact_orders WHERE net_revenue < 0"),
        ("range:fact_order_items.quantity >= 1", "SELECT COUNT(*) FROM fact_order_items WHERE quantity < 1"),
        ("business:cancelled/returned orders carry no net revenue",
         "SELECT COUNT(*) FROM fact_orders WHERE status IN ('Cancelled','Returned') AND net_revenue <> 0"),
        ("business:on-time flag only when delivered",
         "SELECT COUNT(*) FROM fact_orders WHERE is_on_time IS NOT NULL AND delivered_date_key IS NULL"),
        ("privacy:no e-mail address in feedback text", "SELECT COUNT(*) FROM fact_feedback WHERE feedback_text LIKE '%@%.com%' OR feedback_text LIKE '%@%.co.in%'"),
        ("privacy:no e-mail address in ticket text", "SELECT COUNT(*) FROM fact_tickets WHERE ticket_text LIKE '%@%.com%' OR ticket_text LIKE '%@%.co.in%'"),
        ("revenue:fact_orders net revenue = staging", "SELECT ABS(CAST((SELECT SUM(net_revenue) FROM fact_orders) - (SELECT SUM(net_revenue) FROM stg_orders) AS INTEGER))"),
        ("view:v_feedback_enriched keeps every feedback row",
         "SELECT ABS((SELECT COUNT(*) FROM v_feedback_enriched) - (SELECT COUNT(*) FROM fact_feedback))"),
    ]  # fmt: skip
    return t


def _violations(wh: Warehouse, sql: str) -> int:
    """Violation count of a test query. NULL (a comparison over an empty table, e.g. Olist has no tickets) is 0."""
    v = wh.scalar(sql)
    return 0 if pd.isna(v) else int(v)


def run_tests(wh: Warehouse, clean: dict) -> pd.DataFrame:
    counts = {k: len(v) for k, v in clean.items()}
    rows = []
    for name, sql in _tests(counts):
        v = _violations(wh, sql)
        rows.append(dict(test=name, violations=v, passed=v == 0))
    return pd.DataFrame(rows)


def kpi_tests(wh: Warehouse) -> pd.DataFrame:
    """Data tests for the Phase 2 layer: the semantic layer must agree with direct computation on the facts."""
    close = lambda a, b: f"SELECT CASE WHEN ABS(({a}) - ({b})) < 1e-9 * (ABS(({b})) + 1) THEN 0 ELSE 1 END"  # noqa: E731
    tests = [
        (
            "kpi:on_time overall = direct",
            close(
                "SELECT 100.0*SUM(numerator)/SUM(denominator) FROM kpi_monthly WHERE kpi='on_time_delivery' AND dimension='overall'",
                "SELECT 100.0*AVG(is_on_time) FROM fact_orders WHERE is_on_time IS NOT NULL",
            ),
        ),
        (
            "kpi:return_rate overall = direct",
            close(
                "SELECT 100.0*SUM(numerator)/SUM(denominator) FROM kpi_monthly WHERE kpi='return_rate' AND dimension='overall'",
                "SELECT 100.0*AVG(return_flag) FROM fact_orders WHERE delivered_date_key IS NOT NULL",
            ),
        ),
        (
            "kpi:avg_rating overall = direct",
            close(
                "SELECT SUM(numerator)/SUM(denominator) FROM kpi_monthly WHERE kpi='avg_rating' AND dimension='overall'",
                "SELECT AVG(rating) FROM fact_feedback WHERE rating IS NOT NULL",
            ),
        ),
        (
            "kpi:net_revenue overall = fact total",
            close(
                "SELECT SUM(numerator) FROM kpi_monthly WHERE kpi='net_revenue' AND dimension='overall'",
                "SELECT SUM(net_revenue) FROM fact_orders",
            ),
        ),
        (
            "kpi:every region slice sums to the overall count",
            "SELECT COUNT(*) FROM (SELECT year_month, kpi, SUM(n) AS n FROM kpi_monthly WHERE dimension='region' GROUP BY 1,2) r "
            "JOIN (SELECT year_month, kpi, SUM(n) AS n FROM kpi_monthly WHERE dimension='overall' GROUP BY 1,2) o "
            "ON o.year_month=r.year_month AND o.kpi=r.kpi WHERE r.n <> o.n AND r.kpi NOT IN ('avg_rating','nps_proxy')",
        ),
        (
            "kpi:suppressed cells carry no value",
            "SELECT COUNT(*) FROM kpi_monthly WHERE suppressed = 1 AND value IS NOT NULL",
        ),
        (
            "kpi:cells with n>=30 carry a value",
            "SELECT COUNT(*) FROM kpi_monthly WHERE suppressed = 0 AND value IS NULL",
        ),
        (
            "kpi:percent KPIs within 0..100",
            "SELECT COUNT(*) FROM kpi_monthly WHERE kpi IN ('csat','reopen_rate','on_time_delivery','return_rate','repeat_purchase_90d') "
            "AND (value < 0 OR value > 100)",
        ),
        (
            "kpi:NPS within -100..100",
            "SELECT COUNT(*) FROM kpi_monthly WHERE kpi='nps_proxy' AND (value < -100 OR value > 100)",
        ),
        (
            "segments:one row per ordering customer",
            "SELECT ABS((SELECT COUNT(*) FROM customer_segments) - (SELECT COUNT(DISTINCT customer_key) FROM fact_orders "
            "WHERE status <> 'Cancelled' AND customer_key <> -1))",
        ),
        (
            "segments:no customer without a segment",
            "SELECT COUNT(*) FROM customer_segments WHERE rfm_segment IS NULL OR cluster_label IS NULL",
        ),
    ]
    rows = []
    for n, s in tests:
        v = _violations(wh, s)
        rows.append(dict(test=n, violations=v, passed=v == 0))
    return pd.DataFrame(rows)


def nlp_tests(wh: Warehouse) -> pd.DataFrame:
    """Data tests for the NLP layer (run only when the NLP step ran)."""
    tests = [
        ("nlp: one prediction per feedback row", "SELECT CASE WHEN (SELECT COUNT(*) FROM fact_feedback_nlp) = (SELECT COUNT(*) FROM fact_feedback) THEN 0 ELSE 1 END"),
        ("nlp: every feedback id predicted exactly once", "SELECT COUNT(*) FROM (SELECT feedback_id FROM fact_feedback_nlp GROUP BY feedback_id HAVING COUNT(*) > 1) x"),
        ("nlp: no prediction without a fact row", "SELECT COUNT(*) FROM fact_feedback_nlp n LEFT JOIN fact_feedback f ON f.feedback_id = n.feedback_id WHERE f.feedback_id IS NULL"),
        ("nlp: sentiment in allowed set", "SELECT COUNT(*) FROM fact_feedback_nlp WHERE sentiment NOT IN ('negative','neutral','positive')"),
        ("nlp: confidences in [0,1]", "SELECT COUNT(*) FROM fact_feedback_nlp WHERE sentiment_conf < 0 OR sentiment_conf > 1 OR theme_conf < 0 OR theme_conf > 1"),
        ("nlp: every row has a theme", "SELECT COUNT(*) FROM fact_feedback_nlp WHERE theme IS NULL OR theme = ''"),
        ("nlp: theme shares sum to 1 per unsuppressed cell", "SELECT COUNT(*) FROM (SELECT year_month, dimension, member, SUM(share) s FROM theme_monthly WHERE suppressed = 0 GROUP BY 1,2,3) x WHERE ABS(s - 1) > 1e-9"),
        ("nlp: negative_sentiment_rate overall = direct", "SELECT CASE WHEN ABS((SELECT 100.0*SUM(numerator)/SUM(denominator) FROM kpi_monthly WHERE kpi='negative_sentiment_rate' AND dimension='overall') - (SELECT 100.0*AVG(CASE WHEN sentiment='negative' THEN 1 ELSE 0 END) FROM fact_feedback_nlp)) < 1e-9 THEN 0 ELSE 1 END"),
    ]  # fmt: skip
    rows = []
    for name, sql in tests:
        bad = _violations(wh, sql)
        rows.append(dict(test=name, violations=bad, passed=bad == 0))
    return pd.DataFrame(rows)


def intelligence_tests(wh: Warehouse) -> pd.DataFrame:
    """Data tests for the Phase 4 tables."""
    tests = [
        ("intel: priority ranks are 1..n without gaps", "SELECT CASE WHEN (SELECT MAX(rank) FROM priority_scores) = (SELECT COUNT(*) FROM priority_scores) AND (SELECT COUNT(DISTINCT rank) FROM priority_scores) = (SELECT COUNT(*) FROM priority_scores) THEN 0 ELSE 1 END"),
        ("intel: priority score within 0..100", "SELECT COUNT(*) FROM priority_scores WHERE priority_score < 0 OR priority_score > 100"),
        ("intel: top priority scores 100", "SELECT CASE WHEN (SELECT MAX(priority_score) FROM priority_scores) = 100 OR (SELECT COALESCE(SUM(rar_annual), 0) FROM revenue_at_risk) = 0 THEN 0 ELSE 1 END"),
        ("intel: revenue at risk is never negative", "SELECT COUNT(*) FROM revenue_at_risk WHERE rar_annual < 0 OR rar_low < 0 OR rar_high < rar_low"),
        ("intel: interval brackets the estimate", "SELECT COUNT(*) FROM revenue_at_risk WHERE gap IS NOT NULL AND (gap < ci_low OR gap > ci_high)"),
        ("intel: segment revenue at risk reconciles with theme total (within 1%)", "SELECT CASE WHEN ABS((SELECT COALESCE(SUM(rar_annual), 0) FROM revenue_at_risk_segment) - (SELECT COALESCE(SUM(rar_annual), 0) FROM revenue_at_risk)) <= 0.01 * (SELECT COALESCE(SUM(rar_annual), 0) FROM revenue_at_risk) + 1 THEN 0 ELSE 1 END"),
        ("intel: alerts are statistically significant", "SELECT COUNT(*) FROM emerging_alerts WHERE min_p >= 0.001"),
        ("intel: recommendations reference ranked themes", "SELECT COUNT(*) FROM recommendations r LEFT JOIN priority_scores p ON p.theme = r.theme WHERE p.theme IS NULL"),
        ("intel: every recommendation has an owner and action", "SELECT COUNT(*) FROM recommendations WHERE owner = '' OR action = ''"),
    ]  # fmt: skip
    rows = []
    for name, sql in tests:
        v = _violations(wh, sql)
        rows.append(dict(test=name, violations=v, passed=v == 0))
    return pd.DataFrame(rows)


def decision_tests(wh: Warehouse) -> pd.DataFrame:
    """Data tests for the decision-logic tables (causal_effects, theme_forecast*, root_causes)."""
    tests = [
        ("decision: one causal row per negative theme", "SELECT CASE WHEN (SELECT COUNT(*) FROM causal_effects) = (SELECT COUNT(DISTINCT theme) FROM causal_effects) THEN 0 ELSE 1 END"),
        ("decision: causal interval brackets the estimate", "SELECT COUNT(*) FROM causal_effects WHERE effect IS NOT NULL AND (effect < ci_low OR effect > ci_high)"),
        ("decision: forecasts are never negative", "SELECT COUNT(*) FROM theme_forecast_series WHERE value < 0 OR lo < 0 OR hi < 0"),
        ("decision: forecast range brackets the forecast", "SELECT COUNT(*) FROM theme_forecast_series WHERE kind = 'forecast' AND (lo > value + 1e-9 OR hi < value - 1e-9)"),
        ("decision: root-cause q-values are probabilities", "SELECT COUNT(*) FROM root_causes WHERE q_value < 0 OR q_value > 1"),
        ("decision: root causes are over-represented and significant", "SELECT COUNT(*) FROM root_causes WHERE lift < 1.5 OR q_value >= 0.01"),
    ]  # fmt: skip
    # In "exposure" mode (customers rarely buy twice) the causal table only says "not measurable": no estimate columns to check.
    has_effect = "effect" in {
        r[0] if isinstance(r, (tuple, list)) else r for r in wh.query("SELECT * FROM causal_effects LIMIT 0").columns
    }
    if not has_effect:
        tests = [t for t in tests if "causal interval" not in t[0]]
    rows = []
    for name, sql in tests:
        v = _violations(wh, sql)
        rows.append(dict(test=name, violations=v, passed=v == 0))
    return pd.DataFrame(rows)
