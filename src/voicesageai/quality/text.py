"""Pure text-repair and detection helpers (no pandas, fully unit-testable)."""

from __future__ import annotations

import html
import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Indian mobile: optional +91/0 prefix, then 10 digits starting 6-9, optional single space/dash after 5 digits.
PHONE_RE = re.compile(r"(?<![\d@])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z]{2,8});")
WS_RE = re.compile(r"\s+")

_TYPO = {
    "‘": "'", "’": "'", "‚": "'", "“": '"', "”": '"', "„": '"',
    "–": "-", "—": "-", "−": "-", " ": " ", "​": "",
}  # fmt: skip
_TYPO_TABLE = str.maketrans(_TYPO)


_CONT = "".join(bytes([b]).decode("cp1252", errors="ignore") for b in range(0x80, 0xC0))
_LEAD = "".join(bytes([b]).decode("cp1252", errors="ignore") for b in range(0xC2, 0xF5))
MOJIBAKE_SEQ = re.compile(f"[{re.escape(_LEAD)}][{re.escape(_CONT)}]{{1,3}}")


def has_mojibake(s: str) -> bool:
    return bool(MOJIBAKE_SEQ.search(s))


def _fix_seq(m: re.Match) -> str:
    try:
        return m.group(0).encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return m.group(0)


def fix_mojibake(s: str) -> str:
    """Reverse UTF-8-read-as-cp1252 damage ('â€™' -> '’') sequence by sequence.

    Working per sequence (not on the whole string) keeps mixed text intact, e.g. Devanagari next to 'â€“'.
    """
    return MOJIBAKE_SEQ.sub(_fix_seq, s) if has_mojibake(s) else s


def has_entities(s: str) -> bool:
    return bool(ENTITY_RE.search(s))


def unescape_html(s: str) -> str:
    return html.unescape(s) if has_entities(s) else s


def normalize_whitespace(s: str) -> str:
    return WS_RE.sub(" ", s).strip()


def normalize_typography(s: str) -> str:
    """Curly quotes/dashes -> ASCII so downstream tokenisers and lexicons see one form."""
    return s.translate(_TYPO_TABLE)


def clean_text(s: str) -> str:
    return normalize_whitespace(normalize_typography(unescape_html(fix_mojibake(s))))


def mask_pii(s: str, phone: str = "[PHONE]", email: str = "[EMAIL]") -> tuple[str, list[str]]:
    kinds: list[str] = []
    if EMAIL_RE.search(s):
        s = EMAIL_RE.sub(email, s)
        kinds.append("email")
    if PHONE_RE.search(s):
        s = PHONE_RE.sub(phone, s)
        kinds.append("phone")
    return s, kinds


def has_pii(s: str) -> bool:
    return bool(EMAIL_RE.search(s) or PHONE_RE.search(s))


def normalize_for_match(s: str) -> str:
    """Lower-cased, punctuation-free form used for near-duplicate keys."""
    return WS_RE.sub(" ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def repetition_ratio(s: str) -> float:
    """Share of word tokens that repeat an earlier token (bot-like text scores high)."""
    toks = normalize_for_match(s).split()
    return 0.0 if len(toks) < 6 else 1 - len(set(toks)) / len(toks)


def spam_score(text: str, *, anonymous: bool, rating: float | None, cfg: dict) -> float:
    w = cfg["weights"]
    low = text.lower()
    score = 0.0
    if re.search(cfg["url_pattern"], low):
        score += w["url"]
    score += w["promo_term"] * min(2, sum(t in low for t in cfg["promo_terms"]))
    if repetition_ratio(text) >= 0.3:
        score += w["repetition"]
    if anonymous and rating == 5:
        score += w["anonymous_five_star"]
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) >= 12 and sum(ch.isupper() for ch in letters) / len(letters) > 0.6:
        score += w["shouting"]
    return score
