from voicesageai.quality import text as T


def test_mojibake_fixed_even_next_to_devanagari():
    broken = "ठीकâ€“ठाक है, isnâ€™t bad"
    assert T.has_mojibake(broken)
    assert T.clean_text(broken) == "ठीक-ठाक है, isn't bad"


def test_healthy_text_is_untouched():
    for s in ["Great product 👌", "बहुत बढ़िया!", "Café au lait", "Rs 5,000 – fair"]:
        assert not T.has_mojibake(s)
        assert T.fix_mojibake(s) == s


def test_html_entities_and_whitespace():
    assert T.clean_text("   Tom &amp; Jerry&#39;s   late  ") == "Tom & Jerry's late"


def test_pii_masking_phone_and_email():
    masked, kinds = T.mask_pii("Call me on 9763811473 or user54810@example.com please")
    assert masked == "Call me on [PHONE] or [EMAIL] please"
    assert set(kinds) == {"phone", "email"}
    masked, kinds = T.mask_pii("Call +91 98765 43210 now")
    assert "[PHONE]" in masked and not T.has_pii(masked)


def test_pii_masking_leaves_order_numbers_prices_and_handles():
    for s in [
        "Order O00012345 is late",
        "Paid Rs 12345678 total",
        "@InsightRetail where is my parcel",
        "5 stars ★★★★★",
    ]:
        assert T.mask_pii(s)[1] == []


def test_spam_score_separates_promo_from_reviews():
    from voicesageai.quality.policy import load_policy

    cfg = load_policy()["spam"]
    spam = "Visit http://bit.ly/free-gift-now for exclusive free vouchers!!!"
    bot = "Great product great product great product buy now buy now"
    real = "Delivery was two days late and the box was damaged, very disappointed."
    assert T.spam_score(spam, anonymous=True, rating=5, cfg=cfg) >= cfg["threshold"]
    assert T.spam_score(bot, anonymous=True, rating=5, cfg=cfg) >= cfg["threshold"]
    assert T.spam_score(real, anonymous=False, rating=1, cfg=cfg) < cfg["threshold"]
    assert T.spam_score("बहुत बढ़िया प्रोडक्ट", anonymous=True, rating=5, cfg=cfg) < cfg["threshold"]


def test_langid_separates_what_script_rules_cannot():
    from voicesageai.nlp import langid
    from voicesageai.nlp.preprocess import detect_language

    if not langid.available():
        import pytest

        pytest.skip("langid_model.npz not trained")
    marathi = "हे उत्पादन खूप चांगले आहे आणि मला ते आवडले"
    hindi = "यह उत्पाद बहुत अच्छा है और मुझे यह पसंद आया"
    assert detect_language(marathi) == "mr" and detect_language(hindi) == "hi"
    assert detect_language("আমি এই পণ্যটি পছন্দ করেছি") == "bn"
    assert detect_language("great product, works well") == "en"
    # the contract has no Assamese or Bodo: the default call never returns them
    assert detect_language(hindi) in {"hi", "mr"}


class _Stub:
    """Keyword stand-in for a trained model: classes + predict_proba over a fixed rule."""

    def __init__(self, rules, classes):
        self.rules, self.classes_ = rules, classes

    def predict_proba(self, texts):
        import numpy as np

        out = []
        for t in texts:
            hit = next((c for k, c in self.rules if k in t.lower()), self.classes_[-1])
            out.append([0.9 if c == hit else 0.1 / (len(self.classes_) - 1) for c in self.classes_])
        return np.array(out)


def test_aspects_split_mixed_reviews_into_clauses():
    import numpy as np

    from voicesageai.nlp import aspects

    assert aspects.split_clauses("Delivery was fast but packaging was bad") == [
        "Delivery was fast",
        "packaging was bad",
    ]
    assert aspects.split_clauses("डिलीवरी तेज थी लेकिन पैकेजिंग खराब थी") == ["डिलीवरी तेज थी", "पैकेजिंग खराब थी"]
    assert aspects.split_clauses("Great phone.") == ["Great phone"]
    assert aspects.split_clauses("") == []
    theme = _Stub(
        [("deliver", "fast_delivery"), ("packag", "damaged_packaging")],
        ["fast_delivery", "damaged_packaging", "general_neutral"],
    )
    sent = _Stub([("fast", "positive"), ("bad", "negative")], ["negative", "positive", "neutral"])
    got = aspects.analyze("Delivery was fast but packaging was bad", sent, theme)
    assert [(a["theme"], a["sentiment"]) for a in got] == [
        ("fast_delivery", "positive"),
        ("damaged_packaging", "negative"),
    ]
    assert np.isclose(got[0]["theme_conf"], 0.9)


def test_hybrid_classifier_routes_a_language_the_encoder_handles_badly_to_tfidf():
    import numpy as np

    from voicesageai.nlp.embed import CachedEncoder, HybridClassifier
    from voicesageai.nlp.models import TextClassifier

    class Primary:  # stands in for the transformer: informative on "en", pure noise on "xx"
        def __init__(self, enc):
            self.enc = enc

        def fit(self, texts, labels):
            from sklearn.linear_model import LogisticRegression

            self.clf = LogisticRegression(max_iter=500).fit(self.enc(texts), list(labels))
            return self

        @property
        def classes_(self):
            return self.clf.classes_

        def predict_proba(self, texts):
            return self.clf.predict_proba(self.enc(texts))

        def predict(self, texts):
            return list(self.classes_[self.predict_proba(texts).argmax(1)])

    rng = np.random.default_rng(0)

    def enc(texts):
        out = []
        for t in texts:
            sign = 1.0 if "good" in t else -1.0
            out.append([sign, 0.0] if t.startswith("en") else list(rng.normal(size=2)))
        return np.array(out)

    texts, labels = [], []
    for i in range(300):
        lang = "en" if i % 2 == 0 else "xx"
        good = (i // 2) % 2 == 0
        texts.append(f"{lang} item {i} " + ("good great" if good else "bad awful"))
        labels.append("positive" if good else "negative")
    cached = CachedEncoder(enc)
    hy = HybridClassifier(
        Primary(cached), TextClassifier(seed=1), lang_fn=lambda t: t.split()[0], always_fallback=(), min_n=20
    )
    hy.fit(texts, labels)
    routes = {r["language"]: r["route"] for r in hy.routes}
    assert routes == {"en": "transformer", "xx": "tfidf"}
    assert hy.predict(["xx new bad awful", "en new good great"]) == ["negative", "positive"]
    assert hy.predict_proba(["xx a", "en b"]).shape == (2, 2) and set(hy.classes_) == {"negative", "positive"}
    assert len(cached.cache) > 0 and hy.pipe is hy.fallback.pipe


def test_configured_mode_reads_the_environment(monkeypatch):
    from voicesageai.nlp import embed

    monkeypatch.delenv("VOICESAGE_NLP_MODEL", raising=False)
    assert embed.configured_mode() == ("transformer", embed.DEFAULT_MODEL)  # the transformer is the default
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "tfidf")
    assert embed.configured_mode() == ("tfidf", "")
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "transformer")
    assert embed.configured_mode() == ("transformer", embed.DEFAULT_MODEL)
    monkeypatch.setenv("VOICESAGE_NLP_MODEL", "transformer:some/model")
    assert embed.configured_mode() == ("transformer", "some/model")
