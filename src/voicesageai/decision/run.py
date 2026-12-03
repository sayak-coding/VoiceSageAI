"""Decision-logic step of the pipeline: causal effects, volume forecasts, root causes (and quote embeddings when the transformer
is active). Reads the warehouse tables the earlier steps built, writes four tables and a report. Never blocks a run: each part
is independent and a failure in one is recorded, not raised."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..intelligence import risk
from ..intelligence.run import negative_themes, taxonomy
from ..quality.report import _md
from . import causal, forecast, quotes, rootcause

ROOT_COLS = ["theme", "dimension", "segment", "theme_rows", "seg_rows", "share_of_theme", "lift", "excess", "rate", "base_rate", "q_value",
             "theme_rows_total", "window_rows"]  # fmt: skip


def run(wh, truth_dir=None, proc: Path | None = None) -> dict:
    tx = taxonomy()
    themes = negative_themes(tx)
    mode = risk.risk_mode()
    res: dict = {"mode": mode, "notes": [], "causal": None, "forecast": None, "forecast_series": None, "roots": None,
                 "validation": {}}  # fmt: skip
    td = Path(truth_dir) if truth_dir else None
    planted = (
        pd.read_csv(td / "planted_issues.csv", dtype=str, keep_default_na=False)
        if td and (td / "planted_issues.csv").exists()
        else None
    )
    rar = wh.query("SELECT theme, orders_per_month, avg_order_revenue FROM revenue_at_risk")

    # 1. causal effects
    try:
        if mode == "exposure":
            ce = pd.DataFrame({"theme": themes, "verdict": "not measurable: customers rarely buy twice"})
            res["notes"].append(
                "Causal repurchase effects skipped: this dataset's customers rarely buy twice (risk mode 'exposure')."
            )
        else:
            cov = causal.load_covariates(wh)
            ce = causal.causal_effects(cov, themes)
            ce["stratified_gap"] = causal.stratified_gap(cov, themes).reindex(ce["theme"]).to_numpy()
            ce = ce.merge(rar, on="theme", how="left")
            for col, src in (("rar_causal", "effect"), ("rar_causal_low", "ci_low"), ("rar_causal_high", "ci_high")):
                ce[col] = (ce["orders_per_month"] * 12 * ce[src].clip(lower=0) * ce["avg_order_revenue"]).round(0)
            if planted is not None:
                pen = pd.Series({t: tx[t]["penalty"] for t in themes})
                ok = ce["effect"].notna()
                if ok.sum() > 3:
                    res["validation"]["causal_vs_penalty_spearman"] = round(
                        float(ce.loc[ok, "effect"].corr(ce.loc[ok, "theme"].map(pen), method="spearman")), 3
                    )
                    res["validation"]["stratified_vs_penalty_spearman"] = round(float(ce.loc[ok, "stratified_gap"].corr(ce.loc[ok, "theme"].map(pen), method="spearman")), 3)  # fmt: skip
        res["causal"] = ce
        wh.load("causal_effects", ce)
    except Exception as err:  # noqa: BLE001
        res["notes"].append(f"causal effects failed: {type(err).__name__}: {err}")

    # 2. forecast
    try:
        fs, series = forecast.run(wh, themes)
        res["forecast"], res["forecast_series"] = fs, series
        wh.load("theme_forecast", fs)
        wh.load("theme_forecast_series", series)
    except Exception as err:  # noqa: BLE001
        res["notes"].append(f"forecast failed: {type(err).__name__}: {err}")

    # 3. root causes
    try:
        d = rootcause.load(wh)
        roots = rootcause.run(wh, themes)
        res["roots"] = roots
        wh.load("root_causes", roots if len(roots) else pd.DataFrame(columns=ROOT_COLS))
        if planted is not None:
            sc = rootcause.score_against_planted(d, planted)
            if len(sc):
                res["validation"]["rootcause_recall"] = {
                    "found": int(sc["found"].sum()),
                    "of": int(len(sc)),
                    "table": sc,
                }
    except Exception as err:  # noqa: BLE001
        res["notes"].append(f"root causes failed: {type(err).__name__}: {err}")

    # 4. quote embeddings (only when the transformer text model is active; the word index needs nothing stored)
    try:
        from ..nlp import embed
        from ..nlp import run as nlp_run

        mode_nlp, name = embed.configured_mode()
        if proc is not None and mode_nlp == "transformer" and not nlp_run.FALLBACK_REASON:
            path = quotes.save_embeddings(quotes.load_corpus(wh), embed.shared_encoder(name), name, proc)
            res["notes"].append(f"quote embeddings stored: {path.name}")
    except Exception as err:  # noqa: BLE001
        res["notes"].append(f"quote embeddings skipped: {type(err).__name__}: {str(err)[:120]}")
    return res


def render(res: dict) -> str:
    out = ["# Decision logic: causal effects, forecasts and root causes", ""]
    for n in res["notes"]:
        out += [f"- {n}"]
    ce = res["causal"]
    out += ["", "## 1. Causal effect of each complaint theme on repurchase", ""]
    if ce is not None and "effect" in ce:
        out += ["Effect = repurchase rate the same customers would have had without the problem, minus the rate they had (matched on pre-order history, "
                "doubly robust; 95% interval). The old stratified gap is shown for comparison.", "",
                _md(ce[["theme", "n_treated", "treated_rate", "counterfactual_rate", "effect", "ci_low", "ci_high", "match_effect", "stratified_gap", "mean_smd_after", "evalue", "verdict"]]), ""]  # fmt: skip
        v = res["validation"]
        if "causal_vs_penalty_spearman" in v:
            out += [
                f"Validation against the generator's true penalties (rank correlation): causal effect {v['causal_vs_penalty_spearman']}, "
                f"stratified gap {v['stratified_vs_penalty_spearman']}.",
                "",
            ]
    elif ce is not None:
        out += [
            "Not measurable for this dataset (customers rarely buy twice). The what-if simulator reports revenue exposure instead.",
            "",
        ]
    fs = res["forecast"]
    out += ["## 2. Volume forecast (next 4 weeks)", ""]
    if fs is not None and len(fs):
        cols = [
            c
            for c in [
                "theme",
                "baseline_12w",
                "recent_4w_avg",
                "forecast_next4_avg",
                "forecast_high_next4_avg",
                "change_pct",
                "trend",
                "warning",
                "skill",
                "coverage_80",
            ]
            if c in fs
        ]
        out += ["`skill` is the backtest improvement over the naive forecast (positive = better); `coverage_80` is how often the 80% range held out of sample.", "",
                _md(fs[cols]), ""]  # fmt: skip
    roots = res["roots"]
    out += ["## 3. Root causes", ""]
    if roots is not None and len(roots):
        for th, g in roots.groupby("theme", sort=False):
            out += [f"### {th}", ""] + [f"- {rootcause.sentence(r)}" for _, r in g.head(4).iterrows()] + [""]
    else:
        out += ["No slice stands out beyond chance for any theme in the last 6 months.", ""]
    rr = res["validation"].get("rootcause_recall")
    if rr:
        out += [
            f"Validation on the planted issues: the planted region, channel or category was among the findings for **{rr['found']} of {rr['of']}** "
            "attributes (misses are issues with very few complaints in their window).",
            "",
        ]
    return "\n".join(out)
