"""Aspect-level sentiment: "delivery was fast but packaging was bad" is one positive and one negative, not one neutral.

Method (deliberately simple and inspectable): split the review into clauses at contrast words ("but", "lekin", "लेकिन",
"কিন্তু" ...), sentence punctuation, and "and" between two full clauses; run the same theme and sentiment models used for
whole reviews on each clause; keep the clauses whose theme the model is sure about. A review that is really about one
thing stays one clause, so single-topic reviews score exactly as before.

    python -m voicesageai.nlp.aspects "Delivery was quick but the packaging was damaged"   # trains on data/ annotations

Limits: a clause is the unit, so two aspects joined without any marker stay together; a clause with no clear theme is
dropped rather than guessed; the models are the same TF-IDF ones, so a clause is only as well understood as a short review.
"""

from __future__ import annotations

import re

CONTRAST = [
    "but", "however", "although", "though", "yet", "whereas", "while", "except",  # English
    "lekin", "par", "magar", "parantu", "kintu", "phir bhi", "bas",  # romanised Hindi
    "लेकिन", "पर", "मगर", "परंतु", "किंतु", "पण", "मात्र",  # Hindi, Marathi
    "কিন্তু", "তবে", "ஆனால்", "కానీ", "అయితే", "પણ", "પરંતુ", "ಆದರೆ", "ಆದ್ರೆ", "പക്ഷേ", "ਪਰ", "କିନ୍ତୁ", "لیکن", "مگر",
    "mas", "porém", "porem", "contudo",  # Portuguese
]  # fmt: skip
AND = ["and", "aur", "और", "এবং", "आणि", "மற்றும்", "మరియు", "અને", "ಮತ್ತು", "ഒപ്പം", "ਅਤੇ", "ଏବଂ", "اور", "e"]
_BOUNDARY = re.compile(r"[.;!?\n।|]+")
_WORD = r"(?<![\w])(?:{})(?![\w])"
_CONTRAST_RE = re.compile(_WORD.format("|".join(re.escape(w) for w in sorted(CONTRAST, key=len, reverse=True))), re.I)
_AND_RE = re.compile(_WORD.format("|".join(re.escape(w) for w in AND)), re.I)
MIN_WORDS = 2


def _n(s: str) -> int:
    return len(re.findall(r"\w+", s))


def split_clauses(text: str) -> list[str]:
    """Clauses in reading order. Contrast words always split; 'and' splits only when both sides are at least 3 words."""
    out: list[str] = []
    for sentence in _BOUNDARY.split(str(text or "")):
        for part in _CONTRAST_RE.split(sentence):
            pieces = [part]
            bits = _AND_RE.split(part)
            if len(bits) > 1 and all(_n(b) >= 3 for b in bits):
                pieces = bits
            out += [p.strip(" ,:-–—") for p in pieces]
    out = [c for c in out if c]
    merged: list[str] = []
    for c in out:  # a fragment too short to judge belongs to its neighbour
        if _n(c) < MIN_WORDS and merged:
            merged[-1] += " " + c
        else:
            merged.append(c)
    if len(merged) > 1 and _n(merged[0]) < MIN_WORDS:
        merged[1] = merged[0] + " " + merged[1]
        merged = merged[1:]
    return merged or ([str(text).strip()] if str(text or "").strip() else [])


def analyze(
    text: str, sentiment_model, theme_model, min_theme_conf: float = 0.2, neutral_themes=("general_neutral",)
) -> list[dict]:
    """One dict per clause whose theme is clear: clause, theme, theme_conf, sentiment, sentiment_conf."""
    clauses = split_clauses(text)
    if not clauses:
        return []
    ps, pt = sentiment_model.predict_proba(clauses), theme_model.predict_proba(clauses)
    rows = []
    for i, c in enumerate(clauses):
        ti, si = int(pt[i].argmax()), int(ps[i].argmax())
        theme = str(theme_model.classes_[ti])
        if pt[i][ti] < min_theme_conf or theme in neutral_themes:
            continue
        rows.append({"clause": c, "theme": theme, "theme_conf": round(float(pt[i][ti]), 3),
                     "sentiment": str(sentiment_model.classes_[si]), "sentiment_conf": round(float(ps[i][si]), 3)})  # fmt: skip
    if len(clauses) > 1 and not rows:  # nothing clear at clause level: fall back to the whole review
        whole = str(text)
        ps, pt = sentiment_model.predict_proba([whole]), theme_model.predict_proba([whole])
        rows.append({"clause": whole, "theme": str(theme_model.classes_[int(pt[0].argmax())]), "theme_conf": round(float(pt[0].max()), 3),
                     "sentiment": str(sentiment_model.classes_[int(ps[0].argmax())]), "sentiment_conf": round(float(ps[0].max()), 3)})  # fmt: skip
    return rows


def _train_from_data(data: str = "data"):
    import pandas as pd

    from .run import train

    fb = pd.read_csv(f"{data}/raw/feedback.csv", keep_default_na=False)
    ann = pd.read_csv(f"{data}/annotations/annotations.csv")
    sent, theme, _ = train(fb, ann)
    return sent, theme


def evaluate(sentiment_model, theme_model, path=None) -> dict:
    """Score `analyze` against the hand-written challenge set, and compare with one label per whole review."""
    import pandas as pd

    from ..contracts import contract_path

    df = pd.read_csv(path or contract_path("aspect_challenge_set.csv"), keep_default_na=False)
    tp = fp = fn = whole_tp = whole_fp = 0
    split_ok = n_mixed = 0
    for _, r in df.iterrows():
        gold = {tuple(x.split(":")) for x in r["aspects"].split("|")}
        got = {(a["theme"], a["sentiment"]) for a in analyze(r["text"], sentiment_model, theme_model)}
        tp, fp, fn = tp + len(gold & got), fp + len(got - gold), fn + len(gold - got)
        w = analyze_whole(r["text"], sentiment_model, theme_model)
        whole_tp, whole_fp = whole_tp + len(gold & w), whole_fp + len(w - gold)
        if len({s for _, s in gold}) > 1:
            n_mixed += 1
            split_ok += {s for _, s in got} >= {s for _, s in gold}
    gold_n = tp + fn
    prec, rec = tp / max(1, tp + fp), tp / max(1, gold_n)
    wp, wr = whole_tp / max(1, whole_tp + whole_fp), whole_tp / max(1, gold_n)
    f = lambda p, r: round(2 * p * r / (p + r), 3) if p + r else 0.0  # noqa: E731
    return {"reviews": int(len(df)), "gold_aspects": gold_n,
            "aspect_level": {"precision": round(prec, 3), "recall": round(rec, 3), "f1": f(prec, rec)},
            "whole_review_baseline": {"precision": round(wp, 3), "recall": round(wr, 3), "f1": f(wp, wr)},
            "mixed_reviews": n_mixed, "mixed_reviews_with_both_polarities_found": int(split_ok)}  # fmt: skip


def analyze_whole(text, sentiment_model, theme_model) -> set:
    """The pre-existing behaviour: one theme and one sentiment for the whole review."""
    return {(str(theme_model.classes_[int(theme_model.predict_proba([text])[0].argmax())]),
             str(sentiment_model.classes_[int(sentiment_model.predict_proba([text])[0].argmax())]))}  # fmt: skip


def main(argv=None) -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Aspect-level sentiment for one review")
    ap.add_argument("text", help="the review, or the word  evaluate  to score the challenge set")
    ap.add_argument("--data", default="data")
    a = ap.parse_args(argv)
    sent, theme = _train_from_data(a.data)
    if a.text == "evaluate":
        print(json.dumps(evaluate(sent, theme), indent=1))
        return 0
    print(json.dumps(analyze(a.text, sent, theme), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
