"""Native-script phrase packs, one module per language, merged into the phrase banks by ../lexicon.py."""

from __future__ import annotations

from importlib import import_module

# language code -> module name (`or` is a Python keyword)
MODULES = {
    "bn": "bn", "mr": "mr", "te": "te", "ta": "ta", "gu": "gu",
    "ur": "ur", "kn": "kn", "or": "or_", "ml": "ml", "pa": "pa",
}  # fmt: skip
SCRIPTS = {
    "bn": "Bengali", "mr": "Devanagari", "te": "Telugu", "ta": "Tamil", "gu": "Gujarati",
    "ur": "Arabic", "kn": "Kannada", "or": "Oriya", "ml": "Malayalam", "pa": "Gurmukhi", "hi": "Devanagari",
}  # fmt: skip


def load(code: str) -> dict:
    return import_module(f"{__name__}.{MODULES[code]}").PACK
