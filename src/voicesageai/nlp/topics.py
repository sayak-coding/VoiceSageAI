"""Unsupervised theme discovery (NMF) over negative customer voice, plus recovery scoring against the answer key.

Discovery never sees a theme label. The answer key is used only in `score_recovery`, to ask: of the themes the
generator planted, how many did the unsupervised topics rediscover?
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

from .preprocess import normalize

# Words that carry no theme information in this domain (brand, politeness, generic complaint verbs).
_STOP = {"the", "a", "an", "is", "was", "and", "to", "of", "it", "i", "my", "me", "in", "for", "on", "this", "that",
         "with", "but", "hai", "hain", "ka", "ki", "ke", "ko", "se", "mein", "mera", "meri", "aur", "ye", "yeh",
         "tha", "thi", "ho", "hua", "gaya", "emo_neg", "emo_pos", "emo_neu", "emph", "insightretail", "order", "have",
         "are", "not", "so", "very", "get", "got", "bahut", "nahi", "से", "की", "का", "के", "में", "है", "को", "और", "ने",
         "पर", "यह", "था", "थी", "हो", "हूं", "मैं", "मेरा", "मेरी", "भी", "ही", "नहीं"}  # fmt: skip


def discover(texts, k: int = 100, seed: int = 42, top_terms: int = 8, ngram=(1, 2)):
    """Fit NMF on TF-IDF of the given texts. Returns (doc_topic matrix, topics table)."""
    norm = [normalize(t) for t in texts]
    vec = TfidfVectorizer(
        ngram_range=ngram, min_df=8, max_df=0.4, sublinear_tf=True, token_pattern=r"\S+", stop_words=list(_STOP)
    )
    X = vec.fit_transform(norm)
    k = max(2, min(k, X.shape[0] - 1, X.shape[1] - 1))  # a small dataset cannot support 100 topics
    nmf = NMF(n_components=k, init="nndsvd", random_state=seed, max_iter=400)
    W = nmf.fit_transform(X)
    terms = np.array(vec.get_feature_names_out())
    rows = [
        {"topic": i, "top_terms": ", ".join(terms[np.argsort(-nmf.components_[i])[:top_terms]]),
         "docs": int((W.argmax(1) == i).sum())}
        for i in range(k)
    ]  # fmt: skip
    return W, pd.DataFrame(rows)


def score_recovery(
    W: np.ndarray, true_theme: pd.Series, planted: list[str], min_purity: float = 0.5, min_docs: int = 15
) -> dict:
    """A planted theme is recovered if some topic is mostly that theme: purity >= min_purity with at least `min_docs`
    documents of the theme in it. Fragmenting one theme over several topics is fine; mixing it into others is not.
    Uses the answer key; evaluation only."""
    assign = W.argmax(1)
    t = true_theme.reset_index(drop=True)
    rows = []
    for theme in planted:
        best = (0.0, 0.0, -1)
        for k in np.unique(assign):
            m = assign == k
            n_t = int((t[m] == theme).sum())
            if n_t < min_docs:
                continue
            purity = n_t / m.sum()
            if purity > best[0]:
                best = (purity, n_t / max(1, int((t == theme).sum())), int(k))
        rows.append({"theme": theme, "topic": best[2], "purity": round(best[0], 3), "recall": round(best[1], 3),
                     "recovered": bool(best[0] >= min_purity)})  # fmt: skip
    df = pd.DataFrame(rows)
    return {"table": df, "recovered": int(df["recovered"].sum()), "total": len(df),
            "rate": round(float(df["recovered"].mean()), 3)}  # fmt: skip


def recovery_curve(
    texts, true_theme: pd.Series, planted: list[str], ks=(20, 40, 60, 100), seed: int = 42
) -> pd.DataFrame:
    """Planted-theme recovery as a function of the number of topics (short, templated, multilingual text fragments
    a theme over many topics, so coarse models under-recover; this table shows how many topics are needed)."""
    rows, seen = [], set()
    for k in ks:
        W, _ = discover(texts, k=k, seed=seed)
        if W.shape[1] in seen:  # capped to the same size as an earlier row on a small dataset
            continue
        seen.add(W.shape[1])
        r = score_recovery(W, true_theme, planted)
        rows.append({"topics": W.shape[1], "recovered": r["recovered"], "of": r["total"], "rate": r["rate"]})
    return pd.DataFrame(rows)
