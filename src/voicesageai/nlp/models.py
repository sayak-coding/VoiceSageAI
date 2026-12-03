"""Trainable text models: TF-IDF (word + character n-grams) + logistic regression.

Why this and not a transformer: the text is short, code-mixed and noisy (typos, romanised Hindi, Devanagari).
Character n-grams absorb spelling variants for free, training takes seconds on a laptop, the model is inspectable
(top features per class), and it needs no GPU or model download. A transformer can be swapped in behind the same
`fit` / `predict_proba` interface later; see the model card.
"""

from __future__ import annotations

import hashlib

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer

from . import lexicon_sentiment
from .preprocess import normalize


def _lex(texts):
    return np.array(lexicon_sentiment.features(texts)) * LEX_WEIGHT


LEX_WEIGHT = 2.0


def _lex_names(transformer, input_features):
    return np.array(["lex_score", "lex_has_pos", "lex_has_neg"])


def make_features(use_lexicon: bool = False) -> FeatureUnion:
    extra = [("lex", FunctionTransformer(_lex, validate=False, feature_names_out=_lex_names))] if use_lexicon else []
    return FeatureUnion(
        extra
        + [
            (
                "word",
                TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True, token_pattern=r"\S+"),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True, max_features=150_000
                ),
            ),
        ]
    )


class TextClassifier:
    """fit(texts, labels) / predict_proba(texts) on normalised text. Deterministic."""

    def __init__(self, C: float = 1.0, seed: int = 42, use_lexicon: bool = False):
        self.C, self.seed, self.use_lexicon = C, seed, use_lexicon
        self.pipe = Pipeline(
            [
                ("features", make_features(use_lexicon)),
                ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=seed)),
            ]
        )

    def fit(self, texts, labels) -> TextClassifier:
        self.pipe.fit([normalize(t) for t in texts], list(labels))
        return self

    @property
    def classes_(self):
        return self.pipe.named_steps["clf"].classes_

    def predict_proba(self, texts) -> np.ndarray:
        return self.pipe.predict_proba([normalize(t) for t in texts])

    def predict(self, texts) -> list[str]:
        p = self.predict_proba(texts)
        return list(self.classes_[p.argmax(1)])

    def top_features(self, n: int = 8) -> dict[str, list[str]]:
        names = np.array(self.pipe.named_steps["features"].get_feature_names_out())
        coef = self.pipe.named_steps["clf"].coef_
        return {
            c: [str(x).split("__", 1)[-1] for x in names[np.argsort(-coef[i])[:n]]] for i, c in enumerate(self.classes_)
        }


def fingerprint(ids, *params) -> str:
    h = hashlib.sha256(",".join(sorted(map(str, ids))).encode() + repr(params).encode())
    return h.hexdigest()[:10]
