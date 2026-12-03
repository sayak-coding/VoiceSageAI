"""Simulated human annotation: the labelled sample a real project would buy from annotators.

Draws a stratified sample of feedback, takes the generator's labels for it, then adds realistic annotator noise
(a share of sentiment and theme labels flipped). The NLP code trains ONLY on the file written here; the full
answer key is used afterwards, for scoring on items the model never saw.

    python -m voicesageai.nlp.annotate --truth data/ground_truth --out data/annotations --n 4000 --noise 0.04
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SENTIMENTS = ["positive", "neutral", "negative"]


def make_annotations(labels: pd.DataFrame, n: int = 4000, noise: float = 0.04, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pool = labels[~labels["is_spam"].astype(bool) & labels["true_theme"].notna()].copy()
    pool = pool[~pool["feedback_id"].str.startswith(("F08", "F09"))]  # injected spam / near-duplicate ids
    # stratify by theme with a floor, so rare themes (app crash, checkout bug) are represented
    per_theme = max(30, n // pool["true_theme"].nunique() // 2)
    parts = [g.sample(min(len(g), per_theme), random_state=seed) for _, g in pool.groupby("true_theme")]
    got = pd.concat(parts)
    rest = pool.drop(got.index)
    # ... and by language with a floor, so the smaller languages (Odia, Punjabi, Urdu ...) are not drowned out
    if "language" in pool.columns:
        floor = max(150, n // pool["language"].nunique() // 3)
        for _, g in rest.groupby("language"):
            have = int((got["language"] == g["language"].iloc[0]).sum())
            if have < floor:
                got = pd.concat([got, g.sample(min(len(g), floor - have), random_state=seed)])
        rest = pool.drop(got.index)
    got = pd.concat([got, rest.sample(min(max(n - len(got), 0), len(rest)), random_state=seed)])
    out = got[["feedback_id", "true_sentiment", "true_theme"]].rename(
        columns={"true_sentiment": "sentiment", "true_theme": "theme"}
    )
    themes = sorted(pool["true_theme"].unique())
    flip_s = rng.random(len(out)) < noise
    flip_t = rng.random(len(out)) < noise
    out.loc[out.index[flip_s], "sentiment"] = [
        rng.choice([s for s in SENTIMENTS if s != cur]) for cur in out.loc[out.index[flip_s], "sentiment"]
    ]
    out.loc[out.index[flip_t], "theme"] = [
        rng.choice([t for t in themes if t != cur]) for cur in out.loc[out.index[flip_t], "theme"]
    ]
    return out.reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Create the simulated annotation sample")
    ap.add_argument("--truth", default="data/ground_truth")
    ap.add_argument("--out", default="data/annotations")
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--noise", type=float, default=0.04, help="share of labels the annotators get wrong")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(argv)
    labels = pd.read_csv(Path(a.truth) / "feedback_labels.csv")
    ann = make_annotations(labels, a.n, a.noise, a.seed)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    ann.to_csv(Path(a.out) / "annotations.csv", index=False)
    print(f"wrote {len(ann):,} annotations to {Path(a.out) / 'annotations.csv'} (noise {a.noise:.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
