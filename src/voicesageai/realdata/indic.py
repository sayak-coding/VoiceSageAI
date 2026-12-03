"""Real Indian-language review benchmark (IndicSentiment, AI4Bharat, CC0).

IndicSentiment is a set of product, service and place reviews with a positive/negative label, written by people in
English and translated into 12 Indian languages (so every review appears once per language). It has no orders,
customers, dates or themes, so it cannot be a third dashboard dataset. What it can do is answer an honest question the
simulated data cannot: how well does the sentiment model work on real Indian text?

Two experiments, both reported per language:
  A  zero-shot   the model trained only on the simulated annotations scores real reviews it has never seen
  B  in-domain   a model trained on real reviews, tested on reviews held out by *review* (never by row, because the
                 same review in another language would leak the answer)
The keyword lexicon is reported as a baseline. Neutral is not a class here, so the two-class score is used.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupShuffleSplit

from ..nlp import lexicon_sentiment
from ..nlp.models import TextClassifier
from ..nlp.preprocess import detect_language

LANG_NAMES = {
    "as": "Assamese", "bd": "Bodo", "bn": "Bengali", "gu": "Gujarati", "hi": "Hindi", "kn": "Kannada",
    "ml": "Malayalam", "mr": "Marathi", "or": "Odia", "pa": "Punjabi", "ta": "Tamil", "te": "Telugu",
    "ur": "Urdu", "en": "English (original)",
}  # fmt: skip
ATTRIBUTION = "IndicSentiment, AI4Bharat (CC0 1.0), https://huggingface.co/datasets/ai4bharat/IndicSentiment"
TWO = ["negative", "positive"]
SHORT = {"lexicon": "Keyword", "zero_shot": "TF-IDF simulated-only", "in_domain": "TF-IDF real", "tfidf_transfer": "TF-IDF English-only",
         "transformer": "Transformer real", "transformer_transfer": "Transformer English-only"}  # fmt: skip


def load(source: Path) -> pd.DataFrame:
    """One row per (review, language). `review_id` is shared by all translations of the same English review."""
    rows = []
    for f in sorted(Path(source).glob("data/*/*.json")):
        lang, split = f.stem, f.parent.name
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            lab = (r.get("LABEL") or "").strip().lower()
            en, ind = (r.get("ENGLISH REVIEW") or "").strip(), (r.get("INDIC REVIEW") or "").strip()
            if lab not in TWO or not en or not ind:
                continue
            rows.append({"review_id": hashlib.sha1(en.encode()).hexdigest()[:12], "language": lang, "split": split,
                         "category": r.get("GENERIC CATEGORIES") or r.get("CATEGORY") or "", "text": ind,
                         "english": en, "label": lab})  # fmt: skip
    if not rows:
        raise FileNotFoundError(
            f"no IndicSentiment json files under {source}/data (run scripts/fetch_indic_sentiment.py)"
        )
    return pd.DataFrame(rows)


def _two_class(model: TextClassifier, texts) -> np.ndarray:
    """Argmax over negative vs positive only (the simulated model also has a neutral class)."""
    p = model.predict_proba(texts)
    idx = [list(model.classes_).index(c) for c in TWO]
    return np.array(TWO)[p[:, idx].argmax(1)]


def _scores(df: pd.DataFrame, pred_col: str) -> dict:
    return {"n": int(len(df)), "accuracy": round(float(accuracy_score(df["label"], df[pred_col])), 4),
            "macro_f1": round(float(f1_score(df["label"], df[pred_col], average="macro", labels=TWO, zero_division=0)), 4)}  # fmt: skip


def _per_language(df: pd.DataFrame, cols: dict[str, str]) -> list[dict]:
    out = []
    for lang, g in df.groupby("language"):
        row = {"language": lang, "name": LANG_NAMES.get(lang, lang)}
        for key, col in cols.items():
            s = _scores(g, col)
            row[f"{key}_accuracy"], row[f"{key}_macro_f1"], row["n"] = s["accuracy"], s["macro_f1"], s["n"]
        out.append(row)
    return out


def romanise(text: str, lang: str) -> str | None:
    """Casual Latin spelling of Indian-script text, the way people type on a phone: ITRANS, then lower-cased so the long/short
    and retroflex distinctions collapse. Rule-based, so it is cleaner and more regular than real typing. None if unsupported."""
    try:
        from indic_transliteration import sanscript
    except ImportError:
        return None
    src = {"hi": "DEVANAGARI", "mr": "DEVANAGARI", "bd": "DEVANAGARI", "bn": "BENGALI", "as": "BENGALI", "gu": "GUJARATI",
           "kn": "KANNADA", "ml": "MALAYALAM", "or": "ORIYA", "pa": "GURMUKHI", "ta": "TAMIL", "te": "TELUGU"}.get(lang)  # fmt: skip
    if src is None:
        return None
    try:
        out = sanscript.transliterate(text, getattr(sanscript, src), sanscript.ITRANS).lower()
    except Exception:  # noqa: BLE001 - one odd string must not stop the experiment
        return None
    return out.replace("|", ".").replace("~n", "n").replace(".n", "n").replace("m'", "m").replace("^", "")


def romanised_experiment(df: pd.DataFrame, train_ids: set, seed: int = 42) -> dict | None:
    """How much does typing the same reviews in Latin letters hurt, and does training on both recover it?"""
    rom = df.copy()
    rom["text"] = [romanise(t, lang) for t, lang in zip(rom["text"], rom["language"])]
    rom = rom.dropna(subset=["text"])
    if rom.empty:
        return None
    tr_native, te_native = df[df["review_id"].isin(train_ids)], df[~df["review_id"].isin(train_ids)]
    tr_rom, te_rom = rom[rom["review_id"].isin(train_ids)], rom[~rom["review_id"].isin(train_ids)]
    te_native = te_native[te_native["language"].isin(te_rom["language"].unique())]

    def acc(model, te):
        return round(float(accuracy_score(te["label"], _two_class(model, te["text"].tolist()))), 4)

    native_only = TextClassifier(C=1.0, seed=seed).fit(tr_native["text"], tr_native["label"])
    both = pd.concat([tr_native, tr_rom])
    mixed = TextClassifier(C=1.0, seed=seed).fit(both["text"], both["label"])
    return {"languages": sorted(rom["language"].unique().tolist()), "test_rows": int(len(te_rom)),
            "example": {"native": str(df["text"].iloc[0]), "romanised": str(rom["text"].iloc[0])},
            "native_model_on_native": acc(native_only, te_native), "native_model_on_romanised": acc(native_only, te_rom),
            "mixed_model_on_romanised": acc(mixed, te_rom), "mixed_model_on_native": acc(mixed, te_native)}  # fmt: skip


def benchmark(
    source: Path, sim_data: Path | None, out: Path, seed: int = 42, log=print, encoder=None, encoder_name: str = ""
) -> dict:
    df = load(source)
    en = df.drop_duplicates("review_id").assign(language="en", text=lambda d: d["english"])
    full = pd.concat([df, en], ignore_index=True)
    log(f"loaded {len(df):,} reviews in {df['language'].nunique()} languages ({df['review_id'].nunique():,} distinct reviews)")  # fmt: skip

    # lexicon baseline (no neutral allowed: a neutral call counts as wrong)
    lex = lexicon_sentiment.predict(full["text"].tolist())
    full["lexicon"] = lex
    result: dict = {"attribution": ATTRIBUTION, "rows": int(len(df)), "reviews": int(df["review_id"].nunique()),
                    "languages": sorted(df["language"].unique().tolist())}  # fmt: skip
    cols = {"lexicon": "lexicon"}

    # A: zero-shot from the simulated annotations
    ann_path, fb_path = (Path(sim_data) / "annotations" / "annotations.csv", Path(sim_data) / "raw" / "feedback.csv") if sim_data else (None, None)  # fmt: skip
    if ann_path and ann_path.exists() and fb_path.exists():
        ann = pd.read_csv(ann_path).merge(pd.read_csv(fb_path)[["feedback_id", "feedback_text"]], on="feedback_id")
        sim_model = TextClassifier(C=1.0, seed=seed, use_lexicon=True).fit(ann["feedback_text"], ann["sentiment"])
        full["zero_shot"] = _two_class(sim_model, full["text"].tolist())
        cols["zero_shot"] = "zero_shot"
        result["zero_shot_trained_on"] = f"{len(ann):,} simulated annotations ({sim_data})"
        log("A zero-shot done")
    else:
        log(f"A skipped: no simulated data at {sim_data}")

    # B: in-domain, held out by review
    ids = df["review_id"].unique()
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
    tr_i, te_i = next(gss.split(ids, groups=ids))
    train_ids, test_ids = set(ids[tr_i]), set(ids[te_i])
    train = df[df["review_id"].isin(train_ids)]
    real_model = TextClassifier(C=1.0, seed=seed).fit(train["text"], train["label"])
    test = full[full["review_id"].isin(test_ids)].copy()
    test["in_domain"] = _two_class(real_model, test["text"].tolist())
    cols["in_domain"] = "in_domain"
    result["in_domain_split"] = {"train_reviews": len(train_ids), "test_reviews": len(test_ids), "train_rows": int(len(train))}  # fmt: skip
    log("B in-domain done")

    # C: cross-lingual transfer. Train on the English originals only, then score every Indian language.
    en_train = full[(full["language"] == "en") & full["review_id"].isin(train_ids)]
    tfidf_en = TextClassifier(C=1.0, seed=seed).fit(en_train["text"], en_train["label"])
    test["tfidf_transfer"] = _two_class(tfidf_en, test["text"].tolist())
    cols["tfidf_transfer"] = "tfidf_transfer"

    result["romanised"] = romanised_experiment(df, train_ids, seed)
    log("romanised experiment done" if result["romanised"] else "romanised skipped (pip install indic-transliteration)")

    # D: multilingual transformer embeddings (optional: needs sentence-transformers, or an injected encoder)
    if encoder is not None:
        from ..nlp.embed import EmbeddingClassifier

        emb = EmbeddingClassifier(encoder=encoder, seed=seed).fit(train["text"], train["label"])
        test["transformer"] = _two_class(emb, test["text"].tolist())
        emb_en = EmbeddingClassifier(encoder=encoder, seed=seed).fit(en_train["text"], en_train["label"])
        test["transformer_transfer"] = _two_class(emb_en, test["text"].tolist())
        cols["transformer"], cols["transformer_transfer"] = "transformer", "transformer_transfer"
        result["transformer_model"] = encoder_name or "custom encoder"
        log("D transformer done")

    # headline numbers on the held-out reviews only, so A, B and the lexicon are scored on identical rows
    test_idx = test.index
    if "zero_shot" in full:
        test["zero_shot"] = full.loc[test_idx, "zero_shot"]
    test["lexicon"] = full.loc[test_idx, "lexicon"]
    foreign = test[test["language"] != "en"]
    result["headline"] = {k: _scores(foreign, c) for k, c in cols.items()}
    result["per_language"] = _per_language(test, cols)
    # does script-based language detection agree with the file's language? (informational)
    sample = df.groupby("language").head(100)
    result["language_detection"] = {lang: round(float((sample.loc[sample["language"] == lang, "text"].map(lambda t: detect_language(t, fine=True)) == lang).mean()), 2) for lang in sorted(sample["language"].unique())}  # fmt: skip
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "benchmark.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "benchmark.md").write_text(render(result), encoding="utf-8")
    log(f"wrote {out / 'benchmark.md'}")
    return result


def render(r: dict) -> str:
    h = r["headline"]
    lines = ["# Real Indian-language sentiment benchmark", "",
             f"Data: {r['rows']:,} real reviews, {r['reviews']:,} distinct, {len(r['languages'])} languages. {r['attribution']}.", "",
             "Scores are on reviews held out of every model (split by review, so no translation leaks), two classes only.", "",
             "| Model | n | Accuracy | Macro-F1 |", "|---|---:|---:|---:|"]  # fmt: skip
    names = {"lexicon": "Keyword lexicon (baseline)", "zero_shot": "TF-IDF trained on simulated data only (zero-shot)",
             "in_domain": "TF-IDF trained on real reviews (in-domain)", "tfidf_transfer": "TF-IDF trained on English only, scored on Indian languages",
             "transformer": f"Multilingual transformer trained on real reviews ({r.get('transformer_model', '')})",
             "transformer_transfer": "Multilingual transformer trained on English only, scored on Indian languages"}  # fmt: skip
    order = ("lexicon", "zero_shot", "in_domain", "tfidf_transfer", "transformer", "transformer_transfer")
    for k in order:
        if k in h:
            lines.append(f"| {names[k]} | {h[k]['n']:,} | {h[k]['accuracy']:.3f} | {h[k]['macro_f1']:.3f} |")
    keys = [k for k in order if k in h]
    lines += ["", "## By language (held-out reviews, accuracy)", "", "| Language | n | " + " | ".join(SHORT[k] for k in keys) + " |", "|---|---:|" + "---:|" * len(keys)]  # fmt: skip
    for row in r["per_language"]:
        lines.append(
            f"| {row['name']} | {row['n']} | " + " | ".join(f"{row[k + '_accuracy']:.3f}" for k in keys) + " |"
        )
    rm = r.get("romanised")
    if rm:
        lines += ["", "## Romanised text (the same reviews typed in Latin letters)", "",
                  f"Rule-based romanisation of {len(rm['languages'])} languages ({rm['test_rows']:,} held-out rows). Example: {rm['example']['native']} -> {rm['example']['romanised']}", "",
                  "| Model | Native script | Romanised |", "|---|---:|---:|",
                  f"| Trained on native script only | {rm['native_model_on_native']:.3f} | {rm['native_model_on_romanised']:.3f} |",
                  f"| Trained on native + romanised | {rm['mixed_model_on_native']:.3f} | {rm['mixed_model_on_romanised']:.3f} |",
                  "", "Real romanised typing is messier than this rule-based version (spelling varies by writer), so treat the romanised scores as an upper bound."]  # fmt: skip
    lines += ["", "## Reading this honestly", "",
              "- The reviews are written in English and machine-translated plus human-checked into each language, not written natively.",
              "- Only positive/negative is labelled; there are no themes, dates, customers or orders, so this tests language and sentiment only.",
              "- The simulated-data model has never seen real text; a low zero-shot score is the expected, honest result and the reason real data matters.",
              "- English-only rows test cross-lingual transfer: a model that never saw an Indian word scores Indian text. TF-IDF cannot do this; a multilingual encoder can.",
              "- Languages written in the same script (Hindi, Marathi, Bodo) share vocabulary; per-language scores for them are not independent."]  # fmt: skip
    return "\n".join(lines) + "\n"
