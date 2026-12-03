"""Did the fix work? Compare how often a problem is mentioned before and after a fix.

For a problem T with a fix that took effect on date D (or a rollout from D1 to D2):
    before = the complete weeks just before the fix started (up to 8)
    after  = the complete weeks from the day the fix finished (up to 8; at least 3 are needed)
    rate   = mentions of T per 100 reviews in the window   (per review, so a busier week is not mistaken for more problems)
    ratio  = rate after / rate before            exact test and interval from the binomial split of the pooled mentions
The weeks of a rollout are left out. The same ratio is computed for all OTHER complaint themes together as a check: if they moved
by a similar amount, something general (season, campaign, a change in who writes reviews) may explain the change, and the
result is marked "confounded".

What this is not: a controlled experiment. Anything else that changed at the same time is invisible here. The wording says
"fell after the fix", never "the fix caused it".
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

import pandas as pd
from scipy.stats import beta, binomtest

BEFORE_WEEKS, AFTER_WEEKS, MIN_AFTER_WEEKS, MIN_BEFORE_MENTIONS = 8, 8, 3, 10
ALPHA = 0.05
SQL = (
    "SELECT e.week_start AS week_start, n.theme AS theme, COUNT(*) AS k FROM v_feedback_enriched e "
    "JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id GROUP BY 1, 2"
)


def _d(x) -> date:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x)[:10])


def fix_window(history: list[dict], status: str) -> tuple[date, date | None] | None:
    """(fix started, fix finished) from an issue's history (oldest first), or None when there is no fix to judge.
    Each change may carry `effective_date`, the day the fix really took effect (people record the status later)."""
    if status not in ("in_process", "resolved"):
        return None
    ev = [(h["new_status"], _d(h.get("effective_date") or h["changed_at"])) for h in history]
    if status == "resolved":
        end_i = max((i for i, (s, _) in enumerate(ev) if s == "resolved"), default=None)
        if end_i is None:
            return None
        end = ev[end_i][1]
        # the in-process stretch right before the last resolution; earlier cycles that ended in a reopen do not count
        prior_res = [i for i, (s, _) in enumerate(ev[:end_i]) if s == "resolved"]
        lo = prior_res[-1] if prior_res else -1
        starts = [d for s, d in ev[lo + 1 : end_i] if s == "in_process"]
        return (min(starts) if starts else end), end
    start_i = max((i for i, (s, _) in enumerate(ev) if s == "in_process"), default=None)
    return (ev[start_i][1], None) if start_i is not None else None


def complete_weeks(weekly: pd.DataFrame, data_end) -> list[date]:
    """Week starts (Mondays) whose seven days are all within the data."""
    end = _d(data_end)
    return sorted(w for w in weekly["week_start"].map(_d).unique() if w + timedelta(days=6) <= end)


def _window_counts(wk: pd.DataFrame, tot: pd.Series, theme: str, others: list[str], weeks: list[date]):
    sel = wk[wk["week_start"].isin(weeks)]
    n = int(tot.reindex(weeks).fillna(0).sum())
    k = int(sel.loc[sel["theme"] == theme, "k"].sum())
    ko = int(sel.loc[sel["theme"].isin(others), "k"].sum())
    return k, ko, n


def _ratio(k1: int, n1: int, k2: int, n2: int) -> dict:
    """Rate ratio after/before with an exact conditional test (mentions after ~ Binomial(all mentions, share of reviews after))."""
    if n1 <= 0 or n2 <= 0:
        return {"ratio": None, "lo": None, "hi": None, "p": 1.0}
    m = k1 + k2
    if m == 0:
        return {"ratio": None, "lo": None, "hi": None, "p": 1.0}
    p0 = n2 / (n1 + n2)
    p = float(binomtest(k2, m, p0).pvalue)
    # Clopper-Pearson interval for the share of mentions that fall after, turned into a rate ratio
    lo = beta.ppf(ALPHA / 2, k2, m - k2 + 1) if k2 > 0 else 0.0
    hi = beta.ppf(1 - ALPHA / 2, k2 + 1, m - k2) if k2 < m else 1.0

    def to_ratio(q):  # share q of mentions after  ->  rate ratio
        return (q / (1 - q)) * (n1 / n2) if q < 1 else math.inf

    ratio = (k2 / n2) / (k1 / n1) if k1 > 0 else math.inf
    return {"ratio": ratio, "lo": to_ratio(lo), "hi": to_ratio(hi), "p": p}


def assess(wk: pd.DataFrame, tot: pd.Series, theme: str, others: list[str], start: date, end: date | None, data_end,
           before_weeks: int = BEFORE_WEEKS, after_weeks: int = AFTER_WEEKS) -> dict:  # fmt: skip
    """One verdict for one problem. `wk`: week_start, theme, k.  `tot`: reviews per week (index = week_start)."""
    weeks = complete_weeks(wk, data_end)
    fin = end or start
    before = [w for w in weeks if w + timedelta(days=7) <= start][-before_weeks:]
    after = [w for w in weeks if w >= fin][:after_weeks]
    k1, ko1, n1 = _window_counts(wk, tot, theme, others, before)
    k2, ko2, n2 = _window_counts(wk, tot, theme, others, after)
    out = {"theme": theme, "fix_start": start.isoformat(), "fix_end": end.isoformat() if end else None, "weeks_before": len(before),
           "weeks_after": len(after), "mentions_before": k1, "mentions_after": k2, "reviews_before": n1, "reviews_after": n2,
           "per100_before": round(100 * k1 / n1, 2) if n1 else None, "per100_after": round(100 * k2 / n2, 2) if n2 else None,
           "ratio": None, "ci_low": None, "ci_high": None, "p_value": None, "others_ratio": None, "others_p": None,
           "verdict": "too_early", "confounded": False}  # fmt: skip
    if len(after) < MIN_AFTER_WEEKS:
        out["verdict"] = "too_early"
        return out
    if k1 < MIN_BEFORE_MENTIONS:
        out["verdict"] = "too_few"
        return out
    r = _ratio(k1, n1, k2, n2)
    out.update(ratio=_f(r["ratio"]), ci_low=_f(r["lo"]), ci_high=_f(r["hi"]), p_value=_f(r["p"], 4))
    c = _ratio(ko1, n1, ko2, n2)
    out.update(others_ratio=_f(c["ratio"]), others_p=_f(c["p"], 4))
    sig = r["p"] < ALPHA
    if sig and r["ratio"] < 1 and r["hi"] < 1:
        out["verdict"] = "improved"
    elif sig and r["ratio"] > 1 and r["lo"] > 1:
        out["verdict"] = "worse"
    else:
        out["verdict"] = "no_clear_change"
    # did everything else move the same way by a similar amount?
    if (
        c["ratio"]
        and out["verdict"] in ("improved", "worse")
        and c["p"] < ALPHA
        and (c["ratio"] - 1) * (r["ratio"] - 1) > 0
    ):
        out["confounded"] = abs(math.log(c["ratio"])) >= 0.5 * abs(math.log(r["ratio"]))
    return out


def _f(x, nd=3):
    return (
        None
        if x is None or (isinstance(x, float) and math.isnan(x))
        else (None if x == math.inf else round(float(x), nd))
    )


def sentence(r: dict, label: str) -> str:
    v = r["verdict"]
    if v == "too_early":
        return f"{label}: too early to say; at least {MIN_AFTER_WEEKS} complete weeks after the fix are needed ({r['weeks_after']} so far)."
    if v == "too_few":
        return f"{label}: too few mentions before the fix ({r['mentions_before']}) to judge a change."
    a, b = r["per100_before"], r["per100_after"]
    span = f"{r['weeks_before']} weeks before and {r['weeks_after']} weeks after"
    if v == "no_clear_change":
        return f"{label}: no clear change ({a} to {b} mentions per 100 reviews, {span}); the difference is within normal variation."
    pct = abs(1 - r["ratio"]) * 100
    word = "fell" if v == "improved" else "rose"
    s = f"{label}: mentions {word} {pct:.0f}% after the fix ({a} to {b} per 100 reviews, {span})."
    if r["confounded"]:
        s += " Other problems moved the same way, so part of this may be a general shift rather than the fix."
    return s


def run(rows_fn, tx: dict, history_for, statuses: dict, data_end) -> list[dict]:
    """rows_fn(sql) -> list of dicts; history_for(theme) -> history oldest first; statuses: theme -> current status."""
    wk = pd.DataFrame(rows_fn(SQL))
    if wk.empty:
        return []
    wk["week_start"] = wk["week_start"].map(_d)
    tot = wk.groupby("week_start")["k"].sum()
    neg = [t for t, s in tx.items() if s.get("polarity") == "negative"]
    out = []
    for theme, status in statuses.items():
        win = fix_window(history_for(theme), status)
        if not win or theme not in tx:
            continue
        others = [t for t in neg if t != theme]
        res = assess(wk, tot, theme, others, win[0], win[1], data_end)
        res.update(label=tx[theme]["label"], status=status)
        res["sentence"] = sentence(res, tx[theme]["label"])
        out.append(res)
    return out


def validate_on_planted(rows_fn, planted: list[dict], tx: dict, data_end) -> pd.DataFrame:
    """Simulated validation: pretend each planted issue was fixed on its end date. A fix that really ended the problem should be
    judged 'improved' (only issues big enough to see at the whole-company level can be, so the result is a recall, not 100%)."""
    wk = pd.DataFrame(rows_fn(SQL))
    wk["week_start"] = wk["week_start"].map(_d)
    tot = wk.groupby("week_start")["k"].sum()
    neg = [t for t, s in tx.items() if s.get("polarity") == "negative"]
    rows = []
    for p in planted:
        end = _d(p["end_date"])
        if end + timedelta(days=7 * MIN_AFTER_WEEKS + 7) > _d(data_end) or p["theme"] not in tx:
            continue
        r = assess(wk, tot, p["theme"], [t for t in neg if t != p["theme"]], end, end, data_end)
        rows.append(
            {
                "id": p["id"],
                "theme": p["theme"],
                "end": str(end),
                "verdict": r["verdict"],
                "ratio": r["ratio"],
                "before": r["mentions_before"],
            }
        )
    return pd.DataFrame(rows)
