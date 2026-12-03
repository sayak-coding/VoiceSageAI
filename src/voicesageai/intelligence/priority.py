"""Priority score: which problem should the business fix first?

raw = revenue_at_risk x negative_rate x (fixability / 3)
  * revenue_at_risk already scales with how often the theme is voiced (orders per month), so prevalence enters through it
    and is not multiplied in a second time.
  * negative_rate = share of the theme's mentions that the sentiment model calls negative (guards against themes that
    are mostly neutral talk).
  * fixability (1 hard .. 3 easy) comes from the theme taxonomy: an easy fix is worth more than a hard one of equal size.
score = 100 x raw / max(raw). Momentum compares the last 90 days with the 90 days before.
"""

from __future__ import annotations

import pandas as pd


def priority_scores(d: pd.DataFrame, risk: pd.DataFrame, taxonomy: dict) -> pd.DataFrame:
    end = d["date"].max()
    last = d[d["date"] > end - pd.Timedelta(days=90)]
    prev = d[(d["date"] <= end - pd.Timedelta(days=90)) & (d["date"] > end - pd.Timedelta(days=180))]
    rows = []
    for _, r in risk.iterrows():
        th = r["theme"]
        spec = taxonomy[th]
        mentions = d[d["theme"] == th]
        neg_rate = float((mentions["sentiment"] == "negative").mean()) if len(mentions) else 0.0
        p_now = float((last["theme"] == th).mean()) if len(last) else 0.0
        p_prev = float((prev["theme"] == th).mean()) if len(prev) else 0.0
        raw = r["rar_annual"] * neg_rate * spec["fixability"] / 3
        rows.append({"theme": th, "label": spec["label"], "issue_category": spec["issue_category"],
                     "fixability": spec["fixability"], "prevalence_90d": round(p_now * 100, 2),
                     "momentum": round(p_now / p_prev, 2) if p_prev > 0 else float("nan"),
                     "negative_rate": round(neg_rate, 3), "rar_annual": r["rar_annual"], "raw": raw})  # fmt: skip
    out = pd.DataFrame(rows)
    mx = out["raw"].max()
    out["priority_score"] = (100 * out["raw"] / mx).round(1) if mx > 0 else 0.0
    out = out.drop(columns="raw").sort_values("priority_score", ascending=False).reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out
