"""Statistical language identification for Indian-language text, trained on real reviews (IndicSentiment, CC0).

Script rules cannot tell Hindi from Marathi or Bodo (all Devanagari), or Bengali from Assamese (one script), and are weak on
short text. This is a small character n-gram model: hashed 1 to 3 character n-grams feeding a multinomial logistic
regression. Weights are stored as plain arrays in `langid_model.npz` next to this file (no pickle, no version lock),
so inference needs only numpy and scikit-learn's stateless HashingVectorizer.

    python -m voicesageai.nlp.langid train  --source data_real/india_source     # fit, report held-out accuracy, save
    python -m voicesageai.nlp.langid check "यह उत्पाद बहुत अच्छा है"

`predict(text, among=None)` restricts the answer to the languages the caller can use, so the pipeline's contract (which has
no Assamese or Bodo) never receives a label it cannot store.
"""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

MODEL = Path(__file__).with_name("langid_model.npz")
N_FEATURES = 2**15


def _vec() -> HashingVectorizer:
    return HashingVectorizer(
        analyzer="char_wb", ngram_range=(1, 3), n_features=N_FEATURES, alternate_sign=False, norm="l2"
    )


@lru_cache(maxsize=1)
def _load(path: str = str(MODEL)):
    if not Path(path).exists():
        return None
    z = np.load(path, allow_pickle=False)
    return z["classes"].tolist(), z["coef"].astype(np.float32), z["intercept"].astype(np.float32)


def available() -> bool:
    return _load() is not None


def proba(texts, among=None) -> tuple[list[str], np.ndarray]:
    m = _load()
    if m is None:
        raise FileNotFoundError(
            "langid_model.npz missing: run  python -m voicesageai.nlp.langid train --source <IndicSentiment>"
        )
    classes, coef, intercept = m
    keep = [i for i, c in enumerate(classes) if among is None or c in among]
    x = _vec().transform(list(texts))
    z = x @ coef[keep].T + intercept[keep]
    z = z - z.max(1, keepdims=True)
    p = np.exp(z)
    return [classes[i] for i in keep], p / p.sum(1, keepdims=True)


def predict(text: str, among=None) -> str:
    names, p = proba([text], among)
    return names[int(p[0].argmax())]


def train(source: Path, out: Path = MODEL, seed: int = 42, log=print) -> dict:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import GroupShuffleSplit

    from ..realdata.indic import load

    df = load(source)
    ids = df["review_id"].unique()
    tr, te = next(GroupShuffleSplit(1, test_size=0.2, random_state=seed).split(ids, groups=ids))
    train_ids = set(ids[tr])
    mask = df["review_id"].isin(train_ids)
    vec = _vec()
    clf = LogisticRegression(C=20.0, max_iter=300, random_state=seed)
    clf.fit(vec.transform(df.loc[mask, "text"]), df.loc[mask, "language"])
    test = df[~mask]
    pred = clf.predict(vec.transform(test["text"]))
    per = {lang: round(float(accuracy_score(g["language"], pred[test["language"].to_numpy() == lang])), 3) for lang, g in test.groupby("language")}  # fmt: skip
    short = test["text"].str.split().str.len() <= 6
    rep = {"held_out_rows": int(len(test)), "accuracy": round(float(accuracy_score(test["language"], pred)), 4),
           "short_text_accuracy": round(float(accuracy_score(test.loc[short, "language"], pred[short.to_numpy()])), 4) if short.any() else None,
           "short_text_rows": int(short.sum()), "per_language": per}  # fmt: skip
    log(json.dumps(rep, indent=1))
    clf.fit(vec.transform(df["text"]), df["language"])  # final model uses every review
    np.savez_compressed(
        out,
        classes=np.array(clf.classes_, dtype="U8"),
        coef=clf.coef_.astype(np.float16),
        intercept=clf.intercept_.astype(np.float32),
    )
    _load.cache_clear()
    log(f"saved {out} ({Path(out).stat().st_size / 1e6:.1f} MB)")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Indian-language identification model")
    ap.add_argument("command", choices=["train", "check"])
    ap.add_argument("text", nargs="?")
    ap.add_argument("--source", default="data_real/india_source")
    a = ap.parse_args(argv)
    if a.command == "train":
        train(Path(a.source))
    else:
        print(predict(a.text or ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
