"""Ten Indian languages in their own scripts, and a feed that runs up to the current date."""

from datetime import date, datetime

import pandas as pd
import pytest

from voicesageai.generator import lexicon
from voicesageai.generator.config import GeneratorConfig
from voicesageai.generator.packs import MODULES, load
from voicesageai.generator.simulate import Simulation
from voicesageai.generator.world import LANGUAGES
from voicesageai.nlp import lexicon_sentiment
from voicesageai.nlp.preprocess import detect_language, normalize
from voicesageai.quality import text as T

NATIVE = list(MODULES)  # bn mr te ta gu ur kn or ml pa
# first code-point range of each script
BLOCK = {
    "bn": (0x0980, 0x09FF), "mr": (0x0900, 0x097F), "te": (0x0C00, 0x0C7F), "ta": (0x0B80, 0x0BFF),
    "gu": (0x0A80, 0x0AFF), "ur": (0x0600, 0x06FF), "kn": (0x0C80, 0x0CFF), "or": (0x0B00, 0x0B7F),
    "ml": (0x0D00, 0x0D7F), "pa": (0x0A00, 0x0A7F), "hi": (0x0900, 0x097F),
}  # fmt: skip


def _letters(text):
    return [c for c in text if c.isalpha()]


def _share_in_block(text, lang):
    lo, hi = BLOCK[lang]
    ls = _letters(text)
    return sum(lo <= ord(c) <= hi for c in ls) / len(ls) if ls else 0.0


def _native_letters(text, lang):
    lo, hi = BLOCK[lang]
    return sum(lo <= ord(c) <= hi for c in text if c.isalpha())


def test_every_pack_is_complete_and_uses_only_known_slots():
    import re

    for lang in NATIVE:
        p = load(lang)
        assert set(p["cores"]) == set(lexicon.CORES), lang
        for theme, lines in p["cores"].items():
            assert len(lines) >= 3 and all(lines), (lang, theme)
            for core in lines:
                assert not re.search(r"\{(?!product\}|days\}|amt\})", core), (lang, core)
                assert _share_in_block(core.replace("{product}", ""), lang) > 0.7, (lang, core)
    assert set(LANGUAGES) == {"en", "hinglish", "hi", *NATIVE}


def test_generated_text_is_in_the_right_script_and_detected(ds_small):
    fb = ds_small.tables["feedback"]
    langs = set(fb.language)
    assert set(NATIVE) <= langs, f"missing {set(NATIVE) - langs}"
    for lang in NATIVE:
        rows = fb[fb.language == lang].feedback_text
        assert len(rows) >= 10
        # real posts are code-mixed (brand names, @handles, #hashtags stay Latin), so count script letters, not share
        share = rows.map(lambda t, lang=lang: _native_letters(t, lang) >= 8).mean()
        assert share > 0.97, (lang, share)
        detected = rows.map(detect_language)
        if lang == "mr":  # Marathi vs Hindi is the hard pair: both Devanagari
            assert (detected == "mr").mean() > 0.6
        else:
            assert (detected == lang).mean() > 0.85, (lang, detected.value_counts().to_dict())


def test_normalize_keeps_vowel_signs_and_joiners_for_every_script():
    samples = {
        "ta": "தாமதமாக வந்தது", "ml": "വൈകിയാണ് എത്തിയത്", "bn": "দেরিতে এসেছে", "te": "ఆలస్యంగా వచ్చింది",
        "kn": "ತಡವಾಗಿ ಬಂತು", "gu": "મોડું આવ્યું", "or": "ଡେରିରେ ଆସିଲା", "pa": "ਦੇਰ ਨਾਲ ਆਇਆ", "ur": "دیر سے پہنچا",
    }  # fmt: skip
    for lang, s in samples.items():
        n = normalize(s + "।")
        assert n.replace(" ", "") == s.replace(" ", "").replace("।", ""), (lang, n)
    assert normalize("आया।") == "आया"  # sentence marks are separators, not part of the word


def test_cleaning_leaves_native_text_untouched():
    for lang in NATIVE:
        s = load(lang)["cores"]["fast_delivery"][1].replace("{product}", "kurta")
        assert not T.has_mojibake(s), lang
        assert T.clean_text(s) == s, lang


def test_sentiment_baseline_reads_every_language():
    for lang in NATIVE:
        p = load(lang)["cores"]
        good = [p["great_quality"][0], p["helpful_support"][0], p["fast_delivery"][0]]
        bad = [p["poor_quality"][0], p["rude_support"][0], p["payment_failure"][2]]
        pos = lexicon_sentiment.predict([x.replace("{product}", "x") for x in good])
        neg = lexicon_sentiment.predict([x.replace("{product}", "x").replace("{days}", "3") for x in bad])
        assert pos.count("positive") >= 2, (lang, pos)
        assert neg.count("negative") >= 2, (lang, neg)


def test_customer_language_follows_the_state():
    w = Simulation(GeneratorConfig(scale="small", seed=5)).world
    c = pd.DataFrame([(x.state, x.lang) for x in w.customers], columns=["state", "lang"])
    tn = c[c.state == "Tamil Nadu"].lang.value_counts(normalize=True)
    wb = c[c.state == "West Bengal"].lang.value_counts(normalize=True)
    assert tn.get("ta", 0) > 0.25 and tn.get("bn", 0) == 0
    assert wb.get("bn", 0) > 0.2 and wb.get("ta", 0) == 0
    assert c[c.state == "Odisha"].lang.eq("or").any() and c[c.state == "Gujarat"].lang.eq("gu").any()


# ---------------------------------------------------------------- dates up to now
def test_feed_can_run_up_to_a_given_moment_and_new_issues_start_then():
    as_of = datetime(2026, 10, 29, 14, 30, 0)
    ds = Simulation(GeneratorConfig(scale="tiny", seed=3, end_date=as_of.date(), as_of=as_of)).run()
    for table, col in (("orders", "order_ts"), ("support_tickets", "created_ts"), ("feedback", "created_ts")):
        ts = pd.to_datetime(ds.tables[table][col])
        assert ts.max() <= pd.Timestamp(as_of), (table, ts.max())
        assert ts.max() >= pd.Timestamp(date(2026, 10, 27)), (table, ts.max())
    assert {"P11", "P14", "P15"} <= set(ds.planted.issue_id)
    assert pd.to_datetime(ds.planted.end_date).max() <= pd.Timestamp(as_of.date())


def test_default_feed_still_ends_2025_and_ignores_2026_issues():
    ds = Simulation(GeneratorConfig(scale="tiny", seed=3)).run()
    assert pd.to_datetime(ds.tables["orders"].order_ts).max() <= pd.Timestamp("2025-12-31 23:59:59")
    assert len(ds.planted) == 10


@pytest.mark.parametrize(
    "alias,code", [("Bengali", "bn"), ("odia", "or"), ("URDU", "ur"), ("Punjabi", "pa"), ("tamil", "ta")]
)
def test_language_names_are_cleaned_to_codes(alias, code):
    from voicesageai.contracts import load_contracts
    from voicesageai.generator.config import load_yaml

    pol = load_yaml("dq_policy.yaml")
    assert pol["language_aliases"][alias.lower()] == code
    assert code in load_contracts()["reference_values"]["language"]
