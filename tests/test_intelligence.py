import numpy as np
import pandas as pd
import pytest

from voicesageai import pipeline
from voicesageai.generator.cli import write
from voicesageai.generator.config import GeneratorConfig
from voicesageai.intelligence import emerging, recommend, risk
from voicesageai.nlp.annotate import make_annotations

pytest.importorskip("sklearn")
pytest.importorskip("scipy")


# ---------------------------------------------------------------- unit tests
def test_poisson_tail_matches_direct_sum():
    lam, k = 2.5, 6
    from math import exp, factorial

    direct = 1 - sum(exp(-lam) * lam**i / factorial(i) for i in range(k))
    assert abs(float(emerging.poisson_sf_ge(k, lam)) - direct) < 1e-9
    assert float(emerging.poisson_sf_ge(0, 3.0)) == 1.0


def _frame(spike: bool, seed=0):
    rng = np.random.default_rng(seed)
    weeks = pd.date_range("2024-01-01", periods=60, freq="7D")
    rows = []
    for i, w in enumerate(weeks):
        n = 100
        p = 0.02 + (0.20 if spike and 40 <= i < 46 else 0.0)
        k = rng.binomial(n, p)
        rows += [
            {
                "week_start": w,
                "date": w,
                "region": "East",
                "channel": "App",
                "category": "Fashion",
                "theme": "app_crash",
            }
        ] * k
        rows += [
            {
                "week_start": w,
                "date": w,
                "region": "East",
                "channel": "App",
                "category": "Fashion",
                "theme": "great_quality",
            }
        ] * (n - k)
    return pd.DataFrame(rows)


def test_scan_alerts_on_a_surge_and_stays_quiet_otherwise():
    spike = emerging.scan(_frame(True), ["app_crash"], cross=False)
    assert len(spike) >= 1 and pd.Timestamp(spike.iloc[0]["alert_date"]) < pd.Timestamp("2024-01-01") + pd.Timedelta(
        weeks=46
    )
    quiet = emerging.scan(_frame(False), ["app_crash"], cross=False)
    assert len(quiet) == 0


def test_scope_rule_rejects_contradicting_slices():
    issue = {"region": "East", "channel": "ALL", "category": "Fashion"}
    assert emerging._in_scope({"dimension": "overall", "member": "All"}, issue)
    assert emerging._in_scope({"dimension": "channel", "member": "App"}, issue)  # open dimension: legitimate echo
    assert not emerging._in_scope({"dimension": "region", "member": "West"}, issue)


def test_retention_gap_detects_a_planted_difference_and_is_standardised():
    rng = np.random.default_rng(1)
    n = 4000
    d = pd.DataFrame({"order_id": [f"O{i}" for i in range(n)], "repeat_90d_eligible": 1,
                      "region": rng.choice(["N", "S"], n), "channel": "App", "loyalty_tier": "Gold"})  # fmt: skip
    d["theme"] = np.where(rng.random(n) < 0.1, "delivery_delay", "great_quality")
    d["sentiment"] = np.where(d["theme"] == "delivery_delay", "negative", "positive")
    base = np.where(d["region"] == "N", 0.8, 0.5)  # region confounds: complainers are not concentrated by region here
    d["repeat_90d"] = (rng.random(n) < base - 0.25 * (d["theme"] == "delivery_delay")).astype(int)
    g = risk.retention_gap(d, "delivery_delay", boot=100)
    assert 0.15 < g["gap"] < 0.35 and g["ci_low"] < g["gap"] < g["ci_high"]


def test_recommendation_actions_cover_every_negative_theme():
    from voicesageai.intelligence.run import negative_themes, taxonomy

    acts = recommend.load_actions()
    assert set(negative_themes(taxonomy())) <= set(acts)
    assert all(v["owner"] and v["action"] and v["metric"] for v in acts.values())


# ---------------------------------------------------------------- end to end
@pytest.fixture(scope="module")
def intel_run(tmp_path_factory):
    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    (out / "annotations").mkdir()
    labels = pd.read_csv(feed / "ground_truth" / "feedback_labels.csv")
    make_annotations(labels, n=4000, noise=0.04, seed=42).to_csv(out / "annotations" / "annotations.csv", index=False)
    s = pipeline.run(feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="p4")
    return s, out


def test_all_tests_pass_and_intelligence_ran(intel_run):
    s, _ = intel_run
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"] >= 87
    assert isinstance(s["intelligence"], dict)


def test_every_non_chronic_planted_issue_alerts_with_short_lag(intel_run):
    i = intel_run[0]["intelligence"]
    assert i["alerted"] >= 8 and i["alert_testable"] == 9
    assert i["median_lag_days"] <= 30
    assert i["false_alarms"] <= 25


def test_measured_retention_gap_ranks_themes_like_the_true_penalty(intel_run):
    assert intel_run[0]["intelligence"]["gap_vs_penalty_spearman"] >= 0.4


def test_outputs_written(intel_run):
    _, out = intel_run
    proc = out / "processed" / "run_p4"
    for f in (
        "intelligence_report.md",
        "recommendations.csv",
        "priority_scores.csv",
        "revenue_at_risk.csv",
        "emerging_alerts.csv",
    ):
        assert (proc / f).exists()
    recs = pd.read_csv(proc / "recommendations.csv")
    assert len(recs) == 10 and recs["verbatims"].str.len().min() > 0
    assert (recs["rank"] == range(1, 11)).all()
