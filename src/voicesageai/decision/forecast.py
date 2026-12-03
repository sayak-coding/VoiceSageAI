"""Weekly volume forecast for every negative theme, with honest intervals and a backtest against a naive baseline.

Model: damped-trend exponential smoothing (Holt) on the square root of the weekly count, which stabilises the variance of
count data. Smoothing parameters are chosen per theme by one-step error. The prediction interval is not a formula: it comes from
a rolling-origin backtest over the last `BACKTEST_ORIGINS` weeks, taking the empirical 10th and 90th percentile of the h-step
error. The same backtest scores the model against the naive "next weeks look like the last four" forecast, so every theme shows
whether the model earns its keep (`skill` > 0) or not.

What it can and cannot do: it follows ramps, decay and drifts, so it warns about issues that are building. It cannot foresee an
abrupt onset (a planted batch defect that starts on a Monday): those are the Poisson alert's job (intelligence/emerging.py).
A surge warning needs the 90th-percentile forecast of the next two weeks to be at least `SURGE_RATIO` x the 12-week median, the
median forecast to be rising, and enough volume to matter.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

HORIZON, BACKTEST_ORIGINS, MIN_WEEKS, MIN_BASE = 4, 26, 40, 3.0
SURGE_RATIO, HISTORY_WEEKS = 1.5, 26
GRID_A, GRID_B, PHI = (0.1, 0.2, 0.35, 0.5), (0.05, 0.1, 0.2), 0.9


def weekly_counts(wh, themes: list[str]) -> pd.DataFrame:
    """Wide frame: one row per complete week (index = week start), one column per theme."""
    df = wh.query(
        "SELECT d.week_start, d.date, n.theme FROM fact_feedback f JOIN dim_date d ON d.date_key = f.date_key "
        "JOIN fact_feedback_nlp n ON n.feedback_id = f.feedback_id WHERE n.sentiment = 'negative'"
    )
    df["week_start"] = pd.to_datetime(df["week_start"])
    last_day = pd.to_datetime(df["date"]).max()
    wide = df.groupby(["week_start", "theme"]).size().unstack(fill_value=0).reindex(columns=themes, fill_value=0)
    full = pd.date_range(wide.index.min(), wide.index.max(), freq="7D")
    wide = wide.reindex(full, fill_value=0)
    if last_day < wide.index.max() + pd.Timedelta(
        days=6
    ):  # the latest week is partial: drop it, it would look like a collapse
        wide = wide.iloc[:-1]
    return wide


def _holt(y: np.ndarray, a: float, b: float, phi: float = PHI):
    level, trend = y[:4].mean(), 0.0
    sse = 0.0
    for v in y[4:]:
        pred = level + phi * trend
        sse += (v - pred) ** 2
        new = a * v + (1 - a) * pred
        trend = b * (new - level) + (1 - b) * phi * trend
        level = new
    return level, trend, sse


def _fit(y: np.ndarray):
    best = min(((_holt(y, a, b)[2], a, b) for a in GRID_A for b in GRID_B))
    return best[1], best[2]


def _forecast(y: np.ndarray, a: float, b: float, h: int = HORIZON) -> np.ndarray:
    level, trend, _ = _holt(y, a, b)
    damp = np.cumsum([PHI**k for k in range(1, h + 1)])
    return np.maximum(level + damp * trend, 0.0)


def forecast_series(counts: np.ndarray) -> dict | None:
    """Forecast one theme. Returns the point forecast, 80% range, backtest scores and a trend label."""
    n = len(counts)
    if n < MIN_WEEKS:
        return None
    y = np.sqrt(counts.astype(float))
    a, b = _fit(y)
    errs = {k: [] for k in range(1, HORIZON + 1)}
    mae_m, mae_n = [], []
    for o in range(n - BACKTEST_ORIGINS - HORIZON, n - HORIZON):
        if o < 20:
            continue
        ao, bo = _fit(y[:o])
        f = _forecast(y[:o], ao, bo) ** 2
        base = np.full(HORIZON, counts[max(0, o - 4) : o].mean())
        actual = counts[o : o + HORIZON]
        for k in range(1, HORIZON + 1):
            errs[k].append(np.sqrt(actual[k - 1]) - np.sqrt(f[k - 1]))
        mae_m.append(np.abs(actual - f).mean())
        mae_n.append(np.abs(actual - base).mean())
    f_sqrt = _forecast(y, a, b)
    lo, hi = [], []
    for k in range(1, HORIZON + 1):
        e = np.array(errs[k]) if errs[k] else np.zeros(1)
        lo.append(max(f_sqrt[k - 1] + np.percentile(e, 10), 0.0) ** 2)
        hi.append(max(f_sqrt[k - 1] + np.percentile(e, 90), 0.0) ** 2)
    f = f_sqrt**2
    # out-of-sample coverage: judge each backtest error against an interval built only from the errors before it
    inside = []
    for k in range(1, HORIZON + 1):
        e = np.array(errs[k])
        for i in range(max(8, len(e) // 2), len(e)):
            inside.append(np.percentile(e[:i], 10) <= e[i] <= np.percentile(e[:i], 90))
    cover = float(np.mean(inside)) if inside else float("nan")
    base12 = float(np.median(counts[-12:]))
    mm, mn = (float(np.mean(mae_m)), float(np.mean(mae_n))) if mae_m else (float("nan"), float("nan"))
    return {"forecast": f, "lo": np.array(lo), "hi": np.array(hi), "baseline_12w": base12, "mae_model": mm, "mae_naive": mn,
            "skill": round(1 - mm / mn, 3) if mn and mn == mn and mn > 0 else float("nan"), "coverage_80": round(cover, 3)}  # fmt: skip


def run(wh, themes: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (summary per theme, long series of last actuals + forecast for charts)."""
    wide = weekly_counts(wh, themes)
    summ, series = [], []
    future = pd.date_range(wide.index.max() + pd.Timedelta(days=7), periods=HORIZON, freq="7D")
    for th in themes:
        c = wide[th].to_numpy()
        r = forecast_series(c)
        if r is None:
            summ.append({"theme": th, "trend": "too little history", "warning": False, "weeks": len(c)})
            continue
        base = max(r["baseline_12w"], 0.0)
        next2_hi, next2_med = float(r["hi"][:2].mean()), float(r["forecast"][:2].mean())
        recent = float(c[-4:].mean())
        change = (float(r["forecast"].mean()) - recent) / max(recent, 1.0)
        warn = bool(
            base >= MIN_BASE and next2_hi >= SURGE_RATIO * base and next2_med >= 1.25 * base and next2_med > recent
        )
        trend = "rising" if change > 0.15 else "falling" if change < -0.15 else "steady"
        summ.append({"theme": th, "baseline_12w": round(base, 1), "recent_4w_avg": round(recent, 1),
                     "forecast_next4_avg": round(float(r["forecast"].mean()), 1), "forecast_high_next4_avg": round(float(r["hi"].mean()), 1),
                     "change_pct": round(100 * change, 1), "trend": trend, "warning": warn, "backtest_mae": round(r["mae_model"], 2),
                     "naive_mae": round(r["mae_naive"], 2), "skill": r["skill"], "coverage_80": r["coverage_80"], "weeks": len(c)})  # fmt: skip
        for d, v in list(zip(wide.index[-HISTORY_WEEKS:], c[-HISTORY_WEEKS:])):
            series.append(
                {
                    "theme": th,
                    "week_start": d.date().isoformat(),
                    "kind": "actual",
                    "value": float(v),
                    "lo": None,
                    "hi": None,
                }
            )
        for k, d in enumerate(future):
            series.append({"theme": th, "week_start": d.date().isoformat(), "kind": "forecast", "value": round(float(r["forecast"][k]), 2),
                           "lo": round(float(r["lo"][k]), 2), "hi": round(float(r["hi"][k]), 2)})  # fmt: skip
    return pd.DataFrame(summ), pd.DataFrame(series)
