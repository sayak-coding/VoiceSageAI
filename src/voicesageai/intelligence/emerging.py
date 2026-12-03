"""Emerging-issue detection: a Poisson surge test on weekly theme counts, per slice.

For a theme in a slice (overall, or one region / channel / category) and week w:
  baseline rate = share of the slice's feedback on that theme in the 12 weeks ending two weeks before w, shrunk toward the
                  theme's all-time rate in that slice (k = 50 pseudo-observations) so thin slices do not over-react;
  expected      = baseline rate x the slice's feedback volume in week w;
  p-value       = P(X >= observed) for X ~ Poisson(expected).
Two scales are tested, because a small slice produces only one or two events a week even during a real problem: the single
week, and the 4-week trailing window (baseline ending before the window). A week is *hot* on the single-week scale when
p < alpha, observed >= 3 and observed >= min_ratio x expected; on the 4-week scale when p < alpha_4w, observed >= 4 and the
same ratio. An alert is raised when two consecutive single weeks are hot, or one week with p < alpha_strong, or the 4-week
window is hot. The alert date is the end of the first alerting week, so the lag from the start of an issue to its alert is
measurable. Chronic issues are absorbed into the baseline after 12 weeks by design: they are the
priority score's job, not the alarm's.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import gammainc

DIMS = ["region", "channel", "category"]
BASE_WEEKS, GAP_WEEKS, SHRINK_K = 12, 2, 50.0


def poisson_sf_ge(k, lam):
    """P(X >= k) for X ~ Poisson(lam); k integer array >= 0."""
    k, lam = np.asarray(k, float), np.asarray(lam, float)
    p = np.where(k <= 0, 1.0, gammainc(np.maximum(k, 1), np.maximum(lam, 1e-12)))
    return np.clip(p, 0.0, 1.0)


def _slice_frames(d: pd.DataFrame, cross: bool = True, min_rows: int = 500):
    yield "overall", "All", d
    for dim in DIMS:
        for m, g in d.groupby(dim):
            if m not in ("Unknown", "") and len(g) >= min_rows:
                yield dim, str(m), g
    if cross:
        for a, b in (("region", "category"), ("region", "channel"), ("channel", "category")):
            for (x, y), g in d.groupby([a, b]):
                if "Unknown" not in (x, y) and len(g) >= min_rows:
                    yield f"{a}+{b}", f"{x}+{y}", g


def _expected(c, tot, r0, n, window: int, gap: int):
    """Expected count in the trailing `window` weeks ending at w, from the BASE_WEEKS ending `gap` weeks before the window."""
    c_cum, t_cum = np.concatenate([[0], np.cumsum(c)]), np.concatenate([[0], np.cumsum(tot)])
    exp, obs = np.full(n, np.nan), np.full(n, np.nan)
    for w in range(window - 1 + gap + BASE_WEEKS, n):
        s0 = w - window + 1  # first week of the window
        b1 = s0 - gap + 1  # exclusive end of baseline
        b0 = b1 - BASE_WEEKS
        cb, tb = c_cum[b1] - c_cum[b0], t_cum[b1] - t_cum[b0]
        rate = (cb + SHRINK_K * r0) / (tb + SHRINK_K)
        exp[w] = rate * (t_cum[w + 1] - t_cum[s0])
        obs[w] = c_cum[w + 1] - c_cum[s0]
    return exp, obs


def scan(d: pd.DataFrame, themes: list[str], alpha: float = 1e-3, alpha_strong: float = 1e-6, alpha_4w: float = 1e-4,
         min_ratio: float = 2.0, cross: bool = True) -> pd.DataFrame:  # fmt: skip
    weeks = pd.date_range(d["week_start"].min(), d["week_start"].max(), freq="7D")
    n = len(weeks)
    rows = []
    n_series = 0
    for dim, member, g in _slice_frames(d, cross):
        tot = g.groupby("week_start").size().reindex(weeks, fill_value=0).to_numpy(float)
        cnt = g.groupby(["week_start", "theme"]).size().unstack(fill_value=0).reindex(weeks, fill_value=0)
        for th in themes:
            n_series += 1
            c = cnt[th].to_numpy(float) if th in cnt else np.zeros(n)
            r0 = c.sum() / max(tot.sum(), 1)
            e1, o1 = _expected(c, tot, r0, n, 1, GAP_WEEKS)
            e4, o4 = _expected(c, tot, r0, n, 4, 1)
            ok1, ok4 = ~np.isnan(e1), ~np.isnan(e4)
            p1 = np.where(ok1, poisson_sf_ge(np.nan_to_num(o1), np.nan_to_num(e1, nan=1e9)), 1.0)
            p4 = np.where(ok4, poisson_sf_ge(np.nan_to_num(o4), np.nan_to_num(e4, nan=1e9)), 1.0)
            hot1 = (
                ok1
                & (p1 < alpha)
                & (np.nan_to_num(o1) >= 3)
                & (np.nan_to_num(o1) >= min_ratio * np.nan_to_num(e1, nan=1e9))
            )
            hot4 = (
                ok4
                & (p4 < alpha_4w)
                & (np.nan_to_num(o4) >= 4)
                & (np.nan_to_num(o4) >= min_ratio * np.nan_to_num(e4, nan=1e9))
            )
            strong1 = ok1 & (p1 < alpha_strong) & (np.nan_to_num(o1) >= 3)
            prev1 = np.concatenate([[False], hot1[:-1]])
            alert = (hot1 & prev1) | strong1 | hot4
            hot = hot1 | hot4
            w = 0
            while w < n:
                if not hot[w]:
                    w += 1
                    continue
                e = w
                while e + 1 < n and hot[e + 1]:
                    e += 1
                run = np.arange(w, e + 1)
                if alert[run].any():
                    fa = int(run[alert[run]][0])
                    use4 = bool(hot4[run].any())
                    sl = slice(w, e + 1)
                    rows.append({"theme": th, "dimension": dim, "member": member,
                                 "first_hot_week": weeks[w].date().isoformat(), "last_hot_week": weeks[e].date().isoformat(),
                                 "alert_date": (weeks[fa] + pd.Timedelta(days=6)).date().isoformat(), "weeks": e - w + 1,
                                 "observed": int(np.nanmax(o4[sl]) if use4 else np.nanmax(o1[sl])),
                                 "expected": round(float(np.nanmax(e4[sl]) if use4 else np.nanmax(e1[sl])), 1),
                                 "window": "4 weeks" if use4 and not (hot1 & prev1)[run].any() else "1 week",
                                 "min_p": float(min(p1[sl].min(), p4[sl].min()))})  # fmt: skip
                w = e + 1
    cols = [
        "theme",
        "dimension",
        "member",
        "first_hot_week",
        "last_hot_week",
        "alert_date",
        "weeks",
        "observed",
        "expected",
        "window",
        "min_p",
    ]
    out = pd.DataFrame(rows, columns=cols)
    out = out.astype({"observed": float, "expected": float, "weeks": int, "min_p": float})
    out["ratio"] = (out["observed"] / out["expected"].clip(lower=0.1)).round(1)
    out = out.sort_values(["alert_date", "min_p"]).reset_index(drop=True)
    out.attrs["n_series"] = n_series
    return out


def _in_scope(ep, issue) -> bool:
    """An alert counts for a planted issue if its slice is overall, or no dimension of the slice contradicts the issue's scope
    (an issue scoped to the East region is contradicted by a West slice; an issue open on a dimension ("ALL") shows up
    in every member of it, which is a legitimate echo, not a false alarm)."""
    if ep["dimension"] == "overall":
        return True
    for dim, m in zip(ep["dimension"].split("+"), ep["member"].split("+")):
        attr = issue[dim] if dim in issue else "ALL"
        if attr != "ALL" and attr != m:
            return False
    return True


def score_alerts(alerts: pd.DataFrame, planted: pd.DataFrame, slack_days: int = 28, years: float = 2.0):
    """Match alerts to planted issues: same theme, in scope, alert raised no earlier than the issue's start and no later
    than its end + slack. Alerts matching no issue are false alarms. Evaluation only (reads the answer key)."""
    matched = pd.Series(False, index=alerts.index)
    rows = []
    for _, p in planted.iterrows():
        s, e = pd.Timestamp(p["start_date"]), pd.Timestamp(p["end_date"])
        best = None
        for i, a in alerts.iterrows():
            if a["theme"] != p["theme"] or not _in_scope(a, p):
                continue
            ad = pd.Timestamp(a["alert_date"])
            if s <= ad <= e + pd.Timedelta(days=slack_days):
                matched[i] = True
                if best is None or a["alert_date"] < best["alert_date"]:
                    best = a
        chronic = (e - s).days > 540  # lasts the whole history: absorbed into the baseline, not an onset
        rows.append({"issue": p["issue_id"], "theme": p["theme"], "start": p["start_date"], "end": p["end_date"],
                     "chronic": chronic, "detected": None if chronic else best is not None,
                     "alert_date": None if best is None else best["alert_date"],
                     "lag_days": None if best is None else int((pd.Timestamp(best["alert_date"]) - s).days),
                     "where": None if best is None else f"{best['dimension']}={best['member']}"})  # fmt: skip
    res = pd.DataFrame(rows)
    testable = res[~res["chronic"]]
    det = testable[testable["detected"] == True]  # noqa: E712
    fa = int((~matched).sum())
    ns = alerts.attrs.get("n_series")
    return {"table": res, "detected": len(det), "testable": len(testable),
            "median_lag_days": None if det.empty else float(det["lag_days"].median()),
            "false_alarms": fa, "alerts": len(alerts), "false_alarm_share": round(fa / max(len(alerts), 1), 3),
            "false_alarms_per_series_year": None if not ns else round(fa / ns / years, 4), "n_series": ns}  # fmt: skip
