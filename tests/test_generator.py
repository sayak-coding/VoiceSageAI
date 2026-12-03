import json
import re

import pandas as pd

from voicesageai.contracts import load_contracts
from voicesageai.generator import lexicon
from voicesageai.generator.cli import build, write
from voicesageai.generator.config import GeneratorConfig, load_yaml
from voicesageai.generator.dirty import to_raw
from voicesageai.generator.simulate import Simulation
from voicesageai.generator.world import LANGUAGES
from voicesageai.quality.contract_check import check_all

TABLES = ["customers", "products", "orders", "order_items", "deliveries", "support_tickets", "feedback"]


def _hash(ds):
    parts = [ds.tables[t] for t in TABLES] + list(ds.truth.values())
    return [int(pd.util.hash_pandas_object(p.astype(str), index=False).sum()) for p in parts]


# ---------------------------------------------------------------- integrity
def test_clean_data_conforms_to_contract(ds_small):
    violations = check_all(to_raw(ds_small.tables))
    assert len(violations) == 0, violations.groupby(["table", "column", "rule"]).size().to_string()


def test_determinism_same_seed_same_data():
    a = Simulation(GeneratorConfig(scale="tiny", seed=5)).run()
    b = Simulation(GeneratorConfig(scale="tiny", seed=5)).run()
    c = Simulation(GeneratorConfig(scale="tiny", seed=6)).run()
    assert _hash(a) == _hash(b)
    assert _hash(a) != _hash(c)


def test_ground_truth_covers_every_feedback_and_ticket(ds_small):
    tax = load_yaml("theme_taxonomy.yaml")["themes"]
    fl, fb = ds_small.truth["feedback_labels"], ds_small.tables["feedback"]
    assert set(fb.feedback_id) == set(fl.feedback_id)
    assert set(fl.true_theme) <= set(tax)
    assert set(fl.true_sentiment) <= {"positive", "negative", "neutral"}
    tl, tk = ds_small.truth["ticket_labels"], ds_small.tables["support_tickets"]
    assert set(tk.ticket_id) == set(tl.ticket_id)


def test_taxonomy_lexicon_and_scenario_are_consistent():
    tax = load_yaml("theme_taxonomy.yaml")["themes"]
    scn = load_yaml("planted_issues.yaml")["issues"]
    c = load_contracts()
    for theme, spec in tax.items():
        assert set(lexicon.CORES[theme]) == set(LANGUAGES), theme
        assert spec["issue_category"] in c["reference_values"]["issue_category"], theme
        assert spec["polarity"] in {"negative", "positive", "neutral"}
    for i in scn:
        assert i["theme"] in tax and 0 < i["severity"] <= 1
    for cores in lexicon.CORES.values():
        for lang_cores in cores.values():
            for core in lang_cores:
                assert not re.search(r"\{(?!product\}|days\}|amt\})", core)


def test_hindi_text_is_devanagari(ds_small):
    fb = ds_small.tables["feedback"]
    hi = fb[fb.language == "hi"].feedback_text
    share = hi.apply(lambda t: bool(re.search(r"[ऀ-ॿ]", t))).mean()
    assert len(hi) > 50 and share > 0.99


# ------------------------------------------------------ planted signals
def _orders(ds):
    t = ds.tables
    o = t["orders"].merge(t["customers"][["customer_id", "region"]], on="customer_id")
    o = o.merge(t["deliveries"], on="order_id", how="left")
    cat = (
        t["order_items"]
        .merge(t["products"], on="product_id")
        .groupby("order_id")
        .agg(cats=("category", set), subs=("sub_category", set))
    )
    o = o.merge(cat, left_on="order_id", right_index=True)
    o["date"] = pd.to_datetime(o.order_ts).dt.normalize()
    o["late2"] = (pd.to_datetime(o.delivered_date) - pd.to_datetime(o.promised_date)).dt.days >= 2
    o["fashion"] = o.cats.apply(lambda s: "Fashion" in s)
    return o


def test_p01_east_fashion_delivery_delays(ds_small):
    o = _orders(ds_small)
    win = (o.date >= "2025-03-01") & (o.date <= "2025-06-30")
    east_in = o[(o.region == "East") & o.fashion & win].late2.mean()
    other_in = o[(o.region != "East") & o.fashion & win].late2.mean()
    east_out = o[(o.region == "East") & o.fashion & ~win].late2.mean()
    assert east_in > 0.25 and east_in > 3 * other_in and east_in > 3 * east_out


def test_p02_refund_tickets_slow_after_policy_change(ds_small):
    t = ds_small.tables["support_tickets"].copy()
    t = t[t.issue_category == "Refund/Return"]
    t["h"] = (pd.to_datetime(t.resolved_ts) - pd.to_datetime(t.created_ts)).dt.total_seconds() / 3600
    created = pd.to_datetime(t.created_ts)
    before = t[created < "2025-05-01"].h.median()
    after = t[created >= "2025-06-15"].h.median()
    assert after > 1.5 * before


def test_p04_app_crash_feedback_concentrated_in_window(ds_small):
    fl = ds_small.truth["feedback_labels"]
    fb = ds_small.tables["feedback"].merge(fl[["feedback_id", "true_theme"]], on="feedback_id")
    d = pd.to_datetime(fb.created_ts)
    crash = fb.true_theme == "app_crash"
    in_win = (d >= "2025-08-01") & (d <= "2025-09-20")
    rate_in = (crash & in_win).sum() / 51
    rate_out = (crash & ~in_win).sum() / (731 - 51)
    assert rate_in > 5 * rate_out


def test_bad_experience_reduces_repeat_purchase(ds_small):
    ot = ds_small.truth["order_incidents"].merge(
        ds_small.tables["orders"][["order_id", "customer_id", "order_ts"]], on="order_id"
    )
    ot = ot.sort_values(["customer_id", "order_ts"])
    ot["has_next"] = ot.groupby("customer_id").order_ts.shift(-1).notna()
    early = pd.to_datetime(ot.order_ts) < "2025-04-01"
    bad = ot.experience < 0.5
    assert ot[early & bad].has_next.mean() < ot[early & ~bad].has_next.mean() - 0.15


def test_sentiment_and_rating_are_coherent(ds_small):
    fb = ds_small.tables["feedback"].merge(ds_small.truth["feedback_labels"].drop(columns="language"), on="feedback_id")
    mean = fb.groupby("true_sentiment").rating.mean()
    assert mean["negative"] < mean["neutral"] < mean["positive"]
    share = fb.true_sentiment.value_counts(normalize=True)
    assert 0.12 < share["negative"] < 0.35


# ------------------------------------------------------ dirty data + CLI
def test_dirty_injection_is_logged_and_mostly_detectable():
    ds, raw, truth, defects = build(GeneratorConfig(scale="tiny", seed=3, dirty_rate=0.05))
    assert defects is not None and len(defects) > 100
    assert {"spam_review", "near_duplicate", "duplicate_row", "date_format"} <= set(defects.defect_type)
    v = check_all(raw)
    keys = set(zip(v.table, v.key))
    structural = defects[
        defects.defect_type.isin(
            [
                "category_format",
                "missing_required",
                "date_format",
                "invalid_category",
                "range_violation",
                "orphan_foreign_key",
                "id_format",
                "duplicate_row",
                "empty_text",
            ]
        )
    ]
    caught = [(t, k) in keys for t, k in zip(structural.table, structural.row_key)]
    assert sum(caught) / len(caught) > 0.9
    assert set(truth["feedback_labels"].feedback_id) >= set(raw["feedback"].feedback_id)


def test_clean_mode_injects_nothing():
    _, raw, _, defects = build(GeneratorConfig(scale="tiny", seed=3, dirty_rate=0.0))
    assert defects is None and len(check_all(raw)) == 0


def test_cli_writes_expected_files(tmp_path):
    m = write(GeneratorConfig(scale="tiny", seed=9, dirty_rate=0.02), tmp_path)
    for t in TABLES:
        assert (tmp_path / "raw" / f"{t}.csv").exists()
    for f in [
        "planted_issues",
        "feedback_labels",
        "ticket_labels",
        "order_incidents",
        "customer_truth",
        "injected_defects",
    ]:
        assert (tmp_path / "ground_truth" / f"{f}.csv").exists()
    assert json.loads((tmp_path / "ground_truth" / "manifest.json").read_text())["seed"] == 9
    assert m["raw_rows"]["customers"] >= 400


def test_injector_helpers_treat_nan_as_missing():
    """Missing cells are NaN in pandas (truthy): never 'damage' them as if they held text; a no-op is not a defect."""
    import numpy as np

    from voicesageai.generator.dirty import _present, _unchanged

    assert not _present(np.nan) and not _present(None) and not _present("") and _present("x") and _present(0)
    assert _unchanged(np.nan, None) and _unchanged(None, np.nan) and _unchanged("a", "a")
    assert not _unchanged("a", "b") and not _unchanged(np.nan, "a") and not _unchanged("a", None)


def test_generator_survives_any_end_date():
    """A date-dependent crash in the damage step once broke the daily refresh on some days; sweep a spread of dates."""
    import tempfile
    from datetime import date, datetime
    from pathlib import Path

    from voicesageai.generator.cli import write
    from voicesageai.generator.config import GeneratorConfig

    for d in (date(2026, 2, 8), date(2026, 8, 8), date(2027, 6, 4), date(2028, 2, 29)):
        cfg = GeneratorConfig(seed=42, scale="tiny", end_date=d, as_of=datetime(d.year, d.month, d.day, 13, 5))
        write(cfg, Path(tempfile.mkdtemp()))
