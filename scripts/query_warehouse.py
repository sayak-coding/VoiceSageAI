"""Run a few example business questions against the Phase 1b warehouse.

python scripts/query_warehouse.py                 # uses data/warehouse.duckdb (or .sqlite)
python scripts/query_warehouse.py path/to/file    # any warehouse file
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
QUERIES = {
    "On-time delivery % and return % (delivered orders)": """
        SELECT ROUND(100.0 * AVG(is_on_time), 1) AS on_time_pct, ROUND(100.0 * AVG(return_flag), 1) AS return_pct
        FROM fact_orders WHERE has_delivery = 1 AND delivered_date_key IS NOT NULL""",
    "Late-delivery % by region (the planted East problem should stand out)": """
        SELECT r.region, ROUND(100.0 * AVG(CASE WHEN o.days_late > 0 THEN 1 ELSE 0 END), 1) AS late_pct, COUNT(*) AS orders
        FROM fact_orders o JOIN dim_region r ON r.region_key = o.region_key
        WHERE o.delivered_date_key IS NOT NULL GROUP BY r.region ORDER BY late_pct DESC""",
    "Average rating by product category": """
        SELECT category, ROUND(AVG(rating), 2) AS avg_rating, COUNT(*) AS rated_feedback
        FROM v_feedback_enriched WHERE category <> 'Unknown' AND rating IS NOT NULL
        GROUP BY category ORDER BY avg_rating""",
    "KPI layer: on-time delivery by region, last 6 months (blank = suppressed, n < 30)": """
        SELECT member AS region, year_month, ROUND(value, 1) AS on_time_pct
        FROM kpi_monthly WHERE kpi = 'on_time_delivery' AND dimension = 'region'
          AND year_month >= '2025-03' AND year_month <= '2025-08' ORDER BY member, year_month""",
    "Customer segments by RFM (customers, share of revenue)": """
        SELECT rfm_segment, COUNT(*) AS customers, ROUND(100.0 * SUM(net_revenue) / (SELECT SUM(net_revenue) FROM customer_segments), 1) AS revenue_pct
        FROM customer_segments GROUP BY rfm_segment ORDER BY revenue_pct DESC""",
    "Issue episodes found by the scan": """
        SELECT kpi, dimension, member, start, "end", worst, baseline FROM kpi_episodes ORDER BY peak_z DESC LIMIT 8""",
    "Feedback volume by language and source": """
        SELECT language, source, COUNT(*) AS items FROM v_feedback_enriched GROUP BY language, source ORDER BY items DESC""",
    "Average ticket resolution hours and reopen % by issue category": """
        SELECT issue_category, ROUND(AVG(resolution_hours), 1) AS avg_hours, ROUND(100.0 * AVG(reopened_flag), 1) AS reopen_pct
        FROM fact_tickets WHERE resolution_hours IS NOT NULL GROUP BY issue_category ORDER BY avg_hours DESC""",
}


def connect(path: Path):
    if path.suffix == ".duckdb":
        import duckdb

        con = duckdb.connect(str(path), read_only=True)
        return lambda sql: con.execute(sql).df()
    import sqlite3

    con = sqlite3.connect(str(path))
    return lambda sql: pd.read_sql_query(sql, con)


def main() -> None:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = next(
            (p for p in (ROOT / "data" / "warehouse.duckdb", ROOT / "data" / "warehouse.sqlite") if p.exists()), None
        )
        if path is None:
            sys.exit("No warehouse found. Run: python -m voicesageai.pipeline --raw data/raw --out data")
    query = connect(path)
    pd.set_option("display.width", 160)
    for title, sql in QUERIES.items():
        print(f"\n== {title}")
        print(query(sql).to_string(index=False))


if __name__ == "__main__":
    main()
