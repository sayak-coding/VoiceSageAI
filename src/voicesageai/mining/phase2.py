"""Phase 2 orchestration: KPI layer -> segments -> anomaly scan -> markdown report."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..quality.report import _md
from ..warehouse.engine import Warehouse
from ..warehouse.kpi import build_kpis
from . import eda, segmentation


def run(wh: Warehouse, truth_dir=None) -> dict:
    meta = build_kpis(wh)
    seg, centroids, el = segmentation.build_segments(wh)
    kpi = wh.query("SELECT * FROM kpi_monthly")
    episodes = eda.scan(kpi, meta)
    wh.load("kpi_episodes", episodes)
    res = {"meta": meta, "kpi": kpi, "seg": seg, "centroids": centroids, "elbow": el, "episodes": episodes,
           "recovery": None, "false_alarms": None, "cluster_score": None}  # fmt: skip
    if truth_dir:
        td = Path(truth_dir)
        if (td / "planted_issues.csv").exists():
            planted = pd.read_csv(td / "planted_issues.csv", dtype=str, keep_default_na=False)
            res["recovery"] = eda.score_recovery(episodes, planted)
            res["false_alarms"] = eda.false_alarm_rate(episodes, planted)
        if (td / "customer_truth.csv").exists():
            res["cluster_score"] = segmentation.score_clusters(seg, pd.read_csv(td / "customer_truth.csv"))
    return res


def _fmt(v, unit):
    if pd.isna(v):
        return ""
    return f"{v:,.0f}" if unit == "INR" else f"{v:.1f}"


def render(res: dict) -> str:
    meta, kpi, seg = res["meta"], res["kpi"], res["seg"]
    out = ["# Phase 2: KPI Layer, Segments and Issue Scan", ""]
    ov = kpi[(kpi["dimension"] == "overall") & ~kpi["suppressed"].astype(bool)]
    months = sorted(ov["year_month"].unique())
    last = months[-6:]
    rows = []
    for _, m in meta.iterrows():
        s = ov[ov["kpi"] == m["kpi"]].set_index("year_month")["value"]
        tot = kpi[(kpi["kpi"] == m["kpi"]) & (kpi["dimension"] == "overall")]
        allv = (
            (tot["numerator"].sum() / tot["denominator"].sum() if tot["denominator"].sum() else float("nan"))
            if m["kpi"] != "net_revenue"
            else tot["numerator"].sum()
        )
        if m["unit"] == "percent" or m["kpi"] in ("csat", "nps_proxy", "repeat_purchase_90d", "reopen_rate"):
            allv *= 100
        rows.append({"kpi": m["label"], "unit": m["unit"], "better": m["good_direction"], "all_time": _fmt(allv, m["unit"]),
                     **{mo: _fmt(s.get(mo), m["unit"]) for mo in last}})  # fmt: skip
    out += ["## 1. Headline KPIs (all time and last six months)", "", _md(pd.DataFrame(rows)), ""]
    out += ["## 2. Where the KPIs differ (all-time, by dimension)", ""]
    for k, dim in (("on_time_delivery", "region"), ("return_rate", "courier"), ("avg_rating", "category"),
                   ("avg_resolution_hours", "issue_category"), ("csat", "region")):  # fmt: skip
        d = (
            kpi[(kpi["kpi"] == k) & (kpi["dimension"] == dim)]
            .groupby("member")[["numerator", "denominator", "n"]]
            .sum()
        )
        d["value"] = (
            d["numerator"] / d["denominator"] * (100 if k in ("on_time_delivery", "return_rate", "csat") else 1)
        ).round(2)
        out += [f"**{k} by {dim}**", "", _md(d[["value", "n"]].reset_index().sort_values("value")), ""]
    out += ["## 3. Customer segments", "", "**RFM segments** (recency, frequency, monetary quintiles):", "",
            _md(segmentation.summarise(seg, "rfm_segment")), "",
            "**Behavioural clusters** (k-means on order frequency, basket size, discount use, returns, category mix):", "",
            _md(segmentation.summarise(seg, "cluster_label")), "",
            "Elbow (inertia by k):", "", _md(res["elbow"]), ""]  # fmt: skip
    cs = res["cluster_score"]
    if cs:
        out += [f"Recovery of the hidden customer archetypes ({cs['n']:,} customers): adjusted Rand index "
                f"**{cs['adjusted_rand']}**, purity **{cs['purity']}**. Share of each archetype found in its single best cluster:", "",
                _md(cs["per_archetype"].reset_index()), ""]  # fmt: skip
    ep = res["episodes"]
    out += ["## 4. Issue scan: months where a KPI was unusually bad for its own history", "",
            f"{len(ep)} episodes found (robust z >= 3 against the series' own median).", "",
            _md(ep.sort_values("peak_z", ascending=False).head(25)), ""]  # fmt: skip
    if res["recovery"] is not None:
        r = res["recovery"]
        found = r[r["found"] == True]  # noqa: E712
        tested = r[r["found"].notna()]
        fa = res["false_alarms"]
        out += ["### Scored against the planted issues", "",
                f"Recovered **{len(found)} of {len(tested)}** planted issues that have a single-dimension signature. "
                f"{fa['explained']} of {fa['episodes']} episodes overlap in time a planted issue known to disturb that KPI "
                f"(any slice); {fa['unexplained']} are unexplained candidates for investigation, "
                "or noise.", "", _md(r.fillna("")), ""]  # fmt: skip
    return "\n".join(out)
