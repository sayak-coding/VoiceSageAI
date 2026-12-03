import hashlib
import json

import pandas as pd
import pytest

from voicesageai import pipeline
from voicesageai.generator.cli import write
from voicesageai.generator.config import GeneratorConfig
from voicesageai.warehouse import duckdb_available

ENGINES = ["sqlite", pytest.param("duckdb", marks=pytest.mark.skipif(not duckdb_available(), reason="duckdb missing"))]


@pytest.fixture(scope="module")
def dirty_feed(tmp_path_factory):
    out = tmp_path_factory.mktemp("feed_dirty")
    write(GeneratorConfig(scale="small", seed=11, dirty_rate=0.02), out)
    return out


@pytest.fixture(scope="module")
def clean_feed(tmp_path_factory):
    out = tmp_path_factory.mktemp("feed_clean")
    write(GeneratorConfig(scale="small", seed=11, dirty_rate=0.0), out)
    return out


@pytest.fixture(scope="module")
def dirty_run(dirty_feed, tmp_path_factory):
    out = tmp_path_factory.mktemp("out_dirty")
    s = pipeline.run(dirty_feed / "raw", out, dirty_feed / "ground_truth", engine="sqlite", run_id="a")
    return s, out


def test_every_row_is_accounted_for(dirty_run):
    s, _ = dirty_run
    for t in s["input_rows"]:
        assert s["input_rows"][t] == s["clean_rows"][t] + s["quarantined_rows"][t]


def test_clean_layer_satisfies_the_clean_contract(dirty_run):
    s, _ = dirty_run
    assert s["clean_contract_violations"] == 0
    assert all(c == 1.0 for c in s["pass_rates"]["clean"])
    assert min(s["pass_rates"]["raw"]) < 1.0  # the raw feed really was dirty


def test_recall_precision_and_privacy_against_the_answer_key(dirty_run):
    s, out = dirty_run
    assert s["micro_recall"] >= 0.99
    assert s["false_positive_rows"] == 0
    assert s["pii_leaks"] == 0
    report = (out / "processed" / "run_a" / "dq_report.md").read_text(encoding="utf-8")
    assert "Row reconciliation" in report and "Scored against the injected-defect answer key" in report


def test_each_defect_type_is_caught(dirty_feed):
    from voicesageai.contracts import load_contracts
    from voicesageai.ingestion import land, load_run
    from voicesageai.quality.cleaner import Cleaner
    from voicesageai.quality.evaluate import evaluate

    c = load_contracts()
    raw = load_run(land(dirty_feed / "raw", dirty_feed / "landing", "x"))
    res = Cleaner(raw).run()
    defects = pd.read_csv(
        dirty_feed / "ground_truth" / "injected_defects.csv", dtype=str, keep_default_na=False, na_values=[""]
    )
    ev = evaluate(res, raw, defects, c)
    t = ev["table"].set_index("defect_type")
    big = t[t["effective"] >= 5]
    assert (big["recall"] >= 0.95).all(), big[big["recall"] < 0.95]
    acc = t["repair_accuracy"].dropna()
    assert (acc >= 0.99).all(), acc[acc < 0.99]


def test_warehouse_tests_pass_and_reports_written(dirty_run):
    s, out = dirty_run
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"] > 40
    assert (out / "warehouse.sqlite").exists()
    assert (out / "quarantine" / "run_a" / "feedback.csv").exists()
    assert (out / "processed" / "LATEST").read_text() == "a"
    assert json.loads((out / "processed" / "run_a" / "run_summary.json").read_text())["run_id"] == "a"


def test_pipeline_is_deterministic(dirty_feed, tmp_path):
    def digest(run_id):
        pipeline.run(dirty_feed / "raw", tmp_path, None, engine="sqlite", run_id=run_id)
        d = tmp_path / "processed" / f"run_{run_id}"
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((d / "clean").glob("*.csv"))} | {
            "audit": hashlib.sha256((d / "audit_trail.csv").read_bytes()).hexdigest()
        }

    assert digest("d1") == digest("d2")


def test_clean_feed_produces_no_false_positives(clean_feed, tmp_path):
    s = pipeline.run(clean_feed / "raw", tmp_path, None, engine="sqlite", run_id="c")
    rejected = {t: n for t, n in s["quarantined_rows"].items() if n}
    assert rejected == {}, f"clean data must not be quarantined: {rejected}"
    assert s["clean_rows"] == s["input_rows"]


@pytest.mark.parametrize("engine", ENGINES)
def test_both_engines_build_the_same_warehouse(dirty_feed, tmp_path, engine):
    s = pipeline.run(dirty_feed / "raw", tmp_path / engine, None, engine=engine, run_id="e")
    assert s["engine"] == engine
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"]
    rows = {r["table"]: r["rows"] for r in s["warehouse_rows"]}
    assert rows["fact_feedback"] == s["clean_rows"]["feedback"]
    assert rows["fact_orders"] == s["clean_rows"]["orders"]
    assert rows["dim_theme"] == 24
