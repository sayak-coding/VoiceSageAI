"""Compositional multilingual text generation with realistic noise and ground-truth flags."""

from __future__ import annotations

import random

from . import lexicon as L


def _decap(s: str) -> str:
    """Lower-case the first letter when joining sentences ('Also, the app...')."""
    if len(s) > 1 and s[0].isupper() and s[1].islower() and not s.startswith(("I ", "I'")):
        return s[0].lower() + s[1:]
    return s


def _is_latin(lang: str) -> bool:
    return lang in ("en", "hinglish")


class TextGen:
    def __init__(self, rng: random.Random, themes: dict):
        self.rng = rng
        self.themes = themes

    # ---- helpers -------------------------------------------------------------------
    def _fill(self, core: str, ctx: dict) -> str:
        r = self.rng
        nouns = ctx.get("nouns") or ("item",)
        product = ctx.get("product_name") if (ctx.get("product_name") and r.random() < 0.3) else r.choice(nouns)
        return core.format(
            product=product, days=ctx.get("days", r.randint(3, 9)), amt=ctx.get("amt", r.choice([49, 59, 79, 99, 120]))
        )

    def _core(self, theme: str, lang: str, ctx: dict) -> str:
        r = self.rng
        if theme == "poor_quality" and ctx.get("sub_category") == "Earphones & Speakers" and r.random() < 0.5:
            return r.choice(L.AUDIO_EXTRA[lang])
        return self._fill(r.choice(L.CORES[theme][lang]), ctx)

    def _typo(self, text: str, n: int) -> str:
        r = self.rng
        words = text.split(" ")
        idx = [i for i, w in enumerate(words) if len(w) >= 5 and w.isalpha()]
        for i in r.sample(idx, min(n, len(idx))):
            w = words[i]
            k = r.randrange(1, len(w) - 2)
            op = r.random()
            if op < 0.4:
                w = w[:k] + w[k + 1] + w[k] + w[k + 2 :]
            elif op < 0.7:
                w = w[:k] + w[k + 1 :]
            else:
                w = w[:k] + w[k] + w[k:]
            words[i] = w
        return " ".join(words)

    def _pii(self, text: str) -> tuple[str, str]:
        r = self.rng
        if r.random() < 0.7:
            phone = str(r.choice([6, 7, 8, 9])) + "".join(str(r.randint(0, 9)) for _ in range(9))
            return f"{text} Call me on {phone}.", "phone"
        mail = f"user{r.randint(100, 99999)}@example.com"
        return f"{text} Email me at {mail}.", "email"

    def _noise(self, text: str, lang: str, pol: str, source: str, pii_rate: float) -> tuple[str, str | None]:
        r = self.rng
        social = source == "social"
        if _is_latin(lang):
            if pol == "negative" and r.random() < 0.03:
                text = text.upper()
            elif r.random() < (0.30 if social else 0.15):
                text = text.lower()
            if r.random() < (0.20 if social else 0.10):
                text = self._typo(text, r.randint(1, 2))
        if pol == "negative" and r.random() < 0.10:
            text = text.rstrip(".") + "!!!"
        elif pol == "positive" and r.random() < 0.10:
            text = text.rstrip(".") + "!"
        elif r.random() < 0.25:
            text = text.rstrip(".")
        if r.random() < (0.35 if social else 0.15):
            text += " " + r.choice(L.EMOJI[pol])
        pii = None
        if r.random() < pii_rate:
            text, pii = self._pii(text)
        return text, pii

    # ---- public API ----------------------------------------------------------------
    def feedback(
        self,
        theme: str,
        sentiment: str,
        lang: str,
        source: str,
        ctx: dict,
        secondary: str | None = None,
        sarcastic: bool = False,
    ) -> tuple[str, dict]:
        r = self.rng
        pol = sentiment
        flags = {"secondary_theme": None, "is_sarcastic": False, "pii": None}
        core = self._core(theme, lang, ctx)
        theme_pol = self.themes[theme]["polarity"]

        if sarcastic and pol == "negative" and lang in L.SARCASM_OPEN:
            text = f"{r.choice(L.SARCASM_OPEN[lang])} {core} {r.choice(L.SARCASM_CLOSE[lang])}"
            flags["is_sarcastic"] = True
        else:
            length = r.choices(["terse", "medium", "long"], [0.35, 0.45, 0.20])[0]
            if source == "social" and length == "long":
                length = "medium"
            body = core
            contrast = False
            if secondary and length != "terse":
                sec_core = self._core(secondary, lang, ctx)
                sec_pol = self.themes[secondary]["polarity"]
                if theme_pol == "negative" and sec_pol == "negative":
                    body = core + r.choice(L.CONNECT_NEG2[lang]) + _decap(sec_core)
                elif theme_pol == "negative" and sec_pol == "positive":
                    body = sec_core + r.choice(L.CONNECT_CONTRAST[lang]) + _decap(core)
                    contrast = True
                elif theme_pol == "positive" and sec_pol == "positive":
                    body = core + " " + sec_core
                else:
                    secondary = None
                if secondary:
                    flags["secondary_theme"] = secondary
            if pol == "neutral" and theme_pol == "negative":  # mild issue, shrugged off
                body += " " + r.choice(L.SOFTENERS[lang])
            parts = []
            if length != "terse" and not contrast and r.random() < 0.6:
                parts.append(r.choice(L.OPENERS[pol][lang]))
            if length == "long" and r.random() < 0.4:
                parts.append(self._fill(r.choice(L.ORDERED_PREFIX[lang]), ctx))
            parts.append(body)
            if length != "terse" and r.random() < 0.5:
                parts.append(r.choice(L.CLOSERS[pol][lang]))
            text = " ".join(parts)

        if source == "social":
            if r.random() < 0.5:
                text = "@InsightRetail " + text
            if r.random() < 0.4:
                text += " " + r.choice(L.HASHTAGS)
        text, flags["pii"] = self._noise(text, lang, pol, source, pii_rate=0.012)
        return text.strip(), flags

    def ticket(self, theme: str | None, lang: str, ctx: dict, secondary: str | None = None) -> tuple[str, dict]:
        r = self.rng
        flags = {"secondary_theme": None, "pii": None}
        if theme is None:  # plain inquiry
            body = self._fill(r.choice(L.INQUIRY[lang]), ctx)
        else:
            body = self._core(theme, lang, ctx)
            if secondary:
                body += r.choice(L.CONNECT_NEG2[lang]) + _decap(self._core(secondary, lang, ctx))
                flags["secondary_theme"] = secondary
        parts = []
        if r.random() < 0.7:
            parts.append(r.choice(L.TICKET_OPEN[lang]))
        parts.append(body)
        if r.random() < 0.8:
            closers = L.TICKET_CLOSE[lang][:2] if theme is None else L.TICKET_CLOSE[lang]
            parts.append(r.choice(closers))
        text = " ".join(parts)
        if _is_latin(lang) and r.random() < 0.12:
            text = text.lower()
        if _is_latin(lang) and r.random() < 0.08:
            text = self._typo(text, 1)
        if r.random() < 0.02:
            text, flags["pii"] = self._pii(text)
        return text.strip(), flags

    def spam(self) -> str:
        return self.rng.choice(L.SPAM_TEXTS)
