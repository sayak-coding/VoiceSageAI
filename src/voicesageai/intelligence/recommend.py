"""Ranked, evidence-linked recommendations: what to fix, where, why it matters, and what customers actually said."""

from __future__ import annotations

import pandas as pd
import yaml

from ..contracts import contract_path

DIMS = ["region", "channel", "category"]


def load_actions() -> dict:
    return yaml.safe_load((contract_path("actions.yaml")).read_text(encoding="utf-8"))["actions"]


def hotspot(d: pd.DataFrame, theme: str, days: int = 90, min_theme_rows: int = 15) -> str:
    """The slice where the theme is most over-represented in the last `days` days (lift over its overall share)."""
    last = d[d["date"] > d["date"].max() - pd.Timedelta(days=days)]
    base = (last["theme"] == theme).mean()
    best, best_lift = "", 1.5
    if base <= 0:
        return ""
    for dim in DIMS:
        for m, g in last.groupby(dim):
            k = int((g["theme"] == theme).sum())
            if m in ("Unknown", "") or k < min_theme_rows:
                continue
            lift = (k / len(g)) / base
            if lift > best_lift:
                best, best_lift = f"{dim}={m} ({lift:.1f}x the average share)", lift
    return best


def verbatims(d: pd.DataFrame, theme: str, n: int = 3, days: int = 180) -> list[str]:
    last = d[
        (d["date"] > d["date"].max() - pd.Timedelta(days=days)) & (d["theme"] == theme) & (d["sentiment"] == "negative")
    ]
    last = last.sort_values(["theme_conf", "date"], ascending=False)
    picked, seen = [], set()
    for _, r in last.iterrows():  # one per language first, so different languages are represented
        if r["language_detected"] not in seen:
            picked.append(r)
            seen.add(r["language_detected"])
        if len(picked) == n:
            break
    for _, r in last.iterrows():
        if len(picked) >= n:
            break
        if r["feedback_id"] not in {p["feedback_id"] for p in picked}:
            picked.append(r)
    return [f"[{r['feedback_id']}] {str(r['feedback_text'])[:200]}" for r in picked[:n]]


def recommend(
    d: pd.DataFrame, prio: pd.DataFrame, risk: pd.DataFrame, alerts: pd.DataFrame, top: int = 10
) -> pd.DataFrame:
    actions = load_actions()
    end = d["date"].max()
    recent_alerts = (
        alerts[pd.to_datetime(alerts["alert_date"]) > end - pd.Timedelta(days=90)] if len(alerts) else alerts
    )
    rows = []
    for _, p in prio.head(top).iterrows():
        th = p["theme"]
        a = actions.get(th, {})
        r = risk[risk["theme"] == th].iloc[0]
        act = recent_alerts[recent_alerts["theme"] == th] if len(recent_alerts) else recent_alerts
        urgent = len(act) > 0
        rows.append({
            "rank": int(p["rank"]), "theme": th, "label": p["label"], "priority_score": p["priority_score"],
            "urgent": urgent, "owner": a.get("owner", ""), "action": a.get("action", ""), "success_metric": a.get("metric", ""),
            "rar_annual": r["rar_annual"], "rar_low": r["rar_low"], "rar_high": r["rar_high"],
            "retention_gap_pts": round(r["gap"] * 100, 1) if r["gap"] == r["gap"] else None,
            "prevalence_90d_pct": p["prevalence_90d"], "momentum": p["momentum"], "hotspot": hotspot(d, th),
            "active_alert": "; ".join(f"{x.dimension}={x.member} since {x.first_hot_week}" for x in act.itertuples()) if urgent else "",
            "verbatims": " || ".join(verbatims(d, th)),
        })  # fmt: skip
    return pd.DataFrame(rows)
