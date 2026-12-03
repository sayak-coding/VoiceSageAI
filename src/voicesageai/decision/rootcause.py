"""Root-cause drill-down: where is a theme concentrated, and how much of it is that concentration?

For a theme T and a slice value S (a courier, a city, a region, a category, a payment method ... or a pair such as courier x state)
the question is whether S contributes more than its share of T. Counting only voiced feedback:

    lift   = P(S | T) / P(S | all feedback)       how over-represented S is among T
    excess = (observations of T in S) - (expected if S were typical)         how many T rows S "causes" beyond its share
    p      = one-sided hypergeometric test          is the over-representation larger than chance?
All p-values of one theme (single slices and pairs) are corrected together by Benjamini-Hochberg, and a finding must also have
lift >= 1.5 and excess >= 5 so it is big enough to act on. A pair is kept only if it adds something: its lift must beat the lift
of both of its parts by 25% (otherwise the single slice already says it).

"Courier X in the East" is therefore a statement about where complaints are concentrated, not proof that the courier is at fault;
the share of all feedback is the exposure, so a busier courier is not blamed for being busy. The README says the same.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

SQL = """
SELECT e.feedback_id, e.date, e.region, e.channel, e.category, e.sub_category, e.brand, e.loyalty_tier, e.city_tier,
       n.theme, n.sentiment, c.city, c.state, o.payment_method, cr.courier
FROM v_feedback_enriched e
JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id
JOIN dim_customer c ON c.customer_id = e.customer_id
LEFT JOIN fact_orders o ON o.order_id = e.order_id
LEFT JOIN dim_courier cr ON cr.courier_key = o.courier_key
"""
SINGLE = ["region", "state", "city", "channel", "category", "sub_category", "brand", "courier", "payment_method"]
# Operational slices only. Customer attributes (loyalty tier, city tier) describe who complains, not where the fault is, and a
# "None" loyalty tier is mostly feedback that could not be linked to a customer.
PAIR_BASE = ["region", "state", "channel", "category", "courier", "payment_method"]
MIN_ALL, MIN_LIFT, MIN_EXCESS, ALPHA, PAIR_GAIN = 30, 1.5, 5, 0.01, 1.25


def load(wh) -> pd.DataFrame:
    d = wh.query(SQL)
    d["date"] = pd.to_datetime(d["date"])
    for c in SINGLE:
        d[c] = d[c].fillna("Unknown").astype(str)
    return d


def _bh(p: np.ndarray) -> np.ndarray:
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0, 1)
    return out


def _segment_table(d: pd.DataFrame, is_t: pd.Series, dims: list[str]) -> pd.DataFrame:
    """Per slice: theme rows, all rows, and the totals over rows where this dimension is known (unknown values are not a slice)."""
    key = d[dims[0]] if len(dims) == 1 else d[dims[0]] + " + " + d[dims[1]]
    key = key.where(~d[dims].isin(["Unknown", ""]).any(axis=1))
    frame = pd.DataFrame({"k": key, "t": is_t.to_numpy()}).dropna(subset=["k"])
    g = frame.groupby("k")["t"].agg(["sum", "size"])
    g.columns = ["theme_rows", "seg_rows"]
    g = g[g["seg_rows"] >= MIN_ALL].reset_index().rename(columns={"k": "segment"})
    g["dim_theme_total"], g["dim_total"] = int(frame["t"].sum()), len(frame)
    return g.assign(dimension=" x ".join(dims))


def drill(d: pd.DataFrame, theme: str, since=None, until=None, top: int = 8) -> pd.DataFrame:
    """Ranked, significance-tested concentrations of one theme."""
    w = d
    if since is not None:
        w = w[w["date"] >= pd.Timestamp(since)]
    if until is not None:
        w = w[w["date"] <= pd.Timestamp(until)]
    is_t = (w["theme"] == theme) & (w["sentiment"] == "negative")
    n_t, n_all = int(is_t.sum()), len(w)
    if n_t < 20 or n_all < 200:
        return pd.DataFrame()

    def score(t: pd.DataFrame) -> pd.DataFrame:
        t = t.copy()
        k, K = t["theme_rows"].to_numpy(), t["seg_rows"].to_numpy()
        nt, na = t["dim_theme_total"].to_numpy(), t["dim_total"].to_numpy()
        t["expected"] = K * nt / na
        t["p"] = hypergeom.sf(k - 1, na, nt, K)
        t["q_value"] = _bh(
            t["p"].to_numpy()
        )  # corrected within its own family, so the many pairs do not drown the singles
        t["lift"] = (k / nt) / (K / na)
        t["excess"] = k - t["expected"]
        t["rate"], t["base_rate"] = k / K, nt / na
        t["share_of_theme"] = k / nt
        return t

    singles_t = score(
        pd.concat(
            [_segment_table(w, is_t, [c]) for c in SINGLE if len(_segment_table(w, is_t, [c]))], ignore_index=True
        )
    )
    cand = {(r["dimension"], r["segment"]) for _, r in singles_t.iterrows() if r["p"] < 0.05 and r["lift"] > 1.2}
    pair_tabs = [_segment_table(w, is_t, list(pr)) for pr in combinations(PAIR_BASE, 2)]
    pair_tabs = [x for x in pair_tabs if len(x)]
    pairs_t = pd.concat(pair_tabs, ignore_index=True) if pair_tabs else pd.DataFrame(columns=singles_t.columns[:3])
    if len(pairs_t):  # only pairs made of two individually interesting slices (a hierarchical, smaller family of tests)

        def parts_ok(r) -> bool:
            dims, vals = r["dimension"].split(" x "), r["segment"].split(" + ")
            return all((dm, v) in cand for dm, v in zip(dims, vals, strict=False))

        pairs_t = pairs_t[pairs_t.apply(parts_ok, axis=1)]
        pairs_t = score(pairs_t) if len(pairs_t) else pairs_t
    t = pd.concat([singles_t, pairs_t], ignore_index=True) if len(pairs_t) else singles_t
    keep = t[(t["q_value"] < ALPHA) & (t["lift"] >= MIN_LIFT) & (t["excess"] >= MIN_EXCESS)].copy()
    if keep.empty:
        return keep
    singles = t[~t["dimension"].str.contains(" x ")].set_index("segment")["lift"].to_dict()

    def gain_ok(r) -> bool:
        if " x " not in r["dimension"]:
            return True
        parts = r["segment"].split(" + ")
        lifts = [
            singles.get(p, 0.0) for p in parts
        ]  # a part may be a same-named value in another dimension: take the max
        return r["lift"] >= PAIR_GAIN * max(lifts)

    keep = keep[keep.apply(gain_ok, axis=1)].sort_values("excess", ascending=False).head(top)
    keep.insert(0, "theme", theme)
    keep["theme_rows_total"], keep["window_rows"] = n_t, n_all
    cols = ["theme", "dimension", "segment", "theme_rows", "seg_rows", "share_of_theme", "lift", "excess", "rate", "base_rate", "q_value",
            "theme_rows_total", "window_rows"]  # fmt: skip
    out = keep[cols].reset_index(drop=True)
    for c in ("share_of_theme", "lift", "rate", "base_rate"):
        out[c] = out[c].round(3)
    out["excess"] = out["excess"].round(1)
    out["q_value"] = out["q_value"].map(lambda v: float(f"{v:.2e}"))
    return out


def sentence(r: pd.Series) -> str:
    return (f"{r['segment']} ({r['dimension']}): {r['share_of_theme'] * 100:.0f}% of this theme's complaints, "
            f"{r['lift']:.1f}x its share of all feedback; about {r['excess']:.0f} complaints above what it would have if typical.")  # fmt: skip


def run(wh, themes: list[str], months: int = 6) -> pd.DataFrame:
    d = load(wh)
    since = d["date"].max() - pd.DateOffset(months=months)
    parts = [drill(d, th, since=since) for th in themes]
    parts = [p for p in parts if len(p)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def score_against_planted(d: pd.DataFrame, planted: pd.DataFrame, top: int = 8) -> pd.DataFrame:
    """Validation on simulated data: for each planted issue confined to a region, channel, category or sub-category, is that slice
    among the findings for its theme inside the issue's own window? One row per planted attribute (an issue confined to two
    attributes is judged on both)."""
    rows = []
    for _, p in planted.iterrows():
        f = drill(d, p["theme"], since=p["start_date"], until=p["end_date"], top=top)
        for dim in ("region", "channel", "category", "sub_category"):
            val = str(p.get(dim, "ALL"))
            if val in ("ALL", ""):
                continue
            hit = bool(len(f) and ((f["dimension"] == dim) & (f["segment"] == val)).any())
            rows.append({"issue_id": p["issue_id"], "theme": p["theme"], "attribute": dim, "planted": val, "found": hit,
                         "findings": int(len(f))})  # fmt: skip
    return pd.DataFrame(rows)
