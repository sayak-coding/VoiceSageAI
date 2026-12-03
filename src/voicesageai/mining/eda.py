"""Exploratory analytics on the KPI layer: driver tables and a robust change-point scan.

The scan looks at every (KPI, dimension, member) monthly series, compares each month with the series' own
median (robust z-score using the median absolute deviation) and reports runs of consecutive months that are
unusually *bad* for that KPI. It needs no labels. `score_recovery` then checks it against the planted issues.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Where each planted operational issue should show up in a single-dimension KPI series.
# (Issues that only exist in a combination, e.g. Grocery AND South, are diluted in single dimensions.)
EXPECTED = {
    "P01": [("on_time_delivery", "region", "East")],
    "P02": [("avg_resolution_hours", "issue_category", "Refund/Return"), ("avg_resolution_hours", "overall", "All")],
    "P03": [("avg_rating", "category", "Electronics")],
    "P04": [("avg_rating", "channel", "App")],
    "P06": [("avg_rating", "channel", "Website")],
    "P07": [("avg_rating", "category", "Grocery")],
    "P08": [("avg_resolution_hours", "region", "Central"), ("csat", "region", "Central")],
    "P09": [("avg_rating", "channel", "Marketplace")],
    "P10": [("avg_rating", "category", "Home & Kitchen")],
}
# KPIs an issue is expected to disturb in ANY slice (knock-on effects). Used only to judge which episodes are
# explained; e.g. a slow-refund policy lengthens resolution time for every channel and region, not just refunds.
KNOCK_ON = {
    "P01": ["on_time_delivery", "avg_rating", "nps_proxy"],
    "P02": ["avg_resolution_hours", "csat", "reopen_rate"],
    "P03": ["avg_rating", "nps_proxy", "return_rate"],
    "P04": ["avg_rating", "nps_proxy"],
    "P06": ["avg_rating", "nps_proxy"],
    "P07": ["avg_rating", "nps_proxy", "return_rate"],
    "P08": ["avg_resolution_hours", "csat", "reopen_rate"],
    "P09": ["avg_rating", "nps_proxy"],
    "P10": ["avg_rating", "nps_proxy", "return_rate"],
}


def scan(kpi: pd.DataFrame, meta: pd.DataFrame, z_cut: float = 3.0, min_months: int = 2) -> pd.DataFrame:
    """Episodes of bad-direction anomalies lasting at least `min_months` (one-month blips are noise by design)."""
    good = dict(zip(meta["kpi"], meta["good_direction"], strict=True))
    rows = []
    for (k, dim, mem), g in kpi[(~kpi["suppressed"].astype(bool)) & (kpi["kpi"] != "net_revenue")].groupby(
        ["kpi", "dimension", "member"]
    ):
        g = g.sort_values("year_month")
        if len(g) < 8:
            continue
        v = g["value"].to_numpy(float)
        med = np.median(v)
        mad = np.median(np.abs(v - med)) * 1.4826
        mad = max(mad, 0.02 * abs(med), 1e-9)
        z = (v - med) / mad
        bad = z >= z_cut if good[k] == "down" else z <= -z_cut
        months = g["year_month"].tolist()
        i = 0
        while i < len(v):
            if bad[i]:
                j = i
                while j + 1 < len(v) and bad[j + 1]:
                    j += 1
                if j - i + 1 >= min_months:
                    rows.append(
                        dict(
                            kpi=k,
                            dimension=dim,
                            member=mem,
                            start=months[i],
                            end=months[j],
                            months=j - i + 1,
                            baseline=round(med, 2),
                            worst=round(float(v[i : j + 1][np.argmax(np.abs(z[i : j + 1]))]), 2),
                            peak_z=round(float(np.abs(z[i : j + 1]).max()), 1),
                        )  # fmt: skip
                    )
                i = j + 1
            else:
                i += 1
    return pd.DataFrame(
        rows, columns=["kpi", "dimension", "member", "start", "end", "months", "baseline", "worst", "peak_z"]
    )


def score_recovery(episodes: pd.DataFrame, planted: pd.DataFrame) -> pd.DataFrame:
    """For each planted issue with an expected single-dimension signature: was an overlapping episode found?"""
    out = []
    for _, p in planted.iterrows():
        exp = EXPECTED.get(p["issue_id"])
        if not exp:
            out.append(dict(issue=p["issue_id"], theme=p["theme"], window=f"{p['start_date'][:7]}..{p['end_date'][:7]}",
                            expected="chronic / combination only", found=None, episode=""))  # fmt: skip
            continue
        s, e = p["start_date"][:7], p["end_date"][:7]
        hit = episodes[
            episodes.apply(lambda r, exp=exp: any((r.kpi, r.dimension, r.member) == x for x in exp), axis=1)
            & (episodes["start"] <= e)
            & (episodes["end"] >= s)
        ]
        out.append(
            dict(
                issue=p["issue_id"],
                theme=p["theme"],
                window=f"{s}..{e}",
                expected="; ".join(f"{a}/{c}={d}" for a, _, d, c in [(x[0], 0, x[2], x[1]) for x in exp]),
                found=bool(len(hit)),
                episode=(
                    f"{hit.iloc[0].kpi} {hit.iloc[0].start}..{hit.iloc[0].end} (z={hit.iloc[0].peak_z})"
                    if len(hit)
                    else ""
                ),
            )  # fmt: skip
        )
    return pd.DataFrame(out)


def false_alarm_rate(episodes: pd.DataFrame, planted: pd.DataFrame) -> dict:
    """Episodes that overlap, in time, a planted issue known to disturb that KPI (any slice) count as explained."""
    explained = 0
    for _, r in episodes.iterrows():
        for _, p in planted.iterrows():
            if (
                r.kpi in KNOCK_ON.get(p["issue_id"], [])
                and r.start <= p["end_date"][:7]
                and r.end >= p["start_date"][:7]
            ):
                explained += 1
                break
    n = len(episodes)
    return {"episodes": n, "explained": explained, "unexplained": n - explained}
