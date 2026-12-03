"""One analysis frame that joins customer voice (text + NLP) to who said it, which order it was about, and what the
customer did next. Everything in Phase 4 reads this frame, never the raw facts."""

from __future__ import annotations

import pandas as pd

from ..warehouse.engine import Warehouse

SQL = """
SELECT e.feedback_id, e.date, e.year_month, e.week_start, e.region, e.channel, e.category, e.sub_category,
       e.loyalty_tier, e.feedback_text, f.customer_key, f.order_id,
       n.sentiment, n.sentiment_conf, n.theme, n.theme_conf, n.language_detected,
       o.order_value AS order_revenue, o.repeat_90d, o.repeat_90d_eligible,
       COALESCE(s.rfm_segment, 'Unsegmented') AS rfm_segment
FROM v_feedback_enriched e
JOIN fact_feedback f ON f.feedback_id = e.feedback_id
JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id
LEFT JOIN fact_orders o ON o.order_id = f.order_id
LEFT JOIN customer_segments s ON s.customer_key = f.customer_key
"""


def load_frame(wh: Warehouse) -> pd.DataFrame:
    df = wh.query(SQL)
    df["date"] = pd.to_datetime(df["date"])
    df["week_start"] = pd.to_datetime(df["week_start"])
    return df
