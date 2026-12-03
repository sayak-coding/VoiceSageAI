"""Adapter for the real Olist dataset (Brazilian marketplace, 2016-2018, about 100,000 orders and 99,000 reviews).

What it does: turns the eight Olist CSV files into the seven raw files the pipeline already understands
(customers, products, orders, order_items, deliveries, support_tickets, feedback), plus the two small files the NLP
step needs: an annotation sample and an "answer key" for evaluation.

Honest limits (these also appear in the README and the dashboard):
  * Olist is Brazilian and Portuguese, not Indian. It is real customer text, so it proves the platform on real data.
  * Olist has no support tickets, no returns and no product cost. Those tables/columns stay empty; nothing is invented.
  * Sentiment labels come from the customers' own star ratings (1-2 negative, 3 neutral, 4-5 positive): real signal.
  * Theme labels are WEAK labels from Portuguese keyword rules. They are good enough to train and to rank problems,
    but "theme accuracy" measured against them is agreement with the rules, not with human annotators.
  * Only reviews that contain text become feedback rows (about 42% of Olist reviews have a written comment).

Olist data licence: CC BY-NC-SA 4.0 (non-commercial, share-alike, attribution to Olist). Source files are fetched from a
public GitHub mirror of the Kaggle release "Brazilian E-Commerce Public Dataset by Olist".
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

MIRROR = "https://raw.githubusercontent.com/spdrio/Brazilian-E-Commerce-Public-Dataset-by-Olist/master/files/"
FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]
ATTRIBUTION = (
    "Brazilian E-Commerce Public Dataset by Olist (Kaggle), licence CC BY-NC-SA 4.0. "
    "Non-commercial use; attribution to Olist; derivatives must be shared under the same licence."
)

UF_REGION = {
    **dict.fromkeys(["AC", "AP", "AM", "PA", "RO", "RR", "TO"], "Norte"),
    **dict.fromkeys(["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"], "Nordeste"),
    **dict.fromkeys(["DF", "GO", "MT", "MS"], "Centro-Oeste"),
    **dict.fromkeys(["ES", "MG", "RJ", "SP"], "Sudeste"),
    **dict.fromkeys(["PR", "RS", "SC"], "Sul"),
}
STATUS = {
    "delivered": "Delivered", "canceled": "Cancelled", "unavailable": "Cancelled",
    "shipped": "In Transit", "invoiced": "In Transit", "processing": "In Transit",
    "approved": "In Transit", "created": "In Transit",
}  # fmt: skip
PAYMENT = {"credit_card": "Credit Card", "boleto": "Boleto", "debit_card": "Debit Card", "voucher": "Voucher"}

# Olist's 70+ English category names grouped into 12 reportable categories (first matching prefix/keyword wins).
CATEGORY_RULES = [
    ("Fashion", ("fashio", "luggage")),
    ("Appliances", ("small_appliances", "home_appliances", "air_conditioning")),
    ("Electronics", ("computers", "telephony", "tablets", "consoles", "audio", "electronics", "cine_photo", "signaling")),
    ("Health & Beauty", ("health_beauty", "perfumery", "diapers")),
    ("Baby & Toys", ("baby", "toys")),
    ("Food & Drink", ("food", "drinks")),
    ("Books & Stationery", ("books", "stationery")),
    ("Auto & Tools", ("auto", "construction", "costruction", "garden_tools", "industry", "agro")),
    ("Sports & Leisure", ("sports", "musical")),
    ("Home & Furniture", ("bed_bath", "furniture", "housewares", "home_", "la_cuisine", "kitchen", "office_furniture")),
    ("Gifts & Hobbies", ("watches", "gifts", "party", "christmas", "art", "flowers", "cool_stuff", "music", "cds", "dvds")),
    ("Pet & Other", ("pet_shop", "market_place", "security")),
]  # fmt: skip


def group_category(english: str | None) -> str:
    e = (english or "").strip().lower()
    for group, prefixes in CATEGORY_RULES:
        if e.startswith(prefixes):
            return group
    return "Pet & Other"


# ----------------------------------------------------------------------------------------------- fetch
def fetch(dest: str | Path, log=print) -> list[str]:
    """Download the Olist files into `dest` (existing non-empty files are kept). Returns the names fetched."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    got = []
    for name in FILES:
        target = dest / name
        if target.exists() and target.stat().st_size > 0:
            continue
        log(f"downloading {name} ...")
        tmp = target.with_suffix(".part")
        with urllib.request.urlopen(MIRROR + name, timeout=120) as r, open(tmp, "wb") as f:  # noqa: S310
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.replace(target)
        got.append(name)
    return got


# ------------------------------------------------------------------------------------- weak theme labels
def fold(text: str) -> str:
    """Lower-case and strip accents so one rule matches 'não', 'nao' and 'NÃO'."""
    t = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


NEGATIVE_THEMES = [
    ("double_charge", r"cobr\w+ (duas|2) vezes|cobranca (em )?duplic|duplicad"),
    ("payment_failure", r"pagamento (nao|recus)|cartao (recus|nao passou)|boleto (nao|vencid|invalid)|nao (consegui|consigo) pagar"),
    ("stale_expired", r"vencid|validade|estragad|podre|mofo"),
    ("wrong_item", r"(produto|item|cor|modelo) errad|veio errad|enviaram (o )?(errad|outro)|recebi (outro|um (produto |item )?diferente)|"
                   r"trocad[oa] por outro|nao (e|era) o que (eu )?(pedi|comprei)|faltou|faltando|incomplet|falta(m)? (um|uma|1|2|o|a)\b"),
    ("damaged_packaging", r"quebrad|quebrou|danificad|amassad|avariad|avaria|rasgad|trincad|rachad|riscad|embalagem (aberta|violada|ruim)"),
    ("size_fit", r"tamanho|nao serv|apertad|folgad|(pequen|grand)[oa] demais|numeracao"),
    ("poor_quality", r"qualidade (ruim|pessima|inferior|baixa|duvidosa)|pessima qualidade|defeito|defeituos|parou de funcion|"
                     r"nao funciona|nao liga|estragou|fragil|mal feito|fraco|descascou|desbotou|baixa qualidade"),
    ("not_as_described", r"diferente (da|do|de) (foto|anunc|descri|propag)|propaganda enganosa|anuncio enganoso|nao condiz|"
                         r"nao corresponde|nao e igual|diferente do que (foi )?anunciad"),
    ("refund_delay", r"reembolso|estorno|dinheiro de volta|nao (me )?devolveram|ressarcimento"),
    ("return_pickup_issue", r"coleta|devolver o produto|devolucao|nao (vieram|foram) buscar|trocar o produto"),
    ("rude_support", r"grosseir|mal educad|mal atendid|descaso|desrespeit"),
    ("unresponsive_support", r"sem resposta|nao (me )?respond|ninguem (respond|atend|resolv)|nao (tive|obtive|recebi) (retorno|resposta)|"
                            r"sem retorno|nao retorn|atendimento (pessimo|ruim|horrivel|inexistente|nao)|\bsac\b"),
    ("hidden_charges", r"frete (caro|abusivo|alto|absurdo)|\btaxa|cobranca (abusiva|indevida)|cobraram a mais"),
    ("price_discrepancy", r"preco (diferente|errado|mudou)|aumentaram o preco|valor (diferente|errado)"),
    ("app_crash", r"(site|aplicativo|app) (travou|fora do ar|nao funcion)|erro (no|na) (site|compra|pagamento|app)"),
    ("checkout_bug", r"cupom"),
    ("delivery_delay", r"atras|demor|nao (chegou|recebi|foi entregue|entregaram|entrega)|ainda (nao|aguardo)|aguardando|prazo|"
                       r"ate (agora|hoje)|entregue (fora|depois)|data (prevista|de entrega)|um mes|semanas|so chegou|chegou depois|rastreio"),
]  # fmt: skip
POSITIVE_THEMES = [
    ("fast_delivery", r"rapid|antes do prazo|antes da data|antes do previsto|chegou antes|(dentro|no) (do )?prazo|prazo (certo|correto)|pontual|agil|veloz"),
    ("good_value", r"custo.?beneficio|preco|barato|vale (a pena|cada)|valeu|economi|bom valor|promocao"),
    ("helpful_support", r"atendimento|atencios|suporte|solicit|educad|prestativ|cordial"),
    ("great_quality", r"qualidade|excelente produto|otimo produto|bom produto|produto (bom|otimo|excelente|perfeito|de boa)|perfeit|acabamento|bem feito|material|resistente|lindo|maravilh|igual (a|na) foto|conforme (anunciad|descri)|como (anunciad|descri)|exatamente"),
]  # fmt: skip
_NEG = [(t, re.compile(p)) for t, p in NEGATIVE_THEMES]
_POS = [(t, re.compile(p)) for t, p in POSITIVE_THEMES]


MIN_THEME_ROWS = 30  # a theme with fewer weak labels than this is folded into 'other' (the classifier cannot learn it)


def sentiment_from_stars(stars: int) -> str:
    return "negative" if stars <= 2 else "neutral" if stars == 3 else "positive"


def weak_theme(text: str, stars: int) -> str:
    t = fold(text)
    if stars <= 3:
        for theme, rx in _NEG:
            if rx.search(t):
                return theme
        return "other_negative" if stars <= 2 else "general_neutral"
    for theme, rx in _POS:
        if rx.search(t):
            return theme
    return "other_positive"


# ----------------------------------------------------------------------------------------------- prepare
def _read(src: Path, name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(src / name, dtype=str, keep_default_na=False, na_values=[""], encoding="utf-8-sig", **kw)


def _ts(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce")


def build_tables(src: Path) -> dict[str, pd.DataFrame]:
    orders = _read(src, "olist_orders_dataset.csv")
    items = _read(src, "olist_order_items_dataset.csv")
    reviews = _read(src, "olist_order_reviews_dataset.csv")
    cust = _read(src, "olist_customers_dataset.csv")
    pay = _read(src, "olist_order_payments_dataset.csv")
    prod = _read(src, "olist_products_dataset.csv")
    trans = _read(src, "product_category_name_translation.csv")

    # ---- customers: Olist's customer_id is per order; customer_unique_id is the real person.
    orders["purchase"] = _ts(orders["order_purchase_timestamp"])
    orders = orders.dropna(subset=["purchase"]).merge(cust, on="customer_id", how="inner")
    c = orders.sort_values("purchase")
    last = c.groupby("customer_unique_id").tail(1).set_index("customer_unique_id")
    first_seen = c.groupby("customer_unique_id")["purchase"].min()
    orders = orders.drop(columns=["customer_id"]).rename(columns={"customer_unique_id": "customer_id"})
    n_by_city = last.groupby(["customer_city", "customer_state"]).size()
    top10 = set(n_by_city.sort_values(ascending=False).head(10).index)
    big = set(n_by_city[n_by_city >= 150].index)

    def tier(row_city, row_state):
        k = (row_city, row_state)
        return "Tier 1" if k in top10 else "Tier 2" if k in big else "Tier 3"

    customers = pd.DataFrame({
        "customer_id": last.index,
        "signup_date": first_seen.reindex(last.index).dt.strftime("%Y-%m-%d").values,
        "city": [str(x).title() for x in last["customer_city"]],
        "state": last["customer_state"].str.upper().values,
        "region": [UF_REGION.get(str(s).upper()) for s in last["customer_state"]],
        "city_tier": [tier(a, b) for a, b in zip(last["customer_city"], last["customer_state"], strict=True)],
        "acquisition_channel": "Marketplace",
        "loyalty_tier": None,
    })  # fmt: skip

    # ---- products
    items["price"] = pd.to_numeric(items["price"], errors="coerce").fillna(0.0)
    items["freight_value"] = pd.to_numeric(items["freight_value"], errors="coerce").fillna(0.0)
    en = dict(zip(trans.iloc[:, 0], trans.iloc[:, 1], strict=True))
    sold = items.groupby("product_id").agg(mrp=("price", "median"), seller=("seller_id", lambda s: s.mode().iat[0]))
    p = prod.set_index("product_id").reindex(sold.index)
    english = p["product_category_name"].map(en).fillna(p["product_category_name"]).fillna("uncategorised")
    products = pd.DataFrame({
        "product_id": sold.index,
        "sku": sold.index,
        "product_name": [f"{(e or 'product').replace('_', ' ').title()} {pid[:6]}" for e, pid in zip(english, sold.index, strict=True)],
        "category": [group_category(e) for e in english],
        "sub_category": [str(e or "uncategorised").replace("_", " ").title() for e in english],
        "brand": ["Seller " + s[:6] for s in sold["seller"]],
        "mrp": sold["mrp"].round(2).values,
        "unit_cost": None,
    })  # fmt: skip

    # ---- orders
    pay["payment_value"] = pd.to_numeric(pay["payment_value"], errors="coerce").fillna(0.0)
    main_pay = pay.sort_values("payment_value", ascending=False).drop_duplicates("order_id").set_index("order_id")
    pay_total = pay.groupby("order_id")["payment_value"].sum()
    line = items.groupby("order_id").agg(price=("price", "sum"), freight=("freight_value", "sum"))
    o = orders.set_index("order_id")
    value = line["price"].reindex(o.index)
    value = value.fillna((pay_total.reindex(o.index) - 0).fillna(0.0))
    out_orders = pd.DataFrame({
        "order_id": o.index,
        "customer_id": o["customer_id"].values,
        "order_ts": o["purchase"].dt.strftime("%Y-%m-%d %H:%M:%S").values,
        "channel": "Marketplace",
        "status": o["order_status"].map(STATUS).values,
        "payment_method": main_pay["payment_type"].reindex(o.index).map(PAYMENT).values,
        "order_value": value.round(2).values,
        "discount": 0.0,
        "shipping_fee": line["freight"].reindex(o.index).fillna(0.0).round(2).values,
    })  # fmt: skip
    out_orders = out_orders.dropna(subset=["status"])

    # ---- order_items (one row per order and product)
    grp = (
        items.groupby(["order_id", "product_id"])
        .agg(quantity=("price", "size"), unit_price=("price", "mean"))
        .reset_index()
    )
    grp["unit_price"] = grp["unit_price"].round(2)
    grp = grp[grp["order_id"].isin(out_orders["order_id"])]

    # ---- deliveries
    d = o.loc[o.index.isin(out_orders["order_id"])]
    promised, got = _ts(d["order_estimated_delivery_date"]), _ts(d["order_delivered_customer_date"])
    status = d["order_status"].map(STATUS)
    dstat = np.where(
        d["order_status"].isin(["canceled", "unavailable"]), "Failed",
        np.where(got.isna(), "In Transit", np.where(got.dt.normalize() > promised.dt.normalize(), "Delayed", "Delivered")),
    )  # fmt: skip
    deliveries = pd.DataFrame({
        "order_id": d.index,
        "promised_date": promised.dt.strftime("%Y-%m-%d").values,
        "delivered_date": got.dt.strftime("%Y-%m-%d").values,
        "courier": "Seller-shipped",
        "delivery_status": dstat,
        "return_flag": False,
        "refund_amount": 0.0,
    })  # fmt: skip
    deliveries = deliveries[(status.values != "Cancelled") | (deliveries["delivery_status"] == "Failed")].dropna(
        subset=["promised_date"]
    )

    # ---- support tickets: Olist has none. An empty table keeps the contract intact; nothing is invented.
    tickets = pd.DataFrame(columns=["ticket_id", "order_id", "customer_id", "created_ts", "resolved_ts", "contact_channel",
                                    "issue_category", "priority", "status", "csat_score", "reopened_flag", "ticket_text"])  # fmt: skip

    # ---- feedback: only reviews that contain written text
    rv = reviews.copy()
    rv["review_score"] = pd.to_numeric(rv["review_score"], errors="coerce")
    title = rv["review_comment_title"].fillna("").str.strip()
    msg = rv["review_comment_message"].fillna("").str.strip()
    rv["text"] = np.where(msg != "", np.where(title != "", title + ". " + msg, msg), title)
    rv["text"] = rv["text"].str.replace(r"\s+", " ", regex=True).str.strip()
    rv = rv[(rv["text"] != "") & rv["review_score"].between(1, 5)].copy()
    rv = rv[rv["order_id"].isin(out_orders["order_id"])]
    when = _ts(rv["review_answer_timestamp"]).fillna(_ts(rv["review_creation_date"]))
    rv = rv.assign(ts=when).dropna(subset=["ts"])
    rv = rv.sort_values("ts").drop_duplicates(["review_id", "order_id"], keep="last")
    dup_ids = rv["review_id"].duplicated(keep=False)
    fid = np.where(dup_ids, rv["review_id"] + "-" + rv["order_id"].str[:6], rv["review_id"])
    first_item = items.sort_values("order_item_id").drop_duplicates("order_id").set_index("order_id")["product_id"]
    cust_of = out_orders.set_index("order_id")["customer_id"]
    feedback = pd.DataFrame({
        "feedback_id": fid,
        "source": "review",
        "customer_id": rv["order_id"].map(cust_of).values,
        "order_id": rv["order_id"].values,
        "product_id": rv["order_id"].map(first_item).values,
        "created_ts": rv["ts"].dt.strftime("%Y-%m-%d %H:%M:%S").values,
        "rating": rv["review_score"].astype(int).values,
        "nps_score": None,
        "feedback_text": rv["text"].values,
        "language": "pt",
    })  # fmt: skip
    feedback["product_id"] = feedback["product_id"].where(feedback["product_id"].isin(products["product_id"]), None)
    feedback = feedback.drop_duplicates("feedback_id")
    tables = {"customers": customers, "products": products, "orders": out_orders, "order_items": grp,
              "deliveries": deliveries, "support_tickets": tickets, "feedback": feedback}  # fmt: skip
    # The pipeline's cleaner normalises key columns to UPPER CASE (Olist ids are lower-case hex), so keys are upper-cased
    # here once, consistently in every table.
    for df in tables.values():
        for col in ("customer_id", "order_id", "product_id", "sku", "feedback_id", "ticket_id"):
            if col in df.columns and len(df):
                df[col] = df[col].where(df[col].isna(), df[col].astype(str).str.upper())
    return tables


def make_labels(feedback: pd.DataFrame, customers: pd.DataFrame, min_theme_rows: int = MIN_THEME_ROWS) -> pd.DataFrame:
    """Sentiment from the customer's own star rating; theme from the Portuguese keyword rules (weak labels)."""
    stars = feedback["rating"].astype(int)
    region = feedback["customer_id"].map(customers.set_index("customer_id")["region"])
    theme = pd.Series([weak_theme(t, s) for t, s in zip(feedback["feedback_text"], stars, strict=True)])
    rare = theme.value_counts()
    rare = set(rare[rare < min_theme_rows].index) - {"general_neutral", "other_positive", "other_negative"}
    theme = theme.where(
        ~theme.isin(rare), np.where(stars.values <= 2, "other_negative", "general_neutral")
    )  # too few examples to learn
    return pd.DataFrame({
        "feedback_id": feedback["feedback_id"].values,
        "true_sentiment": [sentiment_from_stars(s) for s in stars],
        "true_theme": theme.values,
        "secondary_theme": "",
        "is_sarcastic": False,
        "is_spam": False,
        "pii_injected": "",
        "experience_score": ((stars - 1) / 4).round(2).values,
        "region": region.values,
        "channel": "Marketplace",
        "language": "pt",
    })  # fmt: skip


def make_annotations(labels: pd.DataFrame, n: int = 12000, seed: int = 42) -> pd.DataFrame:
    """A stratified training sample (floor per theme so rare themes are represented), the stand-in for annotators."""
    per_theme = max(40, n // labels["true_theme"].nunique() // 2)
    parts = [g.sample(min(len(g), per_theme), random_state=seed) for _, g in labels.groupby("true_theme")]
    got = pd.concat(parts)
    rest = labels.drop(got.index)
    got = pd.concat([got, rest.sample(min(max(n - len(got), 0), len(rest)), random_state=seed)])
    return (
        got[["feedback_id", "true_sentiment", "true_theme"]]
        .rename(columns={"true_sentiment": "sentiment", "true_theme": "theme"})
        .reset_index(drop=True)
    )


def prepare(
    source: str | Path,
    data: str | Path,
    n_annotations: int = 12000,
    seed: int = 42,
    log=print,
    min_theme_rows: int = MIN_THEME_ROWS,
) -> dict:
    """Write data/raw/*.csv, data/ground_truth/feedback_labels.csv, data/annotations/annotations.csv, data/dataset.json."""
    src, data = Path(source), Path(data)
    missing = [f for f in FILES if not (src / f).exists()]
    if missing:
        raise FileNotFoundError(f"missing Olist files in {src}: {missing}. Run: python -m voicesageai.realdata fetch")
    tables = build_tables(src)
    raw = data / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(raw / f"{name}.csv", index=False, encoding="utf-8")
        log(f"  raw/{name}.csv: {len(df):,} rows")
    labels = make_labels(tables["feedback"], tables["customers"], min_theme_rows)
    (data / "ground_truth").mkdir(parents=True, exist_ok=True)
    labels.to_csv(data / "ground_truth" / "feedback_labels.csv", index=False, encoding="utf-8")
    (data / "annotations").mkdir(parents=True, exist_ok=True)
    ann = make_annotations(labels, n_annotations, seed)
    ann.to_csv(data / "annotations" / "annotations.csv", index=False, encoding="utf-8")
    meta = {
        "id": "olist", "label": "Real data: Olist (Brazil)", "kind": "real", "currency": "BRL", "currency_symbol": "R$",
        "locale": "pt-BR", "language": "pt", "refreshable": False, "historic": True,
        "risk_label": "Revenue exposed", "contracts": "contracts/datasets/olist", "unavailable_kpis": ["return_rate"],
        "description": "About 100,000 real orders and written customer reviews from a Brazilian marketplace, 2016-2018.",
        "attribution": ATTRIBUTION,
    }  # fmt: skip
    (data / "dataset.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"  annotations: {len(ann):,} (sentiment from star ratings, themes from keyword rules)")
    return {"rows": {k: len(v) for k, v in tables.items()}, "annotations": len(ann)}
