"""Causal estimate of what a complaint theme costs: matching and doubly robust adjustment on pre-order customer history.

The older retention gap (intelligence/risk.py) compares customers within three strata. This module asks the same question
more carefully. For each negative theme T:
  treated   = orders whose feedback was classed as theme T and negative;
  control   = orders whose feedback was not negative;
  outcome   = bought again within 90 days (only orders old enough for that to be known);
  covariates measured BEFORE the order: region, channel, loyalty tier, city tier, product category, order value, the
             customer's earlier order count and spend, tenure, and earlier late deliveries. Nothing measured after the order
             is used, because that could be part of the effect itself.
Two estimators are reported, and they should agree:
  AIPW      doubly robust (outcome model + propensity model); its 95% interval comes from the influence function.
  matching  nearest neighbour on the propensity score, 5 controls per treated order, with a caliper; used as a cross-check and
            for balance diagnostics (standardised mean differences before and after).
`effect` is positive when the theme lowers repurchase: the repurchase rate the treated customers would have had without the
problem, minus the rate they had. The E-value says how strong an unmeasured confounder would need to be to explain it away.

Limits (the README repeats them): customers who voice a problem are not all affected customers; covariates cannot capture
everything (a hidden "difficult customer" trait would bias the result); this is an observational estimate, not an experiment.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SQL = """
WITH ord AS (
    SELECT o.order_id, o.customer_key, d.date AS order_date, o.order_value, o.repeat_90d, o.repeat_90d_eligible,
           COALESCE(o.is_on_time, 1) AS on_time, o.has_delivery
    FROM fact_orders o JOIN dim_date d ON d.date_key = o.date_key
), hist AS (
    SELECT order_id, customer_key, order_date, order_value,
           COUNT(*) OVER (PARTITION BY customer_key ORDER BY order_date, order_id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior,
           COALESCE(SUM(order_value) OVER (PARTITION BY customer_key ORDER BY order_date, order_id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_spend,
           COALESCE(SUM(CASE WHEN has_delivery = 1 AND on_time = 0 THEN 1 ELSE 0 END) OVER (PARTITION BY customer_key
                          ORDER BY order_date, order_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_late
    FROM ord
)
SELECT e.order_id, e.date, e.region, e.channel, e.loyalty_tier, e.city_tier, e.category, n.sentiment, n.theme,
       h.order_value, h.n_prior, h.prior_spend, h.prior_late,
       o.repeat_90d, o.repeat_90d_eligible, c.signup_date
FROM v_feedback_enriched e
JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id
JOIN hist h ON h.order_id = e.order_id
JOIN ord o ON o.order_id = e.order_id
JOIN dim_customer c ON c.customer_id = e.customer_id
WHERE o.repeat_90d_eligible = 1
"""
CATS = ["region", "channel", "loyalty_tier", "city_tier", "category"]
NUMS = ["log_value", "n_prior", "log_prior_spend", "tenure_days", "prior_late"]
MIN_TREATED, MIN_CONTROL = 40, 200


def load_covariates(wh) -> pd.DataFrame:
    """One row per order with feedback, eligible for the 90-day outcome, with pre-order covariates only."""
    d = wh.query(SQL)
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values(["order_id", "date"]).drop_duplicates("order_id", keep="first")
    signup = pd.to_datetime(d["signup_date"], errors="coerce")
    d["tenure_days"] = (d["date"] - signup).dt.days.clip(lower=0).fillna(0)
    d["log_value"] = np.log1p(d["order_value"].astype(float).fillna(0))
    d["log_prior_spend"] = np.log1p(d["prior_spend"].astype(float))
    for c in CATS:
        d[c] = d[c].astype(str).fillna("Unknown")
    for c in ("n_prior", "prior_late"):
        d[c] = d[c].astype(float)
    d["y"] = d["repeat_90d"].astype(float)
    return d.reset_index(drop=True)


def _design(d: pd.DataFrame):
    enc = OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=False)
    sc = StandardScaler()
    X = np.hstack([enc.fit_transform(d[CATS]), sc.fit_transform(d[NUMS].to_numpy(float))])
    names = list(enc.get_feature_names_out(CATS)) + NUMS
    return X, names


def _smd(X: np.ndarray, t: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
    """Standardised mean difference of every column, treated vs control (control optionally weighted)."""
    xt, xc = X[t == 1], X[t == 0]
    wc = np.ones(len(xc)) if w is None else w
    mt = xt.mean(0)
    mc = (xc * wc[:, None]).sum(0) / wc.sum()
    sd = np.sqrt((xt.var(0) + xc.var(0)) / 2)
    return np.abs(mt - mc) / np.where(sd < 1e-9, 1.0, sd)


def evalue(rr: float) -> float:
    """VanderWeele-Ding E-value for a risk ratio (use the more extreme direction)."""
    if not np.isfinite(rr) or rr <= 0:
        return float("nan")
    rr = max(rr, 1 / rr)
    return round(float(rr + np.sqrt(rr * (rr - 1))), 2)


def estimate_theme(X: np.ndarray, y: np.ndarray, t: np.ndarray, m0: np.ndarray, seed: int = 42, _is_dummy=None) -> dict:
    """AIPW and matching for one theme. `t` is 1 for theme-T orders, 0 for controls; rows of other themes are already removed."""
    n1, n0 = int(t.sum()), int((1 - t).sum())
    ps_model = LogisticRegression(C=1.0, max_iter=500, random_state=seed).fit(X, t)
    e = np.clip(ps_model.predict_proba(X)[:, 1], 0.01, 0.99)
    # AIPW for the effect on the treated: tau = mean over treated of (counterfactual - observed)
    r0 = y - m0
    w = e / (1 - e)
    p1 = n1 / len(t)
    cf_rate = float(((t * m0).sum() + ((1 - t) * w * r0).sum()) / n1)  # treated outcome had they been controls
    obs_rate = float(y[t == 1].mean())
    effect = cf_rate - obs_rate
    infl = (t * (m0 - y) + (1 - t) * w * r0 - t * effect) / p1
    se = float(np.std(infl, ddof=1) / np.sqrt(len(t)))
    # matching on the logit of the propensity score, 5 controls each, caliper 0.2 SD, with replacement
    lg = np.log(e / (1 - e))
    caliper = 0.2 * lg.std()
    ti, ci = np.where(t == 1)[0], np.where(t == 0)[0]
    nn = NearestNeighbors(n_neighbors=5).fit(lg[ci].reshape(-1, 1))
    dist, idx = nn.kneighbors(lg[ti].reshape(-1, 1))
    ok = dist <= caliper
    kept = ok.any(1)
    wc = np.zeros(len(t))
    if kept.any():
        for row, good in zip(idx[kept], ok[kept]):
            sel = ci[row[good]]
            wc[sel] += 1.0 / good.sum()
    matched_t = ti[kept]
    match_ctrl_rate = float((wc[ci] * y[ci]).sum() / wc[ci].sum()) if wc[ci].sum() > 0 else float("nan")
    match_obs = float(y[matched_t].mean()) if len(matched_t) else float("nan")
    match_effect = match_ctrl_rate - match_obs
    sel_rows = np.concatenate([matched_t, ci[wc[ci] > 0]])
    keep = (
        ~np.array(_is_dummy) | ((X.mean(0) >= 0.10) & (X.mean(0) <= 0.90))
        if _is_dummy is not None
        else np.ones(X.shape[1], bool)
    )
    smd_before = _smd(X, t)[keep]
    smd_after = (
        _smd(X[sel_rows], t[sel_rows], wc[ci][wc[ci] > 0])[keep] if len(matched_t) else np.full(keep.sum(), np.nan)
    )
    rr = cf_rate / obs_rate if obs_rate > 0 else float("nan")
    lo, hi = effect - 1.96 * se, effect + 1.96 * se
    rr_lo = (obs_rate + lo) / obs_rate if obs_rate > 0 else float("nan")
    return {"n_treated": n1, "n_control": n0, "treated_rate": round(obs_rate, 4), "counterfactual_rate": round(cf_rate, 4),
            "effect": round(effect, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
            "match_effect": round(match_effect, 4) if np.isfinite(match_effect) else np.nan,
            "matched_treated": int(len(matched_t)), "dropped_by_caliper": int(n1 - len(matched_t)),
            "mean_smd_before": round(float(np.nanmean(smd_before)), 3), "mean_smd_after": round(float(np.nanmean(smd_after)), 3) if len(matched_t) else np.nan,
            "max_smd_before": round(float(np.nanmax(smd_before)), 3), "max_smd_after": round(float(np.nanmax(smd_after)), 3) if len(matched_t) else np.nan,
            "evalue": evalue(rr), "evalue_ci": evalue(rr_lo) if lo > 0 else 1.0}  # fmt: skip


def verdict(r: dict) -> str:
    if r["n_treated"] < MIN_TREATED:
        return "too few orders"
    if not (r["ci_low"] > 0 or r["ci_high"] < 0):
        return "no clear effect"
    me = r.get("match_effect")
    agree = me == me and np.sign(me) == np.sign(r["effect"]) and abs(me - r["effect"]) <= max(0.05, abs(r["effect"]))
    bal = (
        r.get("mean_smd_after") == r.get("mean_smd_after") and r["mean_smd_after"] < 0.10 and r["max_smd_after"] < 0.40
    )
    if r["effect"] > 0:
        return "clear harm" if agree and bal else "harm, check balance/agreement"
    return "repurchase higher (unexpected)"


def causal_effects(cov: pd.DataFrame, themes: list[str], seed: int = 42) -> pd.DataFrame:
    """One row per theme. Controls = feedback that was not negative."""
    ctrl = cov[cov["sentiment"] != "negative"]
    rows = []
    # outcome model for the no-problem world, fitted once on controls (cross-fitted would be stricter; documented)
    for th in themes:
        t_rows = cov[(cov["theme"] == th) & (cov["sentiment"] == "negative")]
        base = {"theme": th, "n_treated": len(t_rows), "n_control": len(ctrl)}
        if len(t_rows) < MIN_TREATED or len(ctrl) < MIN_CONTROL:
            rows.append({**base, "verdict": "too few orders"})
            continue
        d = pd.concat([t_rows, ctrl], ignore_index=True)
        X, names = _design(d)
        is_dummy = [n not in NUMS for n in names]
        t = np.r_[np.ones(len(t_rows)), np.zeros(len(ctrl))].astype(int)
        y = d["y"].to_numpy(float)
        out_model = LogisticRegression(C=1.0, max_iter=500, random_state=seed).fit(X[t == 0], y[t == 0])
        m0 = out_model.predict_proba(X)[:, 1]
        r = estimate_theme(X, y, t, m0, seed, is_dummy)
        rows.append({"theme": th, **r, "verdict": verdict(r)})
    return pd.DataFrame(rows)


def stratified_gap(cov: pd.DataFrame, themes: list[str]) -> pd.Series:
    """The older estimate (three strata, intelligence/risk.py) on the same orders, for comparison."""
    from ..intelligence import risk

    d = cov.drop(columns=["repeat_90d"]).rename(columns={"y": "repeat_90d"}).assign(repeat_90d_eligible=1)
    return pd.Series({th: risk.retention_gap(d, th, boot=50)["gap"] for th in themes})
