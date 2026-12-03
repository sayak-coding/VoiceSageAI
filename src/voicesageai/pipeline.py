"""One-command Phase 1b pipeline: landing -> load -> clean -> quality gate -> warehouse -> tests -> report.

python -m voicesageai.pipeline --raw data/raw --out data --truth data/ground_truth
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .contracts import load_contracts
from .ingestion import land, load_run, verify
from .mining import phase2
from .quality import report
from .quality.cleaner import Cleaner
from .quality.contract_check import check_all, pass_rate
from .quality.evaluate import evaluate
from .quality.policy import clean_contract, load_policy
from .warehouse import build, decision_tests, duckdb_available, intelligence_tests, kpi_tests, nlp_tests, run_tests


def _monitor(wh, result, tests, p3, run_id, proc, monitor_history, out) -> dict:
    from .intelligence.join import load_frame
    from .ops import monitor

    facts = {"orders": "fact_orders", "tickets": "fact_tickets", "feedback": "fact_feedback"}
    max_dates = {
        k: wh.scalar(f"SELECT MAX(d.date) FROM {f} x JOIN dim_date d ON d.date_key = x.date_key")
        for k, f in facts.items()
    }
    partial = {
        "clean_rows": {t: len(d) for t, d in result.tables.items()},
        "input_rows": result.input_rows,
        "quarantined_rows": {t: len(d) for t, d in result.quarantine.items()},
        "warehouse_tests_passed": int(tests["passed"].sum()),
        "warehouse_tests_total": int(len(tests)),
        "nlp": None if p3 is None else {"challenge_sentiment_accuracy": p3["challenge"]["sentiment_accuracy"] if p3["challenge"] else None},
    }  # fmt: skip
    history = Path(monitor_history) if monitor_history else out / "monitoring" / "history.jsonl"
    mon = monitor.assess(
        run_id,
        partial,
        load_frame(wh) if p3 is not None else None,
        max_dates,
        p3["vocab"] if p3 is not None else None,
        history,
    )
    (proc / "monitoring.json").write_text(json.dumps(mon, indent=2, default=str), encoding="utf-8")
    (proc / "monitoring_report.md").write_text(monitor.render(mon), encoding="utf-8")
    return mon


def run(
    raw_dir,
    out_dir="data",
    truth_dir=None,
    engine="auto",
    run_id=None,
    strict=True,
    annotations=None,
    monitor_history=None,
) -> dict:
    raw_dir, out = Path(raw_dir), Path(out_dir)
    c, policy = load_contracts(), load_policy()
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # 1. landing: immutable, checksummed copy of the feed
    run_dir = land(raw_dir, out / "landing", run_id, c)
    manifest = verify(run_dir)
    raw = load_run(run_dir, c)

    # 2. clean
    result = Cleaner(raw, c, policy).run()

    # 3. quality gate: the clean layer must satisfy the (documented) clean contract
    cc = clean_contract(c, policy)
    viol_raw = check_all(raw, c)
    viol_clean = check_all(result.tables, cc)
    pass_rates = {
        "table": list(raw),
        "raw": [pass_rate(raw, viol_raw)[t] for t in raw],
        "clean": [pass_rate(result.tables, viol_clean)[t] for t in raw],
    }

    # 4. persist clean / quarantine / audit
    proc, quar = out / "processed" / f"run_{run_id}", out / "quarantine" / f"run_{run_id}"
    (proc / "clean").mkdir(parents=True, exist_ok=True)
    quar.mkdir(parents=True, exist_ok=True)
    for t, df in result.tables.items():
        df.to_csv(proc / "clean" / f"{t}.csv", index=False, encoding="utf-8")
    for t, df in result.quarantine.items():
        df.to_csv(quar / f"{t}.csv", index=False, encoding="utf-8")
    result.audit.to_csv(proc / "audit_trail.csv", index=False, encoding="utf-8")
    (out / "processed" / "LATEST").write_text(run_id, encoding="utf-8")

    # 5. optional scoring against the generator's answer key
    evaluation = None
    if truth_dir and (Path(truth_dir) / "injected_defects.csv").exists():
        defects = pd.read_csv(
            Path(truth_dir) / "injected_defects.csv", dtype=str, keep_default_na=False, na_values=[""]
        )
        evaluation = evaluate(result, raw, defects, c)

    # 6. warehouse + SQL data tests
    resolved = engine if engine != "auto" else ("duckdb" if duckdb_available() else "sqlite")
    wh = build(result.tables, out / ("warehouse.duckdb" if resolved == "duckdb" else "warehouse.sqlite"), resolved, c)
    tests = run_tests(wh, result.tables)

    # 7. Phase 3: NLP engine (needs scikit-learn and an annotation file; skipped gracefully otherwise)
    p3, nlp_note = None, None
    ann_path = Path(annotations) if annotations else out / "annotations" / "annotations.csv"
    if not ann_path.exists():
        nlp_note = f"skipped: no annotation file at {ann_path} (run python -m voicesageai.nlp.annotate first)"
    else:
        try:
            from .nlp import run as nlp_run
        except ImportError:
            nlp_note = "skipped: scikit-learn is not installed (pip install -r requirements.txt)"
        else:
            p3 = nlp_run.run(wh, result.tables["feedback"], pd.read_csv(ann_path), truth_dir, proc)
            (proc / "nlp_report.md").write_text(nlp_run.render(p3), encoding="utf-8")
            p3["pred"].to_csv(proc / "feedback_nlp.csv", index=False, encoding="utf-8")
            wh.query("SELECT * FROM theme_monthly").to_csv(proc / "theme_monthly.csv", index=False)

    # 8. Phase 2: KPI semantic layer (incl. NLP-dependent KPIs when available), segments, issue scan
    p2 = phase2.run(wh, truth_dir)
    tests = pd.concat([tests, kpi_tests(wh)] + ([nlp_tests(wh)] if p3 else []), ignore_index=True)
    p2["kpi"].to_csv(proc / "kpi_monthly.csv", index=False)
    p2["seg"].drop(columns=["gross", "discount", "returns", "last_date_key", "first_date_key"], errors="ignore").to_csv(
        proc / "customer_segments.csv", index=False
    )
    p2["episodes"].to_csv(proc / "kpi_episodes.csv", index=False)
    (proc / "eda_report.md").write_text(phase2.render(p2), encoding="utf-8")
    # 9. Phase 4: integrated intelligence (needs the NLP tables)
    p4 = None
    if p3 is not None:
        from .intelligence import run as intel_run

        p4 = intel_run.run(wh, truth_dir)
        tests = pd.concat([tests, intelligence_tests(wh)], ignore_index=True)
        for name, key in (
            ("revenue_at_risk", "risk"),
            ("priority_scores", "priority"),
            ("emerging_alerts", "alerts"),
            ("recommendations", "recs"),
        ):
            p4[key].to_csv(proc / f"{name}.csv", index=False, encoding="utf-8")
        (proc / "intelligence_report.md").write_text(intel_run.render(p4), encoding="utf-8")
    # 9b. Decision logic: causal effects, forecasts, root causes (needs the intelligence tables)
    p5 = None
    if p4 is not None:
        from .decision import run as decision_run

        p5 = decision_run.run(wh, truth_dir, proc)
        if {"causal_effects", "theme_forecast_series", "root_causes"} <= set(wh.tables()):
            tests = pd.concat([tests, decision_tests(wh)], ignore_index=True)
        (proc / "decision_report.md").write_text(decision_run.render(p5), encoding="utf-8")
        for name, key in (
            ("causal_effects", "causal"),
            ("theme_forecast", "forecast"),
            ("theme_forecast_series", "forecast_series"),
            ("root_causes", "roots"),
        ):
            if p5[key] is not None:
                p5[key].to_csv(proc / f"{name}.csv", index=False, encoding="utf-8")
    # 10. Phase 6: monitoring (freshness, volume, quality, drift); never blocks the run, but its status is reported
    mon = _monitor(wh, result, tests, p3, run_id, proc, monitor_history, out)
    rows = [
        {"table": t, "rows": int(wh.scalar(f"SELECT COUNT(*) FROM {t}"))}
        for t in wh.tables()
        if t.startswith(("dim_", "fact_"))
    ]
    engine_used = wh.engine
    wh.close()

    summary = {
        "run_id": run_id,
        "engine": engine_used,
        "landed_at_utc": manifest["landed_at_utc"],
        "input_rows": result.input_rows,
        "clean_rows": {t: len(d) for t, d in result.tables.items()},
        "quarantined_rows": {t: len(d) for t, d in result.quarantine.items()},
        "pass_rates": pass_rates,
        "clean_contract_violations": int(len(viol_clean)),
        "warehouse_tests_passed": int(tests["passed"].sum()),
        "warehouse_tests_total": int(len(tests)),
        "warehouse_rows": rows,
        "kpi_cells": int(len(p2["kpi"])),
        "customers_segmented": int(len(p2["seg"])),
        "episodes": int(len(p2["episodes"])),
        "issues_recovered": None if p2["recovery"] is None else int((p2["recovery"]["found"] == True).sum()),  # noqa: E712
        "issues_testable": None if p2["recovery"] is None else int(p2["recovery"]["found"].notna().sum()),
        "archetype_recovery": None if not p2["cluster_score"] else p2["cluster_score"]["per_archetype"].to_dict(),
        "cluster_ari": None if not p2["cluster_score"] else p2["cluster_score"]["adjusted_rand"],
        "nlp": nlp_note
        if p3 is None
        else {
            "n_train": p3["meta"]["n_train"],
            "heldout_sentiment_macro_f1": p3["heldout"]["sentiment"]["macro_f1"] if p3["heldout"] else None,
            "heldout_theme_accuracy": p3["heldout"]["theme"]["accuracy"] if p3["heldout"] else None,
            "challenge_sentiment_accuracy": p3["challenge"]["sentiment_accuracy"] if p3["challenge"] else None,
            "topics_recovered": p3["topics"]["recovery"]["recovered"] if p3["topics"] else None,
            "topics_of": p3["topics"]["recovery"]["total"] if p3["topics"] else None,
        },
        "intelligence": "skipped: needs the Phase 3 NLP step"
        if p4 is None
        else {
            "top_priority": p4["priority"].iloc[0]["label"],
            "revenue_at_risk_total": float(p4["risk"]["rar_annual"].sum()),
            "alerts": int(len(p4["alerts"])),
            "gap_vs_penalty_spearman": p4["gap_vs_penalty"],
            "alerted": None if not p4["detection"] else p4["detection"]["detected"],
            "alert_testable": None if not p4["detection"] else p4["detection"]["testable"],
            "median_lag_days": None if not p4["detection"] else p4["detection"]["median_lag_days"],
            "false_alarms": None if not p4["detection"] else p4["detection"]["false_alarms"],
        },
        "monitoring": mon["status"],
        "pii_leaks": evaluation["pii_leaks"] if evaluation else None,
        "micro_recall": evaluation["micro_recall"] if evaluation else None,
        "false_positive_rows": evaluation["false_positive_rows"] if evaluation else None,
    }
    (proc / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (proc / "dq_report.md").write_text(report.render(summary, result, evaluation, tests), encoding="utf-8")

    if strict:
        problems = []
        if not result.reconciliation()["balanced"].all():
            problems.append("row reconciliation failed")
        if summary["clean_contract_violations"]:
            problems.append(f"{summary['clean_contract_violations']} contract violations remain in the clean layer")
        if summary["warehouse_tests_passed"] != summary["warehouse_tests_total"]:
            problems.append("warehouse data tests failed")
        if summary["pii_leaks"]:
            problems.append("personal data left in clean text")
        if problems:
            raise RuntimeError("; ".join(problems))
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="VoiceSageAI Phase 1b pipeline")
    ap.add_argument("--raw", default="data/raw", help="folder with the 7 raw CSV files")
    ap.add_argument("--out", default="data", help="output root (landing/, processed/, quarantine/, warehouse.duckdb)")
    ap.add_argument("--truth", default=None, help="folder with injected_defects.csv to score the cleaning (optional)")
    ap.add_argument("--engine", default="auto", choices=["auto", "duckdb", "sqlite"])
    ap.add_argument("--run-id", default=None)
    ap.add_argument(
        "--monitor-history",
        default=None,
        help="shared history file for monitoring (default: <out>/monitoring/history.jsonl)",
    )
    ap.add_argument("--annotations", default=None, help="annotation CSV (default: <out>/annotations/annotations.csv)")
    ap.add_argument(
        "--nlp-model",
        choices=["tfidf", "transformer"],
        default=None,
        help="text model: transformer (default; TF-IDF takes over wherever it fails) or tfidf only",
    )
    ap.add_argument("--nlp-encoder", default=None, help="transformer name (default intfloat/multilingual-e5-small)")
    a = ap.parse_args(argv)
    from .nlp.embed import set_mode_from_cli

    set_mode_from_cli(a.nlp_model, a.nlp_encoder)
    s = run(a.raw, a.out, a.truth, a.engine, a.run_id, annotations=a.annotations, monitor_history=a.monitor_history)
    print(f"run {s['run_id']} | engine={s['engine']}")
    for t in s["input_rows"]:
        i, c, q = s["input_rows"][t], s["clean_rows"][t], s["quarantined_rows"][t]
        print(f"  {t:<16} in={i:>7,} clean={c:>7,} quarantined={q:>6,}")
    print(f"  clean-contract violations: {s['clean_contract_violations']}")
    print(f"  warehouse tests: {s['warehouse_tests_passed']}/{s['warehouse_tests_total']} passed")
    if s["micro_recall"] is not None:
        print(
            f"  vs answer key: recall={s['micro_recall']:.2%} "
            f"false-positive rows={s['false_positive_rows']} pii leaks={s['pii_leaks']}"
        )
    print(
        f"  phase 2: {s['kpi_cells']:,} KPI cells | {s['customers_segmented']:,} customers segmented | {s['episodes']} issue episodes"
    )
    if s["issues_testable"]:
        print(
            f"           planted issues recovered by the scan: {s['issues_recovered']}/{s['issues_testable']} | cluster ARI={s['cluster_ari']}"
        )
    n = s["nlp"]
    if isinstance(n, dict):
        print(f"  phase 3: NLP trained on {n['n_train']:,} annotations | held-out sentiment macro-F1={n['heldout_sentiment_macro_f1']} "
              f"| challenge-set accuracy={n['challenge_sentiment_accuracy']} | topics recovered {n['topics_recovered']}/{n['topics_of']}")  # fmt: skip
    else:
        print(f"  phase 3: {n}")
    i = s["intelligence"]
    if isinstance(i, dict):
        print(f"  phase 4: top priority '{i['top_priority']}' | revenue at risk {load_contracts().get('currency', 'INR')} {i['revenue_at_risk_total']:,.0f}/yr | {i['alerts']} surge alerts "
              f"(planted issues alerted {i['alerted']}/{i['alert_testable']}, median lag {i['median_lag_days']} days, {i['false_alarms']} false)")  # fmt: skip
    else:
        print(f"  phase 4: {i}")
    print(f"  phase 6: monitoring status {s['monitoring']} (see monitoring_report.md)")
    print(f"  eda report: {Path(a.out) / 'processed' / ('run_' + s['run_id']) / 'eda_report.md'}")
    print(f"  report: {Path(a.out) / 'processed' / ('run_' + s['run_id']) / 'dq_report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
