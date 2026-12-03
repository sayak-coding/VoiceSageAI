"""Multilingual transformer features behind the same interface as `models.TextClassifier`.

A frozen multilingual encoder (default `intfloat/multilingual-e5-small`, 100 languages including Hindi, Bengali, Tamil,
Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia, Assamese and Urdu) turns each text into a vector; a logistic
regression on top is trained exactly like the TF-IDF model. No GPU and no fine-tuning: embedding 10,000 short reviews takes
a few minutes on a laptop CPU. Because the encoder maps the same meaning in different languages to nearby vectors, a model
trained on English can score Hindi (cross-lingual transfer), which TF-IDF cannot do at all.

It is an optional dependency: `pip install sentence-transformers` (pulls in PyTorch, about 200 MB). The first use downloads
the encoder (about 470 MB) from Hugging Face and caches it. Nothing in the pipeline imports this module unless asked.

`encoder` can be any callable list[str] -> 2-D array; the tests pass a small fake one, so the class itself is tested
without downloading a model.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

DEFAULT_MODEL = "intfloat/multilingual-e5-small"


def sentence_encoder(name: str = DEFAULT_MODEL, batch_size: int = 64, prefix: str | None = None):
    """Build an encoder from sentence-transformers. E5 models expect a 'query: ' prefix; others take none."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as err:
        raise ImportError("pip install sentence-transformers  (needed only for the transformer option)") from err
    model = SentenceTransformer(name)
    pre = ("query: " if "e5" in name.lower() else "") if prefix is None else prefix

    def encode(texts) -> np.ndarray:
        return np.asarray(model.encode([pre + str(t) for t in texts], batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False))  # fmt: skip

    return encode


class EmbeddingClassifier:
    """fit(texts, labels) / predict_proba(texts) / predict(texts) / classes_, like TextClassifier. Raw text, no normalise()."""

    def __init__(self, encoder=None, C: float = 4.0, seed: int = 42, model_name: str = DEFAULT_MODEL):
        self.encoder = encoder or sentence_encoder(model_name)
        self.clf = LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=seed)

    def _x(self, texts) -> np.ndarray:
        return np.asarray(self.encoder(list(texts)))

    def fit(self, texts, labels) -> EmbeddingClassifier:
        self.clf.fit(self._x(texts), list(labels))
        return self

    @property
    def classes_(self):
        return self.clf.classes_

    def predict_proba(self, texts) -> np.ndarray:
        return self.clf.predict_proba(self._x(texts))

    def predict(self, texts) -> list[str]:
        return list(self.classes_[self.predict_proba(texts).argmax(1)])


class CachedEncoder:
    """Embeds each distinct text once. Training, calibration and scoring all see the same texts, so this saves most of the work."""

    def __init__(self, encoder, store: str | os.PathLike | None = None, name: str = ""):
        """`store` is an optional SQLite file that remembers embeddings between runs, so a daily refresh only embeds reviews it has
        not seen before. The key is a hash of the model name and the text; the text itself is not stored."""
        self.encoder, self.cache, self.store, self.name = encoder, {}, store, name
        self.hits = self.computed = 0

    @staticmethod
    def _key(name: str, text: str) -> str:
        return hashlib.sha1(f"{name}\x00{text}".encode()).hexdigest()

    def _db(self):
        Path(self.store).parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(self.store, timeout=30)
        c.execute("CREATE TABLE IF NOT EXISTS emb (k TEXT PRIMARY KEY, dim INTEGER, v BLOB)")
        return c

    def __call__(self, texts) -> np.ndarray:
        texts = [str(t) for t in texts]
        missing = list(dict.fromkeys(t for t in texts if t not in self.cache))
        if missing and self.store:
            c = self._db()
            try:
                for i in range(0, len(missing), 500):
                    chunk = missing[i : i + 500]
                    keys = {self._key(self.name, t): t for t in chunk}
                    rows = c.execute(
                        f"SELECT k, v FROM emb WHERE k IN ({','.join('?' * len(keys))})", list(keys)
                    ).fetchall()
                    for k, blob in rows:
                        self.cache[keys[k]] = np.frombuffer(blob, dtype=np.float32)
                        self.hits += 1
            finally:
                c.close()
            missing = [t for t in missing if t not in self.cache]
        if missing:
            new = np.asarray(self.encoder(missing), dtype=np.float32)
            for t, v in zip(missing, new):
                self.cache[t] = v
            self.computed += len(missing)
            if self.store:
                c = self._db()
                try:
                    with c:
                        c.executemany("INSERT OR REPLACE INTO emb (k, dim, v) VALUES (?, ?, ?)",
                                      [(self._key(self.name, t), len(v), v.tobytes()) for t, v in zip(missing, new)])  # fmt: skip
                finally:
                    c.close()
        return np.array([self.cache[t] for t in texts]) if texts else np.zeros((0, 1))


class HybridClassifier:
    """The transformer for the languages it handles well, TF-IDF for the rest. Same interface as TextClassifier.

    Routing is decided from data, not by hand: `fit` holds out 20% of the training rows, scores both models per detected
    language, and sends a language to TF-IDF when TF-IDF is better by at least `margin` (and by at least `min_rows` reviews) on at least `min_n` held-out rows.
    `always_fallback` (default Bodo, which the encoder does not cover) goes to TF-IDF regardless. Both models are then refit
    on every row. `routes` records what was decided and why.
    """

    def __init__(
        self,
        primary,
        fallback,
        lang_fn=None,
        always_fallback=("bd",),
        margin: float = 0.02,
        min_n: int = 30,
        min_rows: int = 3,
        seed: int = 42,
    ):
        from .preprocess import detect_language

        self.primary, self.fallback, self.seed = primary, fallback, seed
        self.lang_fn = lang_fn or (lambda t: detect_language(t, fine=True))
        self.always, self.margin, self.min_n, self.min_rows = set(always_fallback), margin, min_n, min_rows
        self.to_fallback: set[str] = set(always_fallback)
        self.routes: list[dict] = []

    def fit(self, texts, labels) -> HybridClassifier:
        texts, labels = list(texts), np.asarray(list(labels))
        rng = np.random.default_rng(self.seed)
        idx = rng.permutation(len(texts))
        cut = int(len(texts) * 0.8)
        tr, te = idx[:cut], idx[cut:]
        self.routes = []
        if len(te) >= self.min_n:
            # shallow copies: the calibration fits must not disturb the final models, which are refit on every row below
            a = self.primary.__class__.__new__(self.primary.__class__)
            a.__dict__.update(self.primary.__dict__)
            a.fit([texts[i] for i in tr], labels[tr])
            b = self.fallback.__class__.__new__(self.fallback.__class__)
            b.__dict__.update(self.fallback.__dict__)
            b.fit([texts[i] for i in tr], labels[tr])
            held = [texts[i] for i in te]
            pa, pb = np.array(a.predict(held)), np.array(b.predict(held))
            langs = np.array([self.lang_fn(t) for t in held])
            for lang in sorted(set(langs)):
                m = langs == lang
                n = int(m.sum())
                acc_p, acc_f = float((pa[m] == labels[te][m]).mean()), float((pb[m] == labels[te][m]).mean())
                rows_better = int(
                    round((acc_f - acc_p) * n)
                )  # a 2-point gap on 43 rows is one review: noise, not a reason to switch
                use_fb = lang in self.always or (
                    n >= self.min_n and acc_f - acc_p >= self.margin and rows_better >= self.min_rows
                )
                self.routes.append({"language": lang, "held_out_rows": n, "transformer_accuracy": round(acc_p, 3),
                                    "tfidf_accuracy": round(acc_f, 3), "route": "tfidf" if use_fb else "transformer"})  # fmt: skip
            self.to_fallback = self.always | {r["language"] for r in self.routes if r["route"] == "tfidf"}
        self.primary.fit(texts, labels)
        self.fallback.fit(texts, labels)
        return self

    @property
    def classes_(self):
        return self.primary.classes_

    @property
    def pipe(self):  # callers that inspect the TF-IDF vocabulary or features
        return self.fallback.pipe

    def top_features(self, n: int = 8):
        return self.fallback.top_features(n)

    def predict_proba(self, texts) -> np.ndarray:
        texts = list(texts)
        out = np.zeros((len(texts), len(self.classes_)))
        fb = np.array([self.lang_fn(t) in self.to_fallback for t in texts], dtype=bool)
        if (~fb).any():
            out[~fb] = self.primary.predict_proba([t for t, f in zip(texts, fb) if not f])
        if fb.any():
            out[fb] = self.fallback.predict_proba([t for t, f in zip(texts, fb) if f])
        return out

    def predict(self, texts) -> list[str]:
        return list(self.classes_[self.predict_proba(texts).argmax(1)])


def configured_mode() -> tuple[str, str]:
    """('transformer', <model name>) by default; ('tfidf', '') only when VOICESAGE_NLP_MODEL=tfidf.
    Accepts unset | transformer | transformer:<name> | tfidf. The pipeline falls back to TF-IDF by itself where the transformer fails."""
    v = os.environ.get("VOICESAGE_NLP_MODEL", "transformer").strip()
    if v.lower() == "tfidf":
        return "tfidf", ""
    return "transformer", (v.split(":", 1)[1].strip() if ":" in v else DEFAULT_MODEL)


def set_mode_from_cli(model: str | None, encoder: str | None = None) -> None:
    """--nlp-model tfidf|transformer [--nlp-encoder NAME]: sets VOICESAGE_NLP_MODEL for this process and the ones it starts."""
    if model == "transformer":
        os.environ["VOICESAGE_NLP_MODEL"] = "transformer" + (f":{encoder}" if encoder else "")
    elif model == "tfidf":
        os.environ["VOICESAGE_NLP_MODEL"] = "tfidf"


_ENCODERS: dict[str, CachedEncoder] = {}


def shared_encoder(name: str) -> CachedEncoder:
    if name not in _ENCODERS:
        folder = os.environ.get("VOICESAGE_EMBED_CACHE")
        store = Path(folder) / ("embeddings_" + re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".sqlite") if folder else None
        _ENCODERS[name] = CachedEncoder(sentence_encoder(name), store, name)
    return _ENCODERS[name]
