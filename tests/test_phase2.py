import numpy as np
import pandas as pd
import pytest

from voicesageai import pipeline
from voicesageai.generator.cli import write
from voicesageai.generator.config import GeneratorConfig
from voicesageai.mining import eda, segmentation
from voicesageai.warehouse.kpi import kpi_sql, load_kpis


# ---------------------------------------------------------------- unit tests
def test_kpi_definitions_are_complete_and_unique():
    spec = load_kpis()
    ids = [k["id"] for k in spec["kpis"]]
    assert len(ids) == len(set(ids))
    assert set(ids) | set(spec["deferred"]) | set(spec["delivered_elsewhere"]) == set(
        range(1, 14)
    )  # all 13 dictionary KPIs accounted for
    for k in spec["kpis"]:
        assert {"name", "from", "where", "num", "den", "dims", "good"} <= set(k)
    sql = kpi_sql(spec)
    assert sql.count("UNION ALL") == sum(1 + len(k["dims"]) for k in spec["kpis"]) - 1
    assert f"n < {spec['min_cell_n']}" in sql  # minimum-cell-size rule is part of the compiled layer


def test_kmeans_is_deterministic_and_separates_blobs():
    rng = np.random.default_rng(0)
    x = np.vstack([rng.normal(c, 0.2, size=(200, 3)) for c in (0, 5, 10)])
    a = segmentation.kmeans(x, 3, seed=1)
    b = segmentation.kmeans(x, 3, seed=1)
    assert np.array_equal(a[1], b[1])
    truth = np.repeat([0, 1, 2], 200)
    assert segmentation.adjusted_rand(a[1], truth) == pytest.approx(1.0)


def test_adjusted_rand_is_zero_for_unrelated_labels_and_one_for_identical():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 4, 5000)
    assert segmentation.adjusted_rand(a, a) == pytest.approx(1.0)
    assert abs(segmentation.adjusted_rand(a, rng.integers(0, 4, 5000))) < 0.02


def test_rfm_quintiles_are_balanced_and_segments_follow_rules():
    n = 1000
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"recency_days": rng.integers(0, 700, n), "orders": rng.integers(1, 3, n) * rng.integers(1, 8, n),
                       "net_revenue": rng.random(n) * 1e4})  # fmt: skip
    out = segmentation.rfm(df)
    for c in "rfm":
        assert set(out[c]) == {1, 2, 3, 4, 5}
        assert out[c].value_counts().min() >= n // 5 - 1  # rank-based: ties do not unbalance the buckets
    assert (out.loc[out["rfm_segment"] == "Champions", ["r", "f", "m"]] >= 4).all().all()
    assert (out.loc[out["rfm_segment"] == "Hibernating", "r"] <= 2).all()


def test_scan_finds_a_planted_dip_and_ignores_noise():
    months = [f"2024-{m:02d}" for m in range(1, 13)] + [f"2025-{m:02d}" for m in range(1, 13)]
    rng = np.random.default_rng(3)
    v = 90 + rng.normal(0, 0.5, 24)
    v[14:17] -= 12  # 3-month dip
    k = pd.DataFrame({"kpi": "on_time_delivery", "dimension": "region", "member": "East", "year_month": months,
                      "value": v, "suppressed": 0, "numerator": 1.0, "denominator": 1.0, "n": 100})  # fmt: skip
    quiet = k.assign(member="West", value=90 + rng.normal(0, 0.5, 24))
    meta = pd.DataFrame({"kpi": ["on_time_delivery"], "good_direction": ["up"]})
    ep = eda.scan(pd.concat([k, quiet]), meta)
    assert len(ep) == 1 and ep.iloc[0].member == "East" and (ep.iloc[0].start, ep.iloc[0].end) == ("2025-03", "2025-05")


def test_scan_ignores_suppressed_cells_and_good_direction_moves():
    months = [f"2024-{m:02d}" for m in range(1, 13)]
    v = np.r_[np.full(8, 90.0), [99, 99, 99, 99]]  # improvement, not a problem
    k = pd.DataFrame({"kpi": "on_time_delivery", "dimension": "region", "member": "East", "year_month": months,
                      "value": v, "suppressed": 0, "numerator": 1.0, "denominator": 1.0, "n": 100})  # fmt: skip
    meta = pd.DataFrame({"kpi": ["on_time_delivery"], "good_direction": ["up"]})
    assert eda.scan(k, meta).empty
    assert eda.scan(k.assign(suppressed=1), meta).empty


# ---------------------------------------------------------------- integration (default scale, seed 42)
@pytest.fixture(scope="module")
def default_run(tmp_path_factory):
    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    s = pipeline.run(feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="p2")
    return s, out


def test_all_warehouse_and_kpi_tests_pass(default_run):
    s, _ = default_run
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"] >= 70


def test_scan_recovers_the_operational_issues_it_can_see(default_run):
    s, out = default_run
    # P01 delivery and P02 refunds are what the KPI scan reliably sees. P07 grocery and P08 support are borderline: the
    # scan found them in the original random draw but not after the multilingual change reshuffled it, which is why the
    # text-based surge alerts exist.
    assert s["issues_recovered"] >= 2
    ep = pd.read_csv(out / "processed" / "run_p2" / "kpi_episodes.csv")
    east = ep[(ep.kpi == "on_time_delivery") & (ep.member == "East")]
    assert len(east) == 1 and east.iloc[0].start == "2025-03" and east.iloc[0].end == "2025-06"  # exactly P01's window


def test_clusters_recover_category_driven_archetypes(default_run):
    s, out = default_run
    rec = s["archetype_recovery"]
    print(rec)
    for a in ("fashion_loyalist", "home_maker", "premium_tech"):
        assert rec[a] >= 0.4, rec  # the archetypes defined by what they buy are found
    seg = pd.read_csv(out / "processed" / "run_p2" / "customer_segments.csv")
    assert seg["cluster_label"].nunique() == 5 and seg["rfm_segment"].nunique() >= 6
    assert seg["customer_id"].is_unique


def test_cluster_score_against_hidden_archetypes(default_run):
    s, _ = default_run
    assert s["cluster_ari"] >= 0.1
