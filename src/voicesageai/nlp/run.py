"""Phase 3 orchestration: train on the (simulated) human annotations, score every clean feedback row, load
`fact_feedback_nlp` and `theme_monthly` into the warehouse, evaluate against the answer key, write the report.

Training uses ONLY the annotation file. The answer key is read afterwards, for evaluation.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..contracts import contract_path
from ..quality.report import _md
from ..warehouse.engine import Warehouse
from . import embed, evaluate, topics
from .models import TextClassifier, fingerprint
from .preprocess import detect_language

SQL_DIR = Path(__file__).resolve().parents[3] / "warehouse"
MODEL_VERSION = "1"
SECOND_THEME_MIN_PROB = 0.25


FALLBACK_REASON: str | None = None  # set when the transformer could not be used and TF-IDF took over for the whole run


def _tfidf(tr, seed):
    sent = TextClassifier(C=1.0, seed=seed, use_lexicon=True).fit(tr["feedback_text"], tr["sentiment"])
    theme = TextClassifier(C=1.0, seed=seed).fit(tr["feedback_text"], tr["theme"])
    return sent, theme


def train(feedback: pd.DataFrame, annotations: pd.DataFrame, seed: int = 42):
    """Transformer by default, TF-IDF wherever it fails: per language (decided on held-out rows, see embed.HybridClassifier)
    and for the whole run if the transformer cannot be loaded or crashes (not installed, no network for the first download,
    out of memory). The reason is kept in FALLBACK_REASON and written to the report. VOICESAGE_NLP_MODEL=tfidf skips it."""
    global FALLBACK_REASON
    FALLBACK_REASON = None
    tr = annotations.merge(feedback[["feedback_id", "feedback_text"]], on="feedback_id")
    mode, name = embed.configured_mode()
    if mode == "transformer":
        try:
            enc = embed.shared_encoder(name)
            sent = embed.HybridClassifier(
                embed.EmbeddingClassifier(encoder=enc, seed=seed),
                TextClassifier(C=1.0, seed=seed, use_lexicon=True),
                seed=seed,
            ).fit(tr["feedback_text"], tr["sentiment"])
            theme = embed.HybridClassifier(
                embed.EmbeddingClassifier(encoder=enc, seed=seed), TextClassifier(C=1.0, seed=seed), seed=seed
            ).fit(tr["feedback_text"], tr["theme"])
            return sent, theme, tr
        except Exception as err:  # noqa: BLE001 - any failure of the optional model must not stop the pipeline
            FALLBACK_REASON = f"{type(err).__name__}: {str(err)[:200]}"
            print(f"transformer unavailable ({FALLBACK_REASON}); using TF-IDF for this run")
    sent, theme = _tfidf(tr, seed)
    return sent, theme, tr


def score(feedback: pd.DataFrame, sent: TextClassifier, theme: TextClassifier) -> pd.DataFrame:
    texts = feedback["feedback_text"].tolist()
    ps, pt = sent.predict_proba(texts), theme.predict_proba(texts)
    order = np.argsort(-pt, axis=1)
    top, second = order[:, 0], order[:, 1]
    rows = np.arange(len(texts))
    theme2 = np.where(pt[rows, second] >= SECOND_THEME_MIN_PROB, theme.classes_[second], "")
    return pd.DataFrame({
        "feedback_id": feedback["feedback_id"].values,
        "sentiment": sent.classes_[ps.argmax(1)], "sentiment_conf": ps.max(1).round(4),
        "theme": theme.classes_[top], "theme_conf": pt[rows, top].round(4), "theme2": theme2,
        "language_detected": [detect_language(t) for t in texts],
        "model_version": MODEL_VERSION,
    })  # fmt: skip


def run(
    wh: Warehouse, feedback: pd.DataFrame, annotations: pd.DataFrame, truth_dir=None, out_dir=None, challenge_path=None
) -> dict:
    sent, theme, tr = train(feedback, annotations)
    pred = score(feedback, sent, theme)
    wh.load("fact_feedback_nlp", pred)
    wh.execute((SQL_DIR / "nlp_theme_monthly.sql").read_text(encoding="utf-8"))
    meta = {"model_version": MODEL_VERSION, "n_train": len(tr), "fingerprint": fingerprint(tr["feedback_id"], "C=1", 42),
            "sentiment_classes": list(sent.classes_), "theme_classes": list(theme.classes_),
            "top_features_sentiment": sent.top_features(8), "engine": "tfidf" if FALLBACK_REASON or embed.configured_mode()[0] == "tfidf" else "transformer"}  # fmt: skip
    if FALLBACK_REASON:
        meta["engine_note"] = f"transformer unavailable, TF-IDF used: {FALLBACK_REASON}"
    if isinstance(sent, embed.HybridClassifier):
        meta["transformer"] = embed.configured_mode()[1]
        meta["routing"] = {"sentiment": sent.routes, "theme": theme.routes,
                           "tfidf_languages": sorted(sent.to_fallback | theme.to_fallback)}  # fmt: skip
    vocab = {k for k in dict(theme.pipe.named_steps["features"].transformer_list)["word"].vocabulary_ if " " not in k}
    res = {"pred": pred, "meta": meta, "vocab": vocab, "challenge": None, "heldout": None, "topics": None}
    chp = Path(challenge_path) if challenge_path else contract_path("nlp_challenge_set.csv")
    if chp.exists():
        res["challenge"] = evaluate.challenge_report(sent, theme, pd.read_csv(chp, dtype=str, keep_default_na=False))
    if out_dir:
        try:
            import joblib

            md = Path(out_dir) / "models"
            md.mkdir(parents=True, exist_ok=True)
            if meta["engine"] == "tfidf":  # the transformer's encoder cannot be pickled; its metadata is still written
                joblib.dump({"sentiment": sent, "theme": theme, "meta": meta}, md / "nlp_models.joblib")
            (md / "nlp_model_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        except Exception:  # persistence is best-effort; the warehouse tables are the product
            pass
    td = Path(truth_dir) if truth_dir else None
    if td and (td / "feedback_labels.csv").exists():
        labels = pd.read_csv(td / "feedback_labels.csv")
        h = evaluate.heldout_frame(pred, feedback, labels, annotations["feedback_id"], tr["feedback_text"])
        h = (
            h.merge(
                labels[["feedback_id", "secondary_theme"]].rename(columns={"secondary_theme": "_s"}),
                on="feedback_id",
                how="left",
            )
            if "secondary_theme" not in h
            else h
        )
        res["heldout"] = {"sentiment": evaluate.sentiment_report(h), "theme": evaluate.theme_report(h),
                          "confidence": evaluate.confidence_buckets(h)}  # fmt: skip
        res["language"] = evaluate.language_report(feedback, labels)
        neg = feedback.merge(labels, on="feedback_id")
        neg = neg[neg["true_sentiment"] == "negative"]
        planted_themes = ["delivery_delay", "refund_delay", "poor_quality", "app_crash", "size_fit", "payment_failure",
                          "stale_expired", "unresponsive_support", "hidden_charges", "damaged_packaging"]  # fmt: skip
        if (td / "planted_issues.csv").exists():
            planted = pd.read_csv(td / "planted_issues.csv", dtype=str, keep_default_na=False)
            planted_themes = list(dict.fromkeys(planted["theme"]))
            res["visibility"] = evaluate.planted_visibility(
                pred, wh.query("SELECT * FROM v_feedback_enriched"), planted
            )
        W, tt = topics.discover(neg["feedback_text"])
        res["topics"] = {"table": tt, "recovery": topics.score_recovery(W, neg["true_theme"], planted_themes),
                         "curve": topics.recovery_curve(neg["feedback_text"], neg["true_theme"], planted_themes),
                         "n_docs": len(neg)}  # fmt: skip
    return res


def render(res: dict) -> str:
    m = res["meta"]
    out = ["# Phase 3: NLP Engine Report", "",
           f"Model version {m['model_version']}, trained on {m['n_train']:,} annotated rows (fingerprint `{m['fingerprint']}`). "
           "Training used the annotation file only; the answer key was read afterwards for this report.", ""]  # fmt: skip
    if m.get("engine_note"):
        out += [f"**Engine: TF-IDF (automatic fallback).** {m['engine_note']}", ""]
    if m.get("routing"):
        rt = m["routing"]
        sent_fb = sorted({r["language"] for r in rt["sentiment"] if r["route"] == "tfidf"})
        theme_fb = sorted({r["language"] for r in rt["theme"] if r["route"] == "tfidf"})
        out += [f"Engine: multilingual transformer (`{m['transformer']}`) with TF-IDF fallback, decided per language on held-out annotated rows. "
                f"Sentiment uses TF-IDF for: {', '.join(sent_fb) or 'no language'}. Themes use TF-IDF for: {', '.join(theme_fb) or 'no language'}.", "",
                "Sentiment routing:", "", _md(pd.DataFrame(rt["sentiment"])), "", "Theme routing:", "", _md(pd.DataFrame(rt["theme"])), ""]  # fmt: skip
    pred = res["pred"]
    out += ["## 1. Predictions", "", f"Scored {len(pred):,} feedback rows.", "",
            "Predicted sentiment mix:", "", _md(pred["sentiment"].value_counts().rename_axis("sentiment").reset_index(name="rows")), "",
            "Top predicted themes:", "", _md(pred["theme"].value_counts().head(10).rename_axis("theme").reset_index(name="rows")), ""]  # fmt: skip
    h = res["heldout"]
    if h:
        s, t = h["sentiment"], h["theme"]
        out += ["## 2. Held-out evaluation (rows the model never trained on)", "",
                f"- Sentiment macro-F1 **{s['macro_f1']}** (accuracy {s['accuracy']}, n={s['n']:,}); lexicon baseline {s['lexicon_macro_f1']}.",
                f"- Theme accuracy **{t['accuracy']}**, macro-F1 {t['macro_f1']}, top-2 coverage {t['top2_coverage']}.",
                "- Caveat: held-out rows come from the same generator as the training rows, so this number is optimistic. "
                "The independent challenge set below is the honest generalisation estimate.", "",
                _md(s["slices"]), "", "Confidence calibration (accuracy rises with the model's own confidence):", "", _md(h["confidence"]), ""]  # fmt: skip
        if res.get("language"):
            out += [
                f"Language detection accuracy: **{res['language']['accuracy']}** on {res['language']['n']:,} rows.",
                "",
            ]
    c = res["challenge"]
    if c:
        out += ["## 3. Independent challenge set", "",
                f"{c['n']} hand-written reviews in {len(c['by_language'])} languages (English, Hinglish, Hindi and ten Indian languages in their own scripts), wording the generator never produced. "
                f"Sentiment accuracy **{c['sentiment_accuracy']}** (lexicon baseline {c['lexicon_accuracy']}); "
                f"theme accuracy **{c['theme_accuracy']}** on {c['theme_n']} unambiguous items. By language: {c['by_language']}.", ""]  # fmt: skip
    if res.get("visibility") is not None:
        out += ["## 4. Are the planted issues visible in the predicted themes?", "",
                "Predicted theme share inside each planted issue's slice and window versus the same slice outside it (percent).", "",
                _md(res["visibility"]), ""]  # fmt: skip
    tp = res["topics"]
    if tp:
        r = tp["recovery"]
        out += ["## 5. Unsupervised topic discovery", "",
                f"NMF over {tp['n_docs']:,} negative reviews, no labels. Planted themes recovered (a topic that is at least half that theme): "
                f"**{r['recovered']}/{r['total']}** at 100 topics.", "", _md(r["table"]), "",
                "Recovery by number of topics:", "", _md(tp["curve"]), "",
                "Largest topics:", "", _md(tp["table"].sort_values("docs", ascending=False).head(12)), ""]  # fmt: skip
    return "\n".join(out)
