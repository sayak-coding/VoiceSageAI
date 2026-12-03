"""Real-data (Olist) support: adapter, contract override, Portuguese NLP, exposure-mode risk, two datasets in one API."""

import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from voicesageai.contracts import OVERRIDE_ENV, load_contracts  # noqa: E402
from voicesageai.nlp.preprocess import detect_language  # noqa: E402
from voicesageai.realdata import olist  # noqa: E402
from voicesageai.realdata.__main__ import OLIST_CONTRACTS  # noqa: E402

NEG = ["produto chegou quebrado, embalagem rasgada", "nao recebi o produto, entrega atrasou muito", "qualidade pessima, parou de funcionar",
       "veio produto errado, nao e o que pedi", "ninguem responde, atendimento pessimo", "ainda aguardando o reembolso do estorno"]  # fmt: skip
POS = ["chegou antes do prazo, entrega rapida", "otimo produto, recomendo a loja", "excelente qualidade, perfeito", "preco bom, valeu a pena",
       "tudo certo com a compra, adorei", "produto bom e barato"]  # fmt: skip


def make_mini_olist(src, n_orders=900, seed=3):
    """A tiny but structurally faithful copy of the eight Olist files (same columns, same quirks)."""
    rng = np.random.default_rng(seed)
    src.mkdir(parents=True, exist_ok=True)
    hexid = lambda i, p: f"{p}{i:030x}"  # noqa: E731
    n_cust = 700
    ufs = ["SP", "RJ", "MG", "BA", "RS", "PE", "PR", "DF"]
    cities = [
        "sao paulo",
        "rio de janeiro",
        "belo horizonte",
        "salvador",
        "porto alegre",
        "recife",
        "curitiba",
        "brasilia",
    ]
    cust = pd.DataFrame({"customer_id": [hexid(i, "c") for i in range(n_orders)],
                         "customer_unique_id": [hexid(int(rng.integers(0, n_cust)), "u") for _ in range(n_orders)],
                         "customer_zip_code_prefix": "01000", "customer_city": [cities[i % 8] for i in range(n_orders)],
                         "customer_state": [ufs[i % 8] for i in range(n_orders)]})  # fmt: skip
    start = pd.Timestamp("2017-01-02")
    purchase = [start + pd.Timedelta(minutes=int(m)) for m in rng.integers(0, 60 * 24 * 540, n_orders)]
    status = rng.choice(["delivered"] * 18 + ["canceled", "shipped"], n_orders)
    est = [p + pd.Timedelta(days=int(rng.integers(8, 25))) for p in purchase]
    got = [
        e - pd.Timedelta(days=int(rng.integers(-6, 8))) if s == "delivered" else None
        for e, s in zip(est, status, strict=True)
    ]
    f = lambda t: None if t is None else t.strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731
    orders = pd.DataFrame({"order_id": [hexid(i, "o") for i in range(n_orders)], "customer_id": cust["customer_id"], "order_status": status,
                           "order_purchase_timestamp": [f(p) for p in purchase], "order_approved_at": [f(p) for p in purchase],
                           "order_delivered_carrier_date": None, "order_delivered_customer_date": [f(g) for g in got],
                           "order_estimated_delivery_date": [f(e) for e in est]})  # fmt: skip
    cats = ["beleza_saude", "informatica_acessorios", "moveis_decoracao", "esporte_lazer", "pet_shop", None]
    en = {"beleza_saude": "health_beauty", "informatica_acessorios": "computers_accessories", "moveis_decoracao": "furniture_decor",
          "esporte_lazer": "sports_leisure", "pet_shop": "pet_shop"}  # fmt: skip
    prod = pd.DataFrame(
        {"product_id": [hexid(i, "p") for i in range(60)], "product_category_name": [cats[i % 6] for i in range(60)]}
    )
    items = pd.DataFrame([{"order_id": o, "order_item_id": k + 1, "product_id": prod["product_id"][int(rng.integers(0, 60))], "seller_id": "s1",
                           "shipping_limit_date": None, "price": round(float(rng.uniform(15, 400)), 2), "freight_value": round(float(rng.uniform(5, 40)), 2)}
                          for o in orders["order_id"] for k in range(int(rng.integers(1, 3)))])  # fmt: skip
    items.loc[items.index[:3], "product_id"] = items["product_id"].iloc[
        0
    ]  # a repeated product inside one order is possible
    pay = pd.DataFrame({"order_id": orders["order_id"], "payment_sequential": 1, "payment_type": rng.choice(["credit_card", "boleto", "voucher"], n_orders),
                        "payment_installments": 1, "payment_value": 100.0})  # fmt: skip
    rows = []
    for i, o in enumerate(orders["order_id"]):
        if rng.random() < 0.7:
            stars = int(rng.choice([1, 2, 3, 4, 5], p=[0.12, 0.06, 0.1, 0.22, 0.5]))
            text = str(rng.choice(NEG if stars <= 2 else POS)) + (
                " " + str(rng.choice(POS + NEG)) if rng.random() < 0.3 else ""
            )
            rows.append({"review_id": hexid(i % 700, "r"), "order_id": o, "review_score": stars, "review_comment_title": None,
                         "review_comment_message": text if rng.random() < 0.85 else None,
                         "review_creation_date": f(purchase[i] + pd.Timedelta(days=20)), "review_answer_timestamp": f(purchase[i] + pd.Timedelta(days=21))})  # fmt: skip
    pd.DataFrame(rows).to_csv(src / "olist_order_reviews_dataset.csv", index=False)
    cust.to_csv(src / "olist_customers_dataset.csv", index=False)
    orders.to_csv(src / "olist_orders_dataset.csv", index=False)
    items.to_csv(src / "olist_order_items_dataset.csv", index=False)
    pay.to_csv(src / "olist_order_payments_dataset.csv", index=False)
    prod.to_csv(src / "olist_products_dataset.csv", index=False)
    pd.DataFrame({"seller_id": ["s1"]}).to_csv(src / "olist_sellers_dataset.csv", index=False)
    pd.DataFrame({"product_category_name": list(en), "product_category_name_english": list(en.values())}).to_csv(
        src / "product_category_name_translation.csv", index=False, encoding="utf-8-sig"
    )  # the real file carries a BOM


# ------------------------------------------------------------------------------------------------ adapter
def test_adapter_maps_olist_into_the_seven_contract_tables(tmp_path):
    make_mini_olist(tmp_path / "src")
    t = olist.build_tables(tmp_path / "src")
    assert set(t) == {"customers", "products", "orders", "order_items", "deliveries", "support_tickets", "feedback"}
    c = load_contracts(OLIST_CONTRACTS)
    for name, df in t.items():  # every column of the contract is present
        assert list(c["tables"][name]["fields"]) == list(df.columns)
    assert (
        t["customers"]["customer_id"].is_unique and t["customers"]["customer_id"].str.isupper().all()
    )  # unique person, not per-order id
    assert len(t["customers"]) < len(t["orders"])  # repeat buyers collapse into one customer
    assert set(t["orders"]["status"]) <= {"Delivered", "Cancelled", "In Transit"}
    assert set(t["customers"]["region"]) <= set(c["reference_values"]["region"])
    assert set(t["products"]["category"]) <= set(c["reference_values"]["category"])
    assert t["order_items"].duplicated(["order_id", "product_id"]).sum() == 0
    assert t["support_tickets"].empty  # nothing is invented
    assert t["products"]["unit_cost"].isna().all()
    fb = t["feedback"]
    assert fb["feedback_id"].is_unique and (fb["feedback_text"].str.len() > 0).all() and (fb["language"] == "pt").all()


def test_star_ratings_and_keyword_rules_label_the_reviews():
    assert [olist.sentiment_from_stars(s) for s in (1, 2, 3, 4, 5)] == ["negative"] * 2 + ["neutral"] + ["positive"] * 2
    assert olist.weak_theme("Produto chegou QUEBRADO", 1) == "damaged_packaging"
    assert olist.weak_theme("não recebi o produto, atraso", 1) == "delivery_delay"  # accents are folded
    assert olist.weak_theme("chegou antes do prazo", 5) == "fast_delivery"
    assert olist.weak_theme("ruim", 1) == "other_negative" and olist.weak_theme("ok", 3) == "general_neutral"
    assert olist.weak_theme("estorno nunca veio", 5) == "other_positive"  # a 5-star review is not a complaint


def test_category_groups_cover_olist_names():
    assert olist.group_category("health_beauty") == "Health & Beauty"
    assert olist.group_category("fashio_female_clothing") == "Fashion"
    assert olist.group_category("construction_tools_lights") == "Auto & Tools"
    assert olist.group_category(None) == "Pet & Other"


def test_annotations_cover_rare_themes_and_use_real_ids(tmp_path):
    make_mini_olist(tmp_path / "src")
    t = olist.build_tables(tmp_path / "src")
    labels = olist.make_labels(t["feedback"], t["customers"])
    assert set(labels["feedback_id"]) == set(t["feedback"]["feedback_id"])
    ann = olist.make_annotations(labels, n=300)
    assert set(ann["feedback_id"]) <= set(labels["feedback_id"]) and set(ann.columns) == {
        "feedback_id",
        "sentiment",
        "theme",
    }


# ------------------------------------------------------------------------------------------------ contracts and language
def test_contract_override_is_per_dataset_and_defaults_are_untouched(monkeypatch):
    assert "North" in load_contracts()["reference_values"]["region"]
    monkeypatch.setenv(OVERRIDE_ENV, str(OLIST_CONTRACTS))
    assert "Sudeste" in load_contracts()["reference_values"]["region"]
    from voicesageai.intelligence.risk import risk_mode

    assert risk_mode() == "exposure"
    monkeypatch.delenv(OVERRIDE_ENV)
    assert risk_mode() == "retention_gap"


@pytest.mark.parametrize(
    "text",
    ["Produto chegou antes do prazo, muito bom!", "não recebi o produto ainda", "Tudo certo com a entrega e a loja"],
)
def test_portuguese_is_detected(text):
    assert detect_language(text) == "pt"


def test_english_and_hinglish_are_not_mistaken_for_portuguese():
    assert detect_language("Delivery was late and the box was damaged") == "en"
    assert detect_language("order bahut late aaya, paisa wapas chahiye") == "hinglish"


# ------------------------------------------------------------------------------------------------ end to end and API
@pytest.fixture(scope="module")
def two_datasets(tmp_path_factory, monkeypatch_module):
    from voicesageai.generator.cli import write
    from voicesageai.generator.config import GeneratorConfig
    from voicesageai.nlp.annotate import make_annotations
    from voicesageai.ops.scheduler import run_scheduled

    root = tmp_path_factory.mktemp("two")
    sim, real = root / "data", root / "data_real"
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), sim)
    (sim / "annotations").mkdir(exist_ok=True)
    make_annotations(pd.read_csv(sim / "ground_truth" / "feedback_labels.csv"), n=4000, noise=0.04, seed=42).to_csv(
        sim / "annotations" / "annotations.csv", index=False
    )
    assert (
        run_scheduled(
            sim / "raw",
            sim,
            sim / "ground_truth",
            sim / "annotations" / "annotations.csv",
            "sqlite",
            retries=0,
            sleep=lambda s: None,
        )["code"]
        == 0
    )
    monkeypatch_module.setenv(OVERRIDE_ENV, str(OLIST_CONTRACTS))  # what `realdata build` does
    make_mini_olist(root / "src")
    olist.prepare(root / "src", real, n_annotations=400, log=lambda *_: None, min_theme_rows=5)
    meta = json.loads((real / "dataset.json").read_text(encoding="utf-8"))
    meta["contracts"] = str(OLIST_CONTRACTS)
    (real / "dataset.json").write_text(json.dumps(meta), encoding="utf-8")
    r = run_scheduled(
        real / "raw",
        real,
        real / "ground_truth",
        real / "annotations" / "annotations.csv",
        "sqlite",
        retries=0,
        force=True,
        sleep=lambda s: None,
    )
    monkeypatch_module.delenv(OVERRIDE_ENV)  # from here on the API itself must pick the right contracts per request
    return root, r


@pytest.fixture(scope="module")
def monkeypatch_module():
    from _pytest.monkeypatch import MonkeyPatch

    mp = MonkeyPatch()
    yield mp
    mp.undo()


def test_real_data_runs_through_the_whole_pipeline(two_datasets):
    root, r = two_datasets
    assert r["status"] == "published", r
    summary = json.loads(
        next((root / "data_real" / "runs").glob("*/processed/run_*/run_summary.json")).read_text(encoding="utf-8")
    )
    assert (
        summary["warehouse_tests_passed"] == summary["warehouse_tests_total"]
        and summary["clean_contract_violations"] == 0
    )
    assert summary["clean_rows"]["support_tickets"] == 0 and summary["clean_rows"]["feedback"] > 100


def test_api_serves_both_datasets_without_mixing_them(two_datasets, monkeypatch):
    monkeypatch.setenv("VOICESAGE_REAL_DATA", "1")
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app

    root, _ = two_datasets
    app = create_app(root / "data" / "current.json", static_dir=root)
    c = TestClient(app)
    listing = c.get("/api/v1/datasets").json()
    assert listing["default"] == "simulated" and [d["id"] for d in listing["datasets"]] == ["simulated", "olist"]
    olist_card = listing["datasets"][1]
    assert (
        olist_card["currency_symbol"] == "R$"
        and olist_card["refreshable"] is False
        and "CC BY-NC-SA" in olist_card["attribution"]
    )
    sim_dims = c.get("/api/v1/dimensions").json()
    real_dims = c.get("/api/v1/dimensions", headers={"X-Dataset": "olist"}).json()
    assert "North" in sim_dims["regions"] and "Sudeste" in real_dims["regions"] and "North" not in real_dims["regions"]
    assert real_dims["languages"] == ["pt"] and "pt" not in sim_dims["languages"]
    assert real_dims["date_max"] < "2019-01-01" < sim_dims["date_max"]
    assert c.get("/api/v1/dimensions", headers={"X-Dataset": "nope"}).status_code == 404
    # exposure mode is applied per request: no retention gap is claimed for the real data
    risk = c.get("/api/v1/risk", headers={"X-Dataset": "olist"}).json()
    assert risk and all(x["rar_low"] == x["rar_high"] == x["rar_annual"] for x in risk)
    sim_risk = c.get("/api/v1/risk").json()
    assert any(x["rar_low"] != x["rar_high"] for x in sim_risk)
    # nothing to refresh on a historic extract, and KPIs the data cannot support are not shown
    assert c.post("/api/v1/admin/refresh", headers={"X-Dataset": "olist"}).status_code == 409
    kpis = {k["kpi"] for k in c.get("/api/v1/kpis", headers={"X-Dataset": "olist"}).json()}
    assert "csat" not in kpis and "return_rate" not in kpis and "avg_rating" in kpis
    assert {"csat", "return_rate"} <= {k["kpi"] for k in c.get("/api/v1/kpis").json()}


def test_indic_benchmark_on_mini_files(tmp_path):
    import json

    from voicesageai.realdata import indic

    reviews = [("great quality, loved it", "Positive"), ("terrible, broke in a day", "Negative")] * 30
    for lang in ("hi", "bn"):
        d = tmp_path / "src" / "data" / "test"
        d.mkdir(parents=True, exist_ok=True)
        lines = [
            json.dumps({"ENGLISH REVIEW": f"{t} {i}", "INDIC REVIEW": f"{lang} {t} {i}", "LABEL": lab,
                        "GENERIC CATEGORIES": "Books"})
            for i, (t, lab) in enumerate(reviews)
        ]  # fmt: skip
        (d / f"{lang}.json").write_text("\n".join(lines), encoding="utf-8")
    res = indic.benchmark(tmp_path / "src", None, tmp_path / "out", log=lambda *_: None)
    assert res["reviews"] == 60 and set(res["languages"]) == {"hi", "bn"}
    assert (tmp_path / "out" / "benchmark.md").exists() and "in_domain" in res["headline"]
    assert "zero_shot" not in res["headline"]  # no simulated data given


def test_real_dataset_is_hidden_unless_requested(two_datasets, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app

    monkeypatch.delenv("VOICESAGE_REAL_DATA", raising=False)
    root, _ = two_datasets
    listing = TestClient(create_app(root / "data" / "current.json", static_dir=root)).get("/api/v1/datasets").json()
    assert [d["id"] for d in listing["datasets"]] == ["simulated"]


def test_embedding_classifier_and_benchmark_hook_with_a_fake_encoder(tmp_path):
    import json

    import numpy as np
    from sklearn.feature_extraction.text import HashingVectorizer

    from voicesageai.nlp.embed import EmbeddingClassifier
    from voicesageai.realdata import indic

    hv = HashingVectorizer(analyzer="char_wb", ngram_range=(2, 4), n_features=256, alternate_sign=False)

    def fake_encoder(texts):  # stands in for a downloaded transformer
        return np.asarray(hv.transform(list(texts)).todense())

    texts = ["great quality loved it", "terrible broke in a day"] * 20
    labels = ["positive", "negative"] * 20
    m = EmbeddingClassifier(encoder=fake_encoder).fit(texts, labels)
    assert set(m.classes_) == {"negative", "positive"}
    assert m.predict(["great quality loved it"]) == ["positive"] and m.predict_proba(["x"]).shape == (1, 2)

    d = tmp_path / "src" / "data" / "test"
    d.mkdir(parents=True)
    for lang in ("hi", "bn"):
        rows = [
            json.dumps({"ENGLISH REVIEW": f"{t} {i}", "INDIC REVIEW": f"{lang} {t} {i}", "LABEL": lab})
            for i, (t, lab) in enumerate(
                [("great quality loved it", "Positive"), ("terrible broke in a day", "Negative")] * 30
            )
        ]
        (d / f"{lang}.json").write_text("\n".join(rows), encoding="utf-8")
    res = indic.benchmark(
        tmp_path / "src", None, tmp_path / "out", log=lambda *_: None, encoder=fake_encoder, encoder_name="fake"
    )
    assert {"transformer", "transformer_transfer", "tfidf_transfer"} <= set(res["headline"])
    assert "Multilingual transformer" in (tmp_path / "out" / "benchmark.md").read_text(encoding="utf-8")


def test_romanise_turns_indian_script_into_latin_letters():
    pytest.importorskip("indic_transliteration")
    from voicesageai.realdata.indic import romanise

    out = romanise("यह उत्पाद बहुत अच्छा है", "hi")
    assert out and out.isascii() and "bahuta" in out
    assert romanise("anything", "ur") is None  # no transliteration scheme for Urdu
