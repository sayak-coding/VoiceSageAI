"""Revenue at risk: what does a complaint theme cost, measured from what customers actually did next?

Method (per negative theme T):
  1. Take orders that a feedback row is about and that are old enough for the 90-day repeat outcome to be known.
  2. Treatment = orders whose feedback was assigned theme T. Reference = orders whose feedback was not negative.
  3. gap = reference repeat rate - treatment repeat rate, standardised over region x channel x loyalty-tier strata so the
     two groups are compared like for like (direct standardisation to the treatment group's mix).
  4. 95% interval by bootstrap over both groups.
  5. Revenue at risk (annual run-rate) = orders with theme T per month (last 6 months) x 12 x gap x average order revenue.
Caveats are in the README: it is an association adjusted for three strata, not a randomised effect, and it covers customers
who voice a problem (a lower bound on all affected customers).
"""

from __future__ import annotations

from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..contracts import contract_path

STRATA = ["region", "channel", "loyalty_tier"]
MIN_STRATUM_REF = 10


def _codes(df: pd.DataFrame) -> pd.Series:
    return df[STRATA].astype(str).agg("|".join, axis=1)


def _std_gap(ref_y, ref_s, t_y, t_s, n_strata):
    nr = np.bincount(ref_s, minlength=n_strata)
    sr = np.bincount(ref_s, weights=ref_y, minlength=n_strata)
    nt = np.bincount(t_s, minlength=n_strata)
    st = np.bincount(t_s, weights=t_y, minlength=n_strata)
    glob = ref_y.mean()
    ref_rate = np.where(nr >= MIN_STRATUM_REF, sr / np.maximum(nr, 1), glob)
    mask = nt > 0
    w = nt[mask] / nt.sum()
    return float((w * (ref_rate[mask] - st[mask] / nt[mask])).sum()), float(st.sum() / nt.sum())


def retention_gap(d: pd.DataFrame, theme: str, boot: int = 300, seed: int = 42) -> dict:
    e = d[(d["repeat_90d_eligible"] == 1) & d["order_id"].notna()].copy()
    codes = _codes(e)
    uniq = {c: i for i, c in enumerate(sorted(codes.unique()))}
    e["_s"] = codes.map(uniq).values
    t = e[e["theme"] == theme]
    r = e[e["sentiment"] != "negative"]
    out = {"theme": theme, "n_treated": len(t), "n_reference": len(r)}
    if len(t) < 30 or len(r) < 100:
        return {
            **out,
            "gap": np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "treated_rate": np.nan,
            "reference_rate": np.nan,
        }
    ry, rs = r["repeat_90d"].to_numpy(float), r["_s"].to_numpy()
    ty, ts = t["repeat_90d"].to_numpy(float), t["_s"].to_numpy()
    k = len(uniq)
    gap, trate = _std_gap(ry, rs, ty, ts, k)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(boot):
        i, j = rng.integers(0, len(ry), len(ry)), rng.integers(0, len(ty), len(ty))
        bs.append(_std_gap(ry[i], rs[i], ty[j], ts[j], k)[0])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {**out, "gap": round(gap, 4), "ci_low": round(float(lo), 4), "ci_high": round(float(hi), 4),
            "treated_rate": round(trate, 4), "reference_rate": round(float(ry.mean()), 4)}  # fmt: skip


@lru_cache(maxsize=16)
def _mode_of(path: str, mtime_ns: int) -> str:
    return (yaml.safe_load(Path(path).read_text(encoding="utf-8")).get("intelligence") or {}).get(
        "risk_mode", "retention_gap"
    )


def risk_mode() -> str:
    """'retention_gap' (default) or 'exposure'. A dataset whose customers rarely buy twice (Olist: about 3%) cannot
    show a measurable retention gap, so its source contract asks for 'exposure': the annual revenue of the orders whose
    feedback voiced the theme. Both are stated honestly in the report; the numbers are never mixed."""
    p = contract_path("source_contracts.yaml")
    return _mode_of(str(p), p.stat().st_mtime_ns)


def _rar(monthly: float, aov: float, gap: float, mode: str = "retention_gap") -> float:
    if mode == "exposure":
        return round(monthly * 12 * aov, 0)
    return 0.0 if gap != gap else round(monthly * 12 * max(gap, 0.0) * aov, 0)


def revenue_at_risk(d: pd.DataFrame, themes: list[str], months: int = 6, boot: int = 300, seed: int = 42):
    """Returns (by_theme, by_segment). Annual run-rate in INR."""
    mode = risk_mode()
    end = d["date"].max()
    recent = d[(d["date"] > end - pd.DateOffset(months=months)) & d["order_id"].notna()]
    rows, seg_rows = [], []
    for th in themes:
        g = retention_gap(d, th, boot, seed)
        t = recent[recent["theme"] == th]
        monthly = len(t) / months
        aov = float(t["order_revenue"].mean()) if len(t) else 0.0

        rar = partial(_rar, monthly, aov, mode=mode) if mode == "exposure" else partial(_rar, monthly, aov)

        rows.append({**g, "orders_per_month": round(monthly, 1), "avg_order_revenue": round(aov, 0),
                     "rar_annual": rar(g["gap"]), "rar_low": rar(g["ci_low"]), "rar_high": rar(g["ci_high"]),
                     "risk_basis": mode})  # fmt: skip
        for seg, s in t.groupby("rfm_segment"):
            m = len(s) / months
            seg_rows.append({"theme": th, "segment": seg, "orders_per_month": round(m, 1),
                             "avg_order_revenue": round(float(s["order_revenue"].mean()), 0),
                             "rar_annual": _rar(m, float(s["order_revenue"].mean()), g["gap"], mode)})  # fmt: skip
    seg_cols = [
        "theme",
        "segment",
        "orders_per_month",
        "avg_order_revenue",
        "rar_annual",
    ]  # kept when a small dataset has none
    return pd.DataFrame(rows), pd.DataFrame(seg_rows, columns=seg_cols)
