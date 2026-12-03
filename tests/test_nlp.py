import numpy as np
import pandas as pd
import pytest

from voicesageai import pipeline
from voicesageai.generator.cli import write
from voicesageai.generator.config import GeneratorConfig
from voicesageai.nlp import lexicon_sentiment as lex
from voicesageai.nlp.annotate import make_annotations
from voicesageai.nlp.preprocess import detect_language, normalize

pytest.importorskip("sklearn")


# ---------------------------------------------------------------- unit tests
def test_normalize_keeps_negation_and_emphasis_and_maps_spelling_variants():
    n = normalize("Not good at all!!! nhi aaya 😡 http://x.co")
    assert "not" in n.split() and "good" in n.split()  # negations are NOT stopwords
    assert "nahi" in n.split() and "nhi" not in n.split()  # Hinglish spelling variant mapped
    assert "emph" in n.split() and "emo_neg" in n.split()
    assert "http" not in n


def test_language_detection_three_way():
    assert detect_language("आज का ऑर्डर बहुत खराब था") == "hi"
    assert detect_language("delivery bahut late aayi, paisa wapas nahi mila") == "hinglish"
    assert detect_language("The parcel arrived late and damaged") == "en"


def test_lexicon_negation_flips_polarity():
    assert lex.score("good quality") > 0
    assert lex.score("not good quality") < lex.score("good quality")
    assert lex.predict(["bahut achha product"]) == ["positive"]


def test_annotations_are_stratified_noisy_and_exclude_injected_rows():
    ids = [f"F{i:07d}" for i in range(1, 6001)] + [f"F08{i:05d}" for i in range(50)]
    rng = np.random.default_rng(0)
    labels = pd.DataFrame({
        "feedback_id": ids,
        "true_sentiment": rng.choice(["negative", "neutral", "positive"], len(ids)),
        "true_theme": rng.choice(["a", "b", "c", "d"], len(ids), p=[0.7, 0.2, 0.09, 0.01]),
        "is_spam": False,
    })  # fmt: skip
    a = make_annotations(labels, n=1000, noise=0.0, seed=1)
    assert not a["feedback_id"].str.startswith("F08").any()
    assert (a["theme"] == "d").sum() >= 30 or (labels.true_theme == "d").sum() < 30  # rare theme floor
    noisy = make_annotations(labels, n=1000, noise=0.2, seed=1)
    merged = noisy.merge(labels, on="feedback_id")
    assert 0.1 < (merged["sentiment"] != merged["true_sentiment"]).mean() < 0.3  # noise really injected


# ---------------------------------------------------------------- end to end
@pytest.fixture(scope="module")
def nlp_run(tmp_path_factory):
    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    ann_dir = out / "annotations"
    ann_dir.mkdir()
    labels = pd.read_csv(feed / "ground_truth" / "feedback_labels.csv")
    make_annotations(labels, n=4000, noise=0.04, seed=42).to_csv(ann_dir / "annotations.csv", index=False)
    s = pipeline.run(feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="p3")
    return s, out, feed


def test_pipeline_without_annotations_skips_nlp_gracefully(tmp_path_factory):
    feed = tmp_path_factory.mktemp("feed2")
    write(GeneratorConfig(scale="small", seed=7, dirty_rate=0.02), feed)
    s = pipeline.run(feed / "raw", tmp_path_factory.mktemp("o2"), None, engine="sqlite", run_id="x")
    assert isinstance(s["nlp"], str) and s["nlp"].startswith("skipped")
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"]


def test_all_data_tests_pass_including_nlp(nlp_run):
    s, _, _ = nlp_run
    assert s["warehouse_tests_passed"] == s["warehouse_tests_total"] >= 78


def test_sentiment_meets_problem_framing_target(nlp_run):
    n = nlp_run[0]["nlp"]
    assert n["heldout_sentiment_macro_f1"] >= 0.80  # target set in the problem framing
    assert n["challenge_sentiment_accuracy"] >= 0.75  # independent hand-written reviews: the honest estimate
    assert n["heldout_theme_accuracy"] >= 0.90


def test_unsupervised_topics_recover_planted_themes(nlp_run):
    n = nlp_run[0]["nlp"]
    assert n["topics_recovered"] / n["topics_of"] >= 0.85


def test_predictions_cover_every_feedback_row_and_are_persisted(nlp_run):
    s, out, _ = nlp_run
    proc = out / "processed" / "run_p3"
    pred = pd.read_csv(proc / "feedback_nlp.csv")
    assert len(pred) == s["clean_rows"]["feedback"] and pred["feedback_id"].is_unique
    assert set(pred["sentiment"]) <= {"negative", "neutral", "positive"}
    assert (proc / "models" / "nlp_models.joblib").exists() and (proc / "nlp_report.md").exists()


def test_predicted_themes_make_planted_issues_visible(nlp_run):
    _, out, feed = nlp_run
    tm = pd.read_csv(out / "processed" / "run_p3" / "theme_monthly.csv")
    ov = tm[(tm.dimension == "overall") & (tm.suppressed == 0)]
    assert np.allclose(ov.groupby("year_month")["share"].sum(), 1.0)
    p2 = ov[(ov.theme == "refund_delay")].set_index("year_month")["share"]  # P02 starts 2025-05-15
    assert p2["2025-08"] > 3 * p2["2024-08"]


def test_training_is_deterministic(nlp_run):
    from voicesageai.nlp import run as nlp_run_mod

    _, out, _ = nlp_run
    fb = pd.read_csv(out / "processed" / "run_p3" / "clean" / "feedback.csv").head(300)
    ann = pd.read_csv(out / "annotations" / "annotations.csv")
    a = nlp_run_mod.score(fb, *nlp_run_mod.train(fb_full(out), ann)[:2])
    b = nlp_run_mod.score(fb, *nlp_run_mod.train(fb_full(out), ann)[:2])
    pd.testing.assert_frame_equal(a, b)


def fb_full(out):
    return pd.read_csv(out / "processed" / "run_p3" / "clean" / "feedback.csv")


def test_pipeline_nlp_can_use_the_transformer_option_with_a_stand_in_encoder(tmp_path, monkeypatch):
    from sklearn.feature_extraction.text import HashingVectorizer

    from voicesageai.nlp import embed
    from voicesageai.nlp import run as nlp_mod

    write(GeneratorConfig(scale="small", seed=7, dirty_rate=0.02), tmp_path)
    fb = pd.read_csv(tmp_path / "raw" / "feedback.csv", keep_default_na=False)
    labels = pd.read_csv(tmp_path / "ground_truth" / "feedback_labels.csv")
    ann = make_annotations(labels, n=900, noise=0.04, seed=7)
    hv = HashingVectorizer(analyzer="char_wb", ngram_range=(2, 4), n_features=512, alternate_sign=False)
    monkeypatch.setattr(
        embed, "shared_encoder", lambda name: embed.CachedEncoder(lambda t: np.asarray(hv.transform(list(t)).todense()))
    )
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "transformer:stand-in")
    sent, theme, _ = nlp_mod.train(fb, ann)
    assert isinstance(sent, embed.HybridClassifier) and isinstance(theme, embed.HybridClassifier)
    pred = nlp_mod.score(fb.head(300), sent, theme)
    assert len(pred) == 300 and set(pred["sentiment"]) <= {"negative", "neutral", "positive"}
    assert {r["language"] for r in sent.routes}  # routing was decided per language
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "tfidf")
    sent2, _, _ = nlp_mod.train(fb, ann)
    assert not isinstance(sent2, embed.HybridClassifier)


def test_transformer_failure_falls_back_to_tfidf_for_the_whole_run(tmp_path, monkeypatch):
    from voicesageai.nlp import embed
    from voicesageai.nlp import run as nlp_mod

    write(GeneratorConfig(scale="small", seed=7, dirty_rate=0.02), tmp_path)
    fb = pd.read_csv(tmp_path / "raw" / "feedback.csv", keep_default_na=False)
    labels = pd.read_csv(tmp_path / "ground_truth" / "feedback_labels.csv")
    ann = make_annotations(labels, n=600, noise=0.04, seed=7)

    def broken(name):
        raise ImportError("sentence-transformers is not installed")

    monkeypatch.setattr(embed, "shared_encoder", broken)
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "transformer")
    sent, theme, _ = nlp_mod.train(fb, ann)
    assert not isinstance(sent, embed.HybridClassifier) and "ImportError" in nlp_mod.FALLBACK_REASON
    assert len(nlp_mod.score(fb.head(50), sent, theme)) == 50


def test_embeddings_are_remembered_between_runs_so_only_new_reviews_are_embedded(tmp_path):
    import numpy as np

    from voicesageai.nlp.embed import CachedEncoder

    calls = []

    def enc(texts):
        calls.append(list(texts))
        return np.array([[len(t), 1.0] for t in texts], dtype=np.float32)

    store = tmp_path / "cache" / "emb.sqlite"
    a = CachedEncoder(enc, store, "model-x")
    out1 = a(["late parcel", "great app", "late parcel"])
    assert a.computed == 2 and calls == [["late parcel", "great app"]]
    b = CachedEncoder(enc, store, "model-x")  # a new run: nothing in memory, the file remembers
    out2 = b(["great app", "late parcel", "brand new review"])
    assert calls[-1] == ["brand new review"] and b.hits == 2 and b.computed == 1
    assert np.allclose(out2[0], out1[1]) and np.allclose(out2[1], out1[0])
    c = CachedEncoder(enc, store, "other-model")  # a different model never reuses another model's vectors
    c(["great app"])
    assert c.computed == 1
    assert b"late parcel" not in store.read_bytes()  # the review text itself is not stored
