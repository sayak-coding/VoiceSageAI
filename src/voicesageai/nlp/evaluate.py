"""Honest evaluation of the NLP layer against the generator's answer key (never used by product code)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from . import lexicon_sentiment
from .preprocess import detect_language, normalize

SENTIMENTS = ["negative", "neutral", "positive"]


def _f1(y, p) -> float:
    return round(float(f1_score(y, p, average="macro", labels=SENTIMENTS, zero_division=0)), 4)


def heldout_frame(
    pred: pd.DataFrame, feedback: pd.DataFrame, labels: pd.DataFrame, train_ids, train_texts
) -> pd.DataFrame:
    """Predictions joined to the key, restricted to rows the model never trained on."""
    m = pred.merge(feedback[["feedback_id", "feedback_text"]], on="feedback_id").merge(labels, on="feedback_id")
    m = m[~m["feedback_id"].isin(set(train_ids)) & ~m["is_spam"].astype(bool)].copy()
    seen = {normalize(t) for t in train_texts}
    m["unseen_text"] = ~m["feedback_text"].map(normalize).isin(seen)
    return m


def sentiment_report(h: pd.DataFrame) -> dict:
    y, p = h["true_sentiment"], h["sentiment"]
    out = {"n": len(h), "macro_f1": _f1(y, p), "accuracy": round(float(accuracy_score(y, p)), 4)}
    out["lexicon_macro_f1"] = _f1(y, lexicon_sentiment.predict(h["feedback_text"].tolist()))
    rows = []
    for lang, g in h.groupby("language"):
        rows.append({"slice": f"language={lang}", "n": len(g), "macro_f1": _f1(g["true_sentiment"], g["sentiment"])})
    for name, g in (("sarcastic", h[h["is_sarcastic"].astype(bool)]), ("unseen wording", h[h["unseen_text"]])):
        if len(g):
            rows.append({"slice": name, "n": len(g), "macro_f1": _f1(g["true_sentiment"], g["sentiment"])})
    out["slices"] = pd.DataFrame(rows)
    return out


def theme_report(h: pd.DataFrame) -> dict:
    ok = h["true_theme"] == h["theme"]
    sec = h["secondary_theme"].fillna("")
    two = ok | ((sec != "") & (sec == h["theme"])) | (h["true_theme"] == h["theme2"].fillna(""))
    return {"n": len(h), "accuracy": round(float(ok.mean()), 4),
            "macro_f1": round(float(f1_score(h["true_theme"], h["theme"], average="macro", zero_division=0)), 4),
            "top2_coverage": round(float((ok | two).mean()), 4)}  # fmt: skip


def confidence_buckets(h: pd.DataFrame) -> pd.DataFrame:
    """Calibration check: accuracy should rise with the model's own confidence, so a confidence floor is meaningful."""
    bins = pd.cut(h["sentiment_conf"], [0, 0.5, 0.7, 0.9, 1.0], include_lowest=True).astype(str)
    hit = (h["true_sentiment"] == h["sentiment"]).astype(float)
    g = hit.groupby(bins.to_numpy()).agg(n="size", accuracy="mean")
    out = g.reset_index(names="confidence")
    out["n"] = out["n"].astype(int)
    return out.round(3)


def challenge_report(sent_model, theme_model, challenge: pd.DataFrame) -> dict:
    """Independent, hand-written reviews: wording the training generator never produced."""
    ch = challenge.fillna("")
    p = sent_model.predict(ch["text"].tolist())
    out = {"n": len(ch), "sentiment_accuracy": round(float((np.array(p) == ch["sentiment"].values).mean()), 4),
           "lexicon_accuracy": round(float((np.array(lexicon_sentiment.predict(ch["text"].tolist())) == ch["sentiment"].values).mean()), 4)}  # fmt: skip
    t = ch[ch["theme"] != ""]
    out["theme_n"] = len(t)
    out["theme_accuracy"] = round(
        float((np.array(theme_model.predict(t["text"].tolist())) == t["theme"].values).mean()), 4
    )
    per = (
        ch.assign(pred=p)
        .groupby("language")
        .apply(lambda d: float((d["pred"] == d["sentiment"]).mean()), include_groups=False)
    )
    out["by_language"] = per.round(3).to_dict()
    return out


def language_report(feedback: pd.DataFrame, labels: pd.DataFrame) -> dict:
    m = feedback.merge(labels[["feedback_id", "language"]], on="feedback_id", suffixes=("", "_true"))
    det = m["feedback_text"].map(detect_language)
    return {"accuracy": round(float((det == m["language_true"]).mean()), 4), "n": len(m)}


def planted_visibility(nlp: pd.DataFrame, enriched: pd.DataFrame, planted: pd.DataFrame) -> pd.DataFrame:
    """Does the *predicted* theme share rise inside each planted issue's slice and window, versus the same slice outside it?"""
    d = enriched.merge(nlp[["feedback_id", "theme"]], on="feedback_id")
    d["month"] = d["year_month"]
    rows = []
    for _, p in planted.iterrows():
        s = d
        for col in ("category", "region", "channel"):
            if p[col] != "ALL":
                s = s[s[col] == p[col]]
        if p["sub_category"] != "ALL":
            s = s[s["sub_category"] == p["sub_category"]]
        inside = (s["month"] >= p["start_date"][:7]) & (s["month"] <= p["end_date"][:7])
        a, b = s[inside], s[~inside]
        pi = float((a["theme"] == p["theme"]).mean()) if len(a) else float("nan")
        po = float((b["theme"] == p["theme"]).mean()) if len(b) else float("nan")
        rows.append({"issue": p["issue_id"], "theme": p["theme"], "n_inside": len(a), "share_inside": round(pi * 100, 2),
                     "share_outside": round(po * 100, 2),
                     "lift": round(pi / po, 2) if po and po == po and po > 0 else float("nan")})  # fmt: skip
    return pd.DataFrame(rows)
