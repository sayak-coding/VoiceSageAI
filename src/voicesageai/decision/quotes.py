"""Retrieval of real customer quotes: the evidence behind a number, found by theme, by slice, or by a free-text question.

Two ways to look things up over the same corpus of anonymised feedback text:
  * words      TF-IDF cosine similarity on the project's normalised text (always available, offline, works for any language the
               model was trained on, but matches only shared words);
  * meaning    multilingual embeddings (the same encoder as the transformer text model); "late parcel" then finds "डिलीवरी में देरी".
               Used when `quote_embeddings.npz` exists next to the run (written by the pipeline when the transformer is active)
               and the encoder can be loaded; otherwise the word index answers, and the result says which one was used.

Selection is not just "most similar": quotes are chosen by maximal marginal relevance (relevance minus similarity to quotes already
chosen), and near-identical texts are collapsed, so five quotes are five different voices. No customer identifier is ever returned;
texts are the PII-masked clean text.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize as l2

from ..nlp.models import make_features
from ..nlp.preprocess import normalize as norm_text

SQL = """
SELECT e.feedback_id, e.date, e.region, e.channel, e.category, e.feedback_text AS text, e.rating,
       n.theme, n.sentiment, n.language_detected AS language
FROM v_feedback_enriched e JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id
WHERE e.feedback_text IS NOT NULL AND LENGTH(TRIM(e.feedback_text)) > 0
"""
EMB_FILE = "quote_embeddings.npz"
PUBLIC = ["feedback_id", "text", "theme", "sentiment", "language", "date", "region", "channel", "category", "rating"]


def load_corpus(wh) -> pd.DataFrame:
    """`wh` is a Warehouse (query) or the API's Db (rows)."""
    d = wh.query(SQL) if hasattr(wh, "query") else pd.DataFrame(wh.rows(SQL))
    d["date"] = pd.to_datetime(d["date"]).dt.date.astype(str)
    d["key"] = d["text"].map(norm_text)
    return d.reset_index(drop=True)


class QuoteIndex:
    def __init__(self, corpus: pd.DataFrame, embeddings: np.ndarray | None = None, encoder=None):
        self.df = corpus.reset_index(drop=True)
        self.dense = embeddings is not None and encoder is not None
        self.encoder = encoder
        if self.dense:
            self.X = np.asarray(embeddings, dtype=np.float32)
            self.X = self.X / np.maximum(np.linalg.norm(self.X, axis=1, keepdims=True), 1e-9)
            self.vec = None
        else:
            self.vec = make_features(False)
            self.X = l2(self.vec.fit_transform(self.df["key"]))

    @property
    def method(self) -> str:
        return "meaning (multilingual embeddings)" if self.dense else "words (TF-IDF)"

    def _query_vec(self, q: str):
        if self.dense:
            v = np.asarray(self.encoder([q]), dtype=np.float32)
            return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        return l2(self.vec.transform([norm_text(q)]))

    def _sims(self, rows: np.ndarray, q: str | None) -> np.ndarray:
        sub = self.X[rows]
        if q:
            qv = self._query_vec(q)
            s = sub @ qv.T
            return np.asarray(s.todense() if hasattr(s, "todense") else s).ravel()
        centroid = sub.mean(axis=0)
        centroid = np.asarray(centroid).reshape(1, -1)
        centroid = centroid / max(float(np.linalg.norm(centroid)), 1e-9)
        s = sub @ centroid.T
        return np.asarray(s.todense() if hasattr(s, "todense") else s).ravel()

    def find(self, query: str | None = None, *, theme=None, sentiment=None, region=None, channel=None, category=None,
             language=None, since=None, until=None, allowed_themes=None, k: int = 5, lam: float = 0.7) -> dict:  # fmt: skip
        """Up to k diverse quotes. Without `query` the quotes are the most representative of the filtered set."""
        d = self.df
        m = np.ones(len(d), dtype=bool)
        for col, val in (("theme", theme), ("sentiment", sentiment), ("region", region), ("channel", channel), ("category", category),
                         ("language", language)):  # fmt: skip
            if val:
                m &= (d[col] == val).to_numpy()
        if allowed_themes is not None:
            m &= d["theme"].isin(list(allowed_themes)).to_numpy()
        if since:
            m &= (d["date"] >= str(since)).to_numpy()
        if until:
            m &= (d["date"] <= str(until)).to_numpy()
        rows = np.where(m)[0]
        out = {"method": self.method, "matched": int(len(rows)), "quotes": []}
        if not len(rows):
            return out
        sims = self._sims(rows, (query or "").strip() or None)
        order = np.argsort(-sims)
        seen, picked = set(), []
        for i in order[: max(200, k * 40)]:  # candidate pool: top relevance, then diversify
            key = d["key"].iat[rows[i]]
            if key in seen:
                continue
            seen.add(key)
            picked.append(i)
        chosen: list[int] = []
        while picked and len(chosen) < k:
            if not chosen:
                best = picked[0]
            else:
                cs = self.X[rows[chosen]]
                best, best_score = None, -1e9
                for i in picked[:100]:
                    sim_sel = self.X[rows[i]] @ cs.T
                    sim_sel = float(np.max(sim_sel.todense() if hasattr(sim_sel, "todense") else sim_sel))
                    score = lam * float(sims[i]) - (1 - lam) * sim_sel
                    if score > best_score:
                        best, best_score = i, score
            chosen.append(best)
            picked.remove(best)
        for i in chosen:
            r = d.iloc[rows[i]]
            q = {c: (None if pd.isna(r[c]) else r[c]) for c in PUBLIC}
            q["score"] = round(float(sims[i]), 3)
            out["quotes"].append(q)
        return out


def load_index(wh, run_dir: Path | None = None, encoder_factory=None) -> QuoteIndex:
    """Build the index for a warehouse; use stored embeddings when present and an encoder can be loaded."""
    corpus = load_corpus(wh)
    emb_path = Path(run_dir) / EMB_FILE if run_dir else None
    if emb_path is not None and emb_path.exists():
        try:
            z = np.load(emb_path, allow_pickle=False)
            ids = z["ids"].astype(str).tolist()
            enc = (encoder_factory or _default_encoder)(str(z["model"]))
            pos = {f: i for i, f in enumerate(ids)}
            keep = corpus["feedback_id"].map(pos)
            ok = keep.notna()
            if ok.mean() > 0.95:
                corpus = corpus[ok].reset_index(drop=True)
                return QuoteIndex(corpus, z["vectors"][keep[ok].astype(int).to_numpy()], enc)
        except Exception:  # noqa: BLE001 - the word index is always a valid answer
            pass
    return QuoteIndex(corpus)


def _default_encoder(name: str):
    from ..nlp.embed import sentence_encoder

    return sentence_encoder(name)


def save_embeddings(corpus: pd.DataFrame, encoder, model_name: str, run_dir: Path) -> Path:
    """Called by the pipeline when the transformer is active: embed every distinct text once and store float16 vectors."""
    vec = np.asarray(encoder(corpus["text"].tolist()), dtype=np.float32)
    path = Path(run_dir) / EMB_FILE
    np.savez_compressed(
        path,
        ids=corpus["feedback_id"].astype(str).to_numpy(),
        vectors=vec.astype(np.float16),
        model=np.array(model_name),
    )
    return path
