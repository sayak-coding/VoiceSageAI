"""Text normalisation and language identification for English, Hinglish (romanised Hindi) and ten Indian languages in
their own scripts (Hindi, Marathi, Bengali, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam, Punjabi).

Design: keep what carries sentiment (negations, emphasis, emoji, repeated punctuation) and drop what does not
(URLs, @handles, masked personal data, hashtag symbols). No stop-word removal: for short reviews, words like
"not" and "nahi" are the signal.
"""

from __future__ import annotations

import re
import unicodedata

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
# Every Indic block (Devanagari .. Malayalam), Arabic/Urdu, and the joiners that Indic scripts need inside words.
INDIC_URDU = "ऀ-ൿ؀-ۿݐ-ݿ\u200c\u200d"
NON_LATIN_LETTER = re.compile(f"[{INDIC_URDU}]")
SENTENCE_MARKS = re.compile("[।॥۔؟،؛]")  # danda, double danda, Urdu full stop / question mark / comma / semicolon
# first code point range -> language code for single-language scripts
SCRIPT_LANG = (
    (0x0980, 0x09FF, "bn"), (0x0A00, 0x0A7F, "pa"), (0x0A80, 0x0AFF, "gu"), (0x0B00, 0x0B7F, "or"),
    (0x0B80, 0x0BFF, "ta"), (0x0C00, 0x0C7F, "te"), (0x0C80, 0x0CFF, "kn"), (0x0D00, 0x0D7F, "ml"),
    (0x0600, 0x06FF, "ur"), (0x0750, 0x077F, "ur"), (0x0900, 0x097F, "dev"),
)  # fmt: skip
# Marathi and Hindi share Devanagari; these function words separate them.
MARATHI_MARKERS = {"आहे", "आहेत", "नाही", "आणि", "मला", "माझी", "माझा", "माझे", "पण", "होते", "होती", "झाले", "झाली", "केली",
                   "केले", "आली", "आला", "मिळाली", "मिळाले", "खूप", "फार", "तरी", "काही", "नको", "वाईट", "आम्ही", "तुम्ही"}  # fmt: skip
# Marathi attaches postpositions to the noun (ऑर्डरसाठी, चेकआउटला) where Hindi writes them as separate words.
MARATHI_SUFFIXES = ("साठी", "वर", "ला", "ाने", "ाचे", "ाची", "ाचा", "तील", "ल्या", "ातून", "ांना", "तोय", "तेय", "ताच", "ळ")
HINDI_MARKERS = {"है", "हैं", "नहीं", "था", "थी", "थे", "मेरा", "मेरी", "मेरे", "और", "लेकिन", "बहुत", "कृपया", "भी", "को",
                 "से", "पर", "में", "गया", "गई", "किया", "मिला", "अब", "तक", "ही", "कर", "करें", "करूँगा"}  # fmt: skip
URL = re.compile(r"(https?://\S+|www\.\S+)")
HANDLE = re.compile(r"@\w+")
HASHTAG = re.compile(r"#(\w+)")
PLACEHOLDER = re.compile(r"\[(?:PHONE|EMAIL)\]")
REPEAT = re.compile(r"(.)\1{2,}")
SPACE = re.compile(r"\s+")

EMOJI_POS = set("👍😊❤️🙏👌😍🥰😀😁🎉✅⭐")
EMOJI_NEG = set("😡😞👎😤🤦😠😢💔🤬😒")
EMOJI_NEU = set("😐🙂🤔")

# Common romanised-Hindi spelling variants -> one form (so "nhi", "nahin", "nahi" are one token).
VARIANTS = {
    "nhi": "nahi", "nahin": "nahi", "nai": "nahi", "nahee": "nahi",
    "bohot": "bahut", "bahot": "bahut", "bhut": "bahut", "boht": "bahut",
    "acha": "achha", "accha": "achha", "achcha": "achha", "acchha": "achha",
    "badiya": "badhiya", "badhia": "badhiya", "bdhiya": "badhiya",
    "bekar": "bekaar", "bakwas": "bekaar", "kharaab": "kharab", "kharb": "kharab",
    "mila": "mila", "pahuncha": "pahunch", "pahunchi": "pahunch",
    "shandar": "shaandar", "shaandaar": "shaandar",
    "refnd": "refund", "dilevery": "delivery", "delevery": "delivery", "deliverey": "delivery",
}  # fmt: skip

# Function words that are very common in romanised Hindi and rare in English.
HINGLISH_MARKERS = {
    "hai", "hain", "nahi", "bahut", "achha", "kharab", "mera", "meri", "mujhe", "ko", "ka", "ki", "ke", "se", "par",
    "aur", "lekin", "bhi", "tha", "thi", "kiya", "kiye", "ho", "gaya", "gayi", "abhi", "tak", "wala", "wali", "yaar",
    "phir", "kuch", "sab", "bilkul", "badhiya", "kaafi", "mila", "aaya", "aayi", "diya", "liya", "karunga", "karna",
    "order", "paisa", "paise", "wapas", "dobara", "jaldi", "der", "pehle", "baad", "din", "hafte", "ghar", "pahunch",
}  # fmt: skip
HINGLISH_STRONG = HINGLISH_MARKERS - {"order", "ko", "ho", "par", "se", "ke", "ki", "ka", "sab", "din"}


# Brazilian Portuguese function words that are rare in English and in romanised Hindi. "nao"/"não" and friends are listed
# unaccented as well because reviewers often drop the accents.
PT_STRONG = {
    "não", "nao", "produto", "entrega", "chegou", "recebi", "muito", "comprei", "pedido", "loja", "qualidade", "está",
    "estou", "ótimo", "otimo", "ruim", "ainda", "foi", "uma", "mas", "meu", "minha", "até", "ate", "dentro", "prazo",
    "veio", "porém", "porem", "então", "entao", "vocês", "voces", "obrigado", "obrigada", "recomendo", "bom", "boa",
    "dias", "tudo", "rápido", "rapido", "antes", "apenas", "com", "para", "pra", "são", "sao", "também", "tambem",
    "gostei", "compra", "vendedor", "excelente", "atendimento", "satisfeito", "recebido", "entregue", "parabéns",
    "parabens", "produtos", "bem", "pedi", "esperava", "estava", "chegaram", "fiquei", "porque",
    "mais", "já", "bonito", "lindo", "demorou", "demora", "atraso", "atrasou", "tive", "dos", "das", "nos",
    "nas", "pelo", "pela", "depois", "sempre", "nunca", "problema", "problemas", "empresa", "devolvi", "reembolso",
}  # fmt: skip
PT_ACCENTS = re.compile("[ãõçáéíóúâêô]")


def devanagari_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(bool(DEVANAGARI.match(c)) for c in letters) / len(letters) if letters else 0.0


def normalize(text: str | None) -> str:
    """Canonical form used by every model. Idempotent."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", str(text))
    t = URL.sub(" ", t)
    t = PLACEHOLDER.sub(" ", t)
    t = HANDLE.sub(" ", t)
    t = HASHTAG.sub(r" \1 ", t)
    pos = sum(c in EMOJI_POS for c in t)
    neg = sum(c in EMOJI_NEG for c in t)
    neu = sum(c in EMOJI_NEU for c in t)
    t = SENTENCE_MARKS.sub(" . ", t)
    t = "".join(c for c in t if c.isalnum() or c.isspace() or c in "!?'.,-" or NON_LATIN_LETTER.match(c))
    t = t.lower()
    emph = " emph " if re.search(r"!{2,}", t) else ""
    t = REPEAT.sub(r"\1\1", t)
    words = [VARIANTS.get(w, w) for w in re.findall(rf"[\w'{INDIC_URDU}]+", t)]
    extra = [" emo_pos "] * min(pos, 2) + [" emo_neg "] * min(neg, 2) + [" emo_neu "] * min(neu, 1)
    return SPACE.sub(" ", " ".join(words) + emph + "".join(extra)).strip()


def tokens(text: str) -> list[str]:
    return normalize(text).split()


def _script_shares(text: str) -> dict[str, float]:
    """Share of letters in each non-Latin script (combining vowel signs are not letters and are ignored)."""
    alpha = [c for c in text if c.isalpha()]
    if not alpha:
        return {}
    count: dict[str, int] = {}
    for c in alpha:
        o = ord(c)
        for lo, hi, code in SCRIPT_LANG:
            if lo <= o <= hi:
                count[code] = count.get(code, 0) + 1
                break
    return {k: v / len(alpha) for k, v in count.items()}


def detect_language(text: str, fine: bool = False) -> str:
    """`fine=True` also separates Assamese and Bodo (the pipeline contract has neither, so it leaves this off).
    One of en, pt (Brazilian Portuguese), hinglish, hi, mr, bn, te, ta, gu, ur, kn, or, ml, pa. Unicode script decides the
    language for single-language scripts; Devanagari is split into Hindi and Marathi by the character n-gram model in langid.py
    (function-word rules are the fallback if its weights are missing); Latin text is
    English or Hinglish (romanised Hindi) by marker words."""
    shares = _script_shares(text)
    if shares:
        code, share = max(shares.items(), key=lambda kv: kv[1])
        if share >= 0.3:
            from . import langid  # trained on real reviews; separates what script rules cannot (see langid.py)

            if code == "bn" and fine and langid.available():
                return langid.predict(text, among={"bn", "as"})
            if code != "dev":
                return code
            if langid.available():
                return langid.predict(text, among={"hi", "mr", "bd"} if fine else {"hi", "mr"})
            words = set(re.findall(rf"[\w{INDIC_URDU}]+", unicodedata.normalize("NFKC", text)))
            mr = len(words & MARATHI_MARKERS) + sum(len(w) >= 4 and w.endswith(MARATHI_SUFFIXES) for w in words)
            mr += text.count("ळ")
            return "mr" if mr > len(words & HINDI_MARKERS) else "hi"
    words = re.findall(r"[a-zãõçáéíóúâêô']+", text.lower())
    pt = sum(w in PT_STRONG for w in words)
    if pt >= 3 or (pt >= 2 and PT_ACCENTS.search(text.lower())) or (words and pt >= max(1, 0.4 * len(words))):
        return "pt"
    toks = [VARIANTS.get(w, w) for w in re.findall(r"[a-z']+", text.lower())]
    strong = sum(w in HINGLISH_STRONG for w in toks)
    weak = sum(w in HINGLISH_MARKERS for w in toks)
    if strong >= 1 and weak >= 2 or strong >= 2:
        return "hinglish"
    return "en"
