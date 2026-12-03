"""Rule-based sentiment baseline (no training data needed). Every learned model must beat this to be worth shipping."""

from __future__ import annotations

from . import lexicon_indic
from .preprocess import normalize

POS = {
    # English
    "great", "good", "excellent", "amazing", "love", "loved", "happy", "perfect", "awesome", "fantastic", "best", "quick",
    "fast", "recommend", "worth", "satisfied", "superb", "nice", "helpful", "smooth", "premium", "impressed", "thanks",
    # Hinglish
    "badhiya", "achha", "shaandar", "mast", "kamaal", "zabardast", "behtareen", "shukriya", "dhanyavaad", "jaldi", "sahi",
    "solid", "paisa", "vasool",
    # Hindi
    "बढ़िया", "शानदार", "अच्छा", "अच्छी", "बेहतरीन", "धन्यवाद", "तेज़", "जल्दी", "पसंद", "बेहतर", "उत्तम", "शुक्रिया",
}  # fmt: skip
NEG = {
    "bad", "poor", "worst", "terrible", "awful", "late", "delay", "delayed", "damaged", "broken", "defective", "fake",
    "refund", "waste", "disappointed", "disappointing", "horrible", "useless", "rude", "stale", "expired", "wrong", "crash",
    "crashed", "failed", "cheated", "ignored", "pathetic", "missing", "overcharged", "scam", "faulty", "cheap",
    "kharab", "bekaar", "ghatiya", "dhokha", "der", "toota", "tuta", "galat", "pareshan", "nirash", "bakwaas",
    "खराब", "बेकार", "घटिया", "धोखा", "देर", "टूटा", "गलत", "परेशान", "निराश", "बर्बाद", "ख़राब",
}  # fmt: skip
# Brazilian Portuguese (the real Olist reviews). Both accented and unaccented spellings: reviewers often drop accents.
POS |= {
    "ótimo", "otimo", "ótima", "otima", "excelente", "perfeito", "perfeita", "recomendo", "bom", "boa", "adorei",
    "gostei", "maravilhoso", "maravilhosa", "satisfeito", "satisfeita", "rápido", "rapido", "rápida", "rapida",
    "parabéns", "parabens", "obrigado", "obrigada", "lindo", "linda", "show", "superou", "ideal", "tranquilo",
}  # fmt: skip
NEG |= {
    "ruim", "péssimo", "pessimo", "péssima", "pessima", "horrível", "horrivel", "atrasou", "atraso", "atrasado",
    "demorou", "demora", "demorado", "quebrado", "quebrou", "defeito", "defeituoso", "errado", "errada", "decepcionado",
    "decepcionada", "decepção", "decepcao", "lixo", "falsificado", "falsificada", "reclamação", "reclamacao",
    "enganosa", "enganoso", "arrependido", "arrependida", "absurdo", "vergonha", "estragado", "vencido", "faltou",
    "danificado", "danificada", "problema", "problemas", "insatisfeito", "insatisfeita", "descaso", "nunca",
}  # fmt: skip
NEGATORS = {
    "not",
    "no",
    "never",
    "nahi",
    "na",
    "नहीं",
    "न",
    "mat",
    "don't",
    "didn't",
    "isn't",
    "wasn't",
    "without",
    "não",
    "nao",
    "nunca",
    "nem",
    "jamais",
    "sem",
} | set(lexicon_indic.NEGATORS)


def score(text: str) -> float:
    toks = normalize(text).split()
    s = 0.0
    for i, w in enumerate(toks):
        v = 1.0 if w in POS else -1.0 if w in NEG else lexicon_indic.polarity(w)
        if v and any(t in NEGATORS for t in toks[max(0, i - 3) : i + 3]):
            v = -0.8 * v  # "not good", "achha nahi", "अच्छा नहीं"
        s += v
    s += 0.5 * toks.count("emo_pos") - 0.5 * toks.count("emo_neg")
    return s


def predict(texts, pos_cut: float = 0.5, neg_cut: float = -0.5) -> list[str]:
    out = []
    for t in texts:
        s = score(t)
        out.append("positive" if s >= pos_cut else "negative" if s <= neg_cut else "neutral")
    return out


def features(texts) -> list[list[float]]:
    """Dense lexicon features for the learned model: bounded score, positive present, negative present."""
    out = []
    for tx in texts:
        s = score(tx)
        toks = set(normalize(tx).split())
        pol = [lexicon_indic.polarity(w) for w in toks]
        out.append(
            [
                max(-1.0, min(1.0, s / 3.0)),
                float(bool(toks & POS) or 1.0 in pol),
                float(bool(toks & NEG) or -1.0 in pol),
            ]
        )
    return out
