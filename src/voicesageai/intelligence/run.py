"""Phase 4 orchestration: join -> revenue at risk -> priority -> emerging-issue scan -> recommendations -> report."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from ..contracts import contract_path, load_contracts
from ..quality.report import _md
from ..warehouse.engine import Warehouse
from . import emerging, join, priority, recommend, risk


def taxonomy() -> dict:
    return yaml.safe_load((contract_path("theme_taxonomy.yaml")).read_text(encoding="utf-8"))["themes"]


def negative_themes(tx: dict) -> list[str]:
    return [k for k, v in tx.items() if v["polarity"] == "negative" and k != "other_negative"]


def run(wh: Warehouse, truth_dir=None) -> dict:
    tx, d = taxonomy(), None
    d = join.load_frame(wh)
    themes = negative_themes(tx)
    by_theme, by_seg = risk.revenue_at_risk(d, themes)
    prio = priority.priority_scores(d, by_theme, tx)
    alerts = emerging.scan(d, themes)
    recs = recommend.recommend(d, prio, by_theme, alerts)
    for name, df in (("revenue_at_risk", by_theme), ("revenue_at_risk_segment", by_seg), ("priority_scores", prio),
                     ("emerging_alerts", alerts), ("recommendations", recs)):  # fmt: skip
        wh.load(name, df)
    res = {"frame_rows": len(d), "risk": by_theme, "risk_seg": by_seg, "priority": prio, "alerts": alerts, "recs": recs,
           "detection": None, "gap_vs_penalty": None, "end_date": d["date"].max().date().isoformat()}  # fmt: skip
    td = Path(truth_dir) if truth_dir else None
    if td and (td / "planted_issues.csv").exists():
        planted = pd.read_csv(td / "planted_issues.csv", dtype=str, keep_default_na=False)
        res["detection"] = emerging.score_alerts(alerts, planted)
    # Validation of the risk model: the generator's penalty is the true strength of each problem. A good measurement of the
    # retention gap should rank themes similarly (Spearman), even though the gap is measured from behaviour only.
    if not (td and (td / "planted_issues.csv").exists()):  # only the simulator knows the true penalties
        return res
    pen = pd.Series({t: tx[t]["penalty"] for t in themes}, name="penalty")
    g = by_theme.set_index("theme")["gap"].reindex(themes)
    ok = g.notna()
    res["gap_vs_penalty"] = round(float(g[ok].corr(pen[ok], method="spearman")), 3) if ok.sum() > 3 else None
    return res


def render(res: dict) -> str:
    out = ["# Phase 4: Integrated Customer Intelligence", "",
           f"Built from {res['frame_rows']:,} feedback rows joined to customer, order and NLP output; data to {res['end_date']}.", ""]  # fmt: skip
    p = res["priority"].copy()
    cur = load_contracts().get("currency", "INR")
    exposure = risk.risk_mode() == "exposure"
    noun = "revenue exposed" if exposure else "revenue at risk"
    out += ["## 1. Priority list", "",
            f"Priority score = {noun} x negative rate x fixability/3, scaled so the top theme is 100.", "",
            _md(p[["rank", "label", "issue_category", "priority_score", "rar_annual", "prevalence_90d", "momentum", "fixability"]]), ""]  # fmt: skip
    r = res["risk"].copy()
    basis = (
        f"Revenue exposed = the annual run-rate value of the orders whose feedback voiced the theme (last 6 months x 12). "
        f"This dataset's customers rarely buy twice, so a retention gap cannot be measured reliably; the gap columns are shown "
        f"for transparency only and are not used. Currency {cur}."
        if exposure
        else "Retention gap = how much less likely a customer is to buy again within 90 days after voicing the theme, versus customers "
        "whose feedback was not negative, standardised over region, channel and loyalty tier. Interval: bootstrap, 95%."
    )
    out += [f"## 2. {'Revenue exposed' if exposure else 'Revenue at risk'} (annual run-rate, {cur})", "", basis, "",
            _md(r[["theme", "n_treated", "treated_rate", "reference_rate", "gap", "ci_low", "ci_high", "orders_per_month", "rar_annual", "rar_low", "rar_high"]]), ""]  # fmt: skip
    if res["gap_vs_penalty"] is not None:
        out += [
            f"Validation: the measured gap ranks the 17 themes like the generator's true penalty does (Spearman {res['gap_vs_penalty']}).",
            "",
        ]
    seg = res["risk_seg"]
    if len(seg):
        piv = seg.pivot_table(index="segment", values="rar_annual", aggfunc="sum").sort_values(
            "rar_annual", ascending=False
        )
        out += ["Revenue at risk by RFM segment (all themes):", "", _md(piv.reset_index()), ""]
    out += ["## 3. Emerging issues (Poisson surge alerts)", ""]
    det = res["detection"]
    if det:
        out += [f"Against the planted issues: **{det['detected']}/{det['testable']}** non-chronic issues alerted, median lag "
                f"**{det['median_lag_days']} days** from the true start. {det['alerts']} alerts in total, {det['false_alarms']} matching no planted "
                f"issue ({det['false_alarms_per_series_year']} per theme-slice-year over {det['n_series']} series).", "",
                _md(det["table"].assign(lag_days=det["table"]["lag_days"].astype("Int64"))), ""]  # fmt: skip
    a = res["alerts"]
    a = a.assign(min_p=a["min_p"].map(lambda v: f"{v:.1e}"))
    out += ["Most recent alerts (urgent flag in section 4 needs at least 8 events in the window):", "", _md(a.sort_values("alert_date", ascending=False).head(15)[["theme", "dimension", "member", "first_hot_week", "alert_date", "observed", "expected", "window", "min_p"]]), ""]  # fmt: skip
    out += ["## 4. Recommendations", ""]
    for _, x in res["recs"].iterrows():
        out += [f"### {x['rank']}. {x['label']}" + (" (URGENT: active alert)" if x["urgent"] else ""), "",
                f"- **Owner:** {x['owner']}", f"- **Action:** {x['action']}", f"- **Watch:** {x['success_metric']}",
                (f"- **Evidence:** priority {x['priority_score']}; revenue exposed {cur} {x['rar_annual']:,.0f} a year; "
                 if exposure else
                 f"- **Evidence:** priority {x['priority_score']}; revenue at risk {cur} {x['rar_annual']:,.0f} a year "
                 f"(range {x['rar_low']:,.0f} to {x['rar_high']:,.0f}); {x['retention_gap_pts']} points lower 90-day repurchase; ")
                + f"{x['prevalence_90d_pct']}% of recent feedback; momentum {x['momentum']}x"
                + (f"; hotspot {x['hotspot']}" if x["hotspot"] else ""),
                ] + ([f"- **Active alert:** {x['active_alert']}"] if x["active_alert"] else []) + [
                "- **Customers say:**"] + [f"  - {v}" for v in x["verbatims"].split(" || ")] + [""]  # fmt: skip
    return "\n".join(out)
