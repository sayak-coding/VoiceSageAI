"""World building: geography, couriers, product catalog, customer archetypes."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date, timedelta

REGIONS = ["North", "South", "East", "West", "Central"]
REGION_W = [0.24, 0.24, 0.14, 0.26, 0.12]
TIER_W = {"Tier 1": 0.45, "Tier 2": 0.35, "Tier 3": 0.20}

CITIES = {
    "North": [
        ("Delhi", "Delhi", "Tier 1"),
        ("Gurugram", "Haryana", "Tier 1"),
        ("Noida", "Uttar Pradesh", "Tier 1"),
        ("Lucknow", "Uttar Pradesh", "Tier 2"),
        ("Jaipur", "Rajasthan", "Tier 2"),
        ("Chandigarh", "Chandigarh", "Tier 2"),
        ("Ludhiana", "Punjab", "Tier 2"),
        ("Dehradun", "Uttarakhand", "Tier 3"),
        ("Jalandhar", "Punjab", "Tier 3"),
        ("Meerut", "Uttar Pradesh", "Tier 3"),
    ],
    "South": [
        ("Bengaluru", "Karnataka", "Tier 1"),
        ("Chennai", "Tamil Nadu", "Tier 1"),
        ("Hyderabad", "Telangana", "Tier 1"),
        ("Kochi", "Kerala", "Tier 2"),
        ("Coimbatore", "Tamil Nadu", "Tier 2"),
        ("Visakhapatnam", "Andhra Pradesh", "Tier 2"),
        ("Mysuru", "Karnataka", "Tier 3"),
        ("Vijayawada", "Andhra Pradesh", "Tier 3"),
        ("Thrissur", "Kerala", "Tier 3"),
    ],
    "East": [
        ("Kolkata", "West Bengal", "Tier 1"),
        ("Bhubaneswar", "Odisha", "Tier 2"),
        ("Patna", "Bihar", "Tier 2"),
        ("Guwahati", "Assam", "Tier 2"),
        ("Ranchi", "Jharkhand", "Tier 2"),
        ("Siliguri", "West Bengal", "Tier 3"),
        ("Cuttack", "Odisha", "Tier 3"),
        ("Durgapur", "West Bengal", "Tier 3"),
    ],
    "West": [
        ("Mumbai", "Maharashtra", "Tier 1"),
        ("Pune", "Maharashtra", "Tier 1"),
        ("Ahmedabad", "Gujarat", "Tier 1"),
        ("Surat", "Gujarat", "Tier 2"),
        ("Nagpur", "Maharashtra", "Tier 2"),
        ("Vadodara", "Gujarat", "Tier 2"),
        ("Nashik", "Maharashtra", "Tier 3"),
        ("Rajkot", "Gujarat", "Tier 3"),
    ],
    "Central": [
        ("Indore", "Madhya Pradesh", "Tier 2"),
        ("Bhopal", "Madhya Pradesh", "Tier 2"),
        ("Raipur", "Chhattisgarh", "Tier 2"),
        ("Jabalpur", "Madhya Pradesh", "Tier 3"),
        ("Bilaspur", "Chhattisgarh", "Tier 3"),
        ("Gwalior", "Madhya Pradesh", "Tier 3"),
    ],
}

# Fictional couriers; value = reliability multiplier on late-delivery probability.
COURIER_FACTOR = {
    "TrueCourier": 0.85,
    "RapidRoute": 1.25,
    "NorthStar Cargo": 1.0,
    "CityHop": 0.95,
    "AaravExpress": 1.10,
}
COURIER_BY_REGION = {
    "North": {"NorthStar Cargo": 0.4, "TrueCourier": 0.3, "CityHop": 0.2, "RapidRoute": 0.1},
    "South": {"TrueCourier": 0.4, "CityHop": 0.3, "AaravExpress": 0.2, "NorthStar Cargo": 0.1},
    "East": {"RapidRoute": 0.4, "AaravExpress": 0.3, "NorthStar Cargo": 0.2, "TrueCourier": 0.1},
    "West": {"CityHop": 0.35, "TrueCourier": 0.35, "AaravExpress": 0.2, "NorthStar Cargo": 0.1},
    "Central": {"AaravExpress": 0.3, "RapidRoute": 0.3, "NorthStar Cargo": 0.2, "TrueCourier": 0.2},
}

LANG_BY_REGION = {  # (en, hinglish, native language of the customer's state)
    "North": (0.30, 0.40, 0.30),
    "Central": (0.30, 0.40, 0.30),
    "West": (0.45, 0.30, 0.25),
    "East": (0.45, 0.15, 0.40),
    "South": (0.50, 0.03, 0.47),
}

# Native language of each state, written in its own script (see generator/packs/).
STATE_LANG = {
    "West Bengal": "bn", "Odisha": "or", "Maharashtra": "mr", "Gujarat": "gu", "Karnataka": "kn", "Tamil Nadu": "ta",
    "Kerala": "ml", "Telangana": "te", "Andhra Pradesh": "te", "Punjab": "pa",
}  # fmt: skip
# Urdu readers are a minority inside Hindi-belt states and a few large cities.
URDU_SHARE = {"default": 0.06, "Hyderabad": 0.18, "Lucknow": 0.16, "Delhi": 0.12, "Kolkata": 0.06}
LANGUAGES = ["en", "hinglish", "hi", "bn", "mr", "te", "ta", "gu", "ur", "kn", "or", "ml", "pa"]


def pick_language(rng: random.Random, region: str, state: str, city: str = "", tier: str = "Tier 1") -> str:
    """Customer language: English, Hinglish, or the native script of the state (Hindi where there is no regional one)."""
    w_en, w_hg, w_nat = LANG_BY_REGION[region]
    if tier == "Tier 3":  # more vernacular in smaller cities
        shift = min(0.10, w_en - 0.02)
        w_en, w_nat = w_en - shift, w_nat + shift * 0.6
        w_hg += shift * 0.4
    pick = rng.choices(["en", "hinglish", "native"], weights=[w_en, w_hg, w_nat], k=1)[0]
    if pick != "native":
        return pick
    lang = STATE_LANG.get(state, "hi")
    if lang == "hi" or city in URDU_SHARE:
        if rng.random() < URDU_SHARE.get(city, URDU_SHARE["default"]):
            return "ur"
    return lang


CATS = ["Electronics", "Fashion", "Grocery", "Home & Kitchen", "Beauty & Personal Care"]
CHANNELS = ["App", "Website", "Marketplace", "Store"]
PAYMENTS = ["UPI", "Card", "COD", "NetBanking", "Wallet"]


@dataclass(frozen=True)
class Archetype:
    name: str
    weight: float
    cat_w: tuple
    channel_w: tuple
    pay_w: tuple
    gap: float  # mean days between orders
    churn: float  # baseline stop-ordering probability after each order
    coupon_p: float
    markdown_bias: float
    talk: float  # propensity to leave feedback


ARCHETYPES = [
    Archetype(
        "value_seeker",
        0.28,
        (0.10, 0.15, 0.45, 0.20, 0.10),
        (0.40, 0.20, 0.33, 0.07),
        (0.45, 0.08, 0.32, 0.05, 0.10),
        36,
        0.09,
        0.60,
        0.06,
        0.9,
    ),
    Archetype(
        "premium_tech",
        0.14,
        (0.60, 0.10, 0.04, 0.14, 0.12),
        (0.35, 0.42, 0.18, 0.05),
        (0.30, 0.50, 0.02, 0.13, 0.05),
        75,
        0.13,
        0.22,
        0.00,
        1.1,
    ),
    Archetype(
        "fashion_loyalist",
        0.22,
        (0.07, 0.60, 0.05, 0.08, 0.20),
        (0.55, 0.25, 0.15, 0.05),
        (0.52, 0.30, 0.08, 0.03, 0.07),
        44,
        0.10,
        0.42,
        0.03,
        1.2,
    ),
    Archetype(
        "home_maker",
        0.20,
        (0.05, 0.10, 0.35, 0.35, 0.15),
        (0.45, 0.28, 0.15, 0.12),
        (0.55, 0.15, 0.20, 0.04, 0.06),
        28,
        0.07,
        0.38,
        0.04,
        1.0,
    ),
    Archetype(
        "occasional_browser",
        0.16,
        (0.22, 0.22, 0.18, 0.20, 0.18),
        (0.25, 0.30, 0.40, 0.05),
        (0.38, 0.22, 0.28, 0.07, 0.05),
        110,
        0.22,
        0.50,
        0.05,
        0.6,
    ),
]
ARCH_BY_NAME = {a.name: a for a in ARCHETYPES}

# subcategory -> (nouns used in text, name patterns, mrp low, mrp high, #products)
CATALOG = {
    "Electronics": {
        "brands": ["Voltix", "Nexora", "Zentra", "Aurion", "Kyro", "Pulsar"],
        "subs": {
            "Smartphones": (
                ["phone", "smartphone"],
                ["5G Smartphone", "Android Phone", "Smartphone 8GB"],
                7000,
                65000,
                18,
            ),
            "Earphones & Speakers": (
                ["earphones", "headphones", "speaker"],
                ["Wireless Earbuds", "Bluetooth Speaker", "Neckband Earphones"],
                500,
                8000,
                26,
            ),
            "Smartwatches & Bands": (
                ["smartwatch", "fitness band"],
                ["Smartwatch", "Fitness Band", "Calling Watch"],
                1500,
                15000,
                16,
            ),
            "Chargers & Cables": (["charger", "cable"], ["Fast Charger", "USB-C Cable", "Power Bank"], 200, 2500, 24),
            "Laptop Accessories": (
                ["laptop stand", "mouse", "keyboard"],
                ["Wireless Mouse", "Laptop Stand", "Mechanical Keyboard"],
                400,
                6000,
                20,
            ),
        },
    },
    "Fashion": {
        "brands": ["Loomi", "Threadz", "Urbanya", "Kalaa", "Strut", "Indigo&Co"],
        "subs": {
            "Men's Casual Wear": (["t-shirt", "shirt"], ["Cotton T-Shirt", "Casual Shirt", "Polo Tee"], 400, 2500, 26),
            "Ethnic Wear": (
                ["kurta", "saree", "kurti"],
                ["Cotton Kurta", "Silk Saree", "Printed Kurti"],
                600,
                5000,
                30,
            ),
            "Footwear": (
                ["shoes", "sneakers", "sandals"],
                ["Running Shoes", "Casual Sneakers", "Leather Sandals"],
                700,
                4500,
                24,
            ),
            "Jeans & Trousers": (
                ["jeans", "trousers"],
                ["Slim Fit Jeans", "Chino Trousers", "Straight Jeans"],
                800,
                3000,
                20,
            ),
            "Women's Western Wear": (["dress", "top"], ["Floral Dress", "Ribbed Top", "A-Line Dress"], 500, 3500, 22),
        },
    },
    "Grocery": {
        "brands": ["FarmNest", "Annapurna", "GoldenGrain", "SpiceRoute", "FreshKart", "DesiHarvest"],
        "subs": {
            "Staples & Grains": (
                ["atta", "rice", "dal"],
                ["Whole Wheat Atta 5kg", "Basmati Rice 5kg", "Toor Dal 1kg"],
                80,
                900,
                22,
            ),
            "Snacks & Beverages": (
                ["snacks", "namkeen", "tea"],
                ["Namkeen Mix", "Masala Tea", "Cookies Pack"],
                30,
                500,
                26,
            ),
            "Cooking Oils & Ghee": (
                ["oil", "ghee"],
                ["Sunflower Oil 1L", "Mustard Oil 1L", "Pure Ghee 500ml"],
                150,
                1200,
                16,
            ),
            "Spices & Masalas": (
                ["masala", "spices"],
                ["Garam Masala", "Turmeric Powder", "Red Chilli Powder"],
                40,
                600,
                22,
            ),
            "Dairy & Breakfast": (
                ["milk", "paneer", "cereal"],
                ["Fresh Paneer", "Oats Cereal", "Toned Milk Pack"],
                50,
                500,
                18,
            ),
        },
    },
    "Home & Kitchen": {
        "brands": ["Hearthly", "Gharu", "Nestora", "CasaVia", "Tatva", "Homebridge"],
        "subs": {
            "Cookware": (
                ["pan", "pressure cooker", "kadhai"],
                ["Non-Stick Pan", "Pressure Cooker 5L", "Iron Kadhai"],
                300,
                4000,
                22,
            ),
            "Storage & Organisers": (
                ["container set", "organiser"],
                ["Container Set", "Storage Box", "Spice Rack"],
                150,
                2000,
                20,
            ),
            "Bedding & Furnishing": (
                ["bedsheet", "curtains", "pillow"],
                ["Double Bedsheet", "Door Curtains", "Memory Foam Pillow"],
                400,
                5000,
                22,
            ),
            "Small Appliances": (
                ["mixer grinder", "kettle", "toaster"],
                ["Mixer Grinder", "Electric Kettle", "Pop-up Toaster"],
                900,
                9000,
                18,
            ),
            "Cleaning Supplies": (["cleaner", "mop"], ["Floor Cleaner", "Spin Mop", "Dishwash Liquid"], 80, 800, 20),
        },
    },
    "Beauty & Personal Care": {
        "brands": ["Glowra", "Veda Veda", "Lumine", "Petalyn", "Rooted", "Auralis"],
        "subs": {
            "Skincare": (
                ["face wash", "moisturiser", "sunscreen"],
                ["Face Wash", "Moisturiser", "Sunscreen SPF50"],
                150,
                2500,
                24,
            ),
            "Haircare": (
                ["shampoo", "hair oil"],
                ["Anti-Dandruff Shampoo", "Onion Hair Oil", "Hair Serum"],
                120,
                1800,
                20,
            ),
            "Makeup": (
                ["lipstick", "kajal", "foundation"],
                ["Matte Lipstick", "Smudge-Proof Kajal", "Liquid Foundation"],
                150,
                2800,
                22,
            ),
            "Fragrances": (
                ["perfume", "deodorant"],
                ["Eau de Parfum", "Body Deodorant", "Perfume Gift Set"],
                250,
                4000,
                16,
            ),
            "Grooming": (["trimmer", "razor"], ["Beard Trimmer", "Shaving Kit", "Epilator"], 150, 3000, 18),
        },
    },
}
VARIANTS = ["Lite", "Pro", "Max", "Plus", "Classic", "Essential", "Edge", "Prime", "Studio"]
MODEL_PREFIX = {
    "Electronics": "EL",
    "Fashion": "FA",
    "Grocery": "GR",
    "Home & Kitchen": "HK",
    "Beauty & Personal Care": "BP",
}


@dataclass(frozen=True)
class Product:
    product_id: str
    sku: str
    name: str
    category: str
    sub_category: str
    brand: str
    mrp: float
    unit_cost: float
    nouns: tuple


@dataclass
class Customer:
    customer_id: str
    signup: date
    city: str
    state: str
    region: str
    tier: str
    acq_channel: str
    arch: str
    talk: float
    lenient: float
    lang: str


class World:
    def __init__(self, products: list[Product], customers: list[Customer]):
        self.products = products
        self.customers = customers
        self.by_cat: dict[str, tuple[list[Product], list[float]]] = {}
        for cat in CATS:
            ps = [p for p in products if p.category == cat]
            cum, run = [], 0.0
            for rank in range(1, len(ps) + 1):
                run += 1.0 / (rank**0.8)
                cum.append(run)
            self.by_cat[cat] = (ps, cum)


def build_catalog(rng: random.Random) -> list[Product]:
    products: list[Product] = []
    n = 0
    for cat, spec in CATALOG.items():
        for sub, (nouns, patterns, lo, hi, count) in spec["subs"].items():
            sub_products = []
            used: set[str] = set()
            for _ in range(count):
                brand = rng.choice(spec["brands"])
                name = f"{brand} {rng.choice(patterns)} {rng.choice(VARIANTS)}"
                if name in used:
                    name = f"{name} {rng.randint(2, 9)}"
                used.add(name)
                mrp = math.exp(rng.uniform(math.log(lo), math.log(hi)))
                mrp = float(max(lo, int(round(mrp / 10.0) * 10 - 1)))
                n += 1
                sub_products.append(
                    Product(
                        product_id=f"P{n:04d}",
                        sku=f"SKU-{MODEL_PREFIX[cat]}-{n:05d}",
                        name=name,
                        category=cat,
                        sub_category=sub,
                        brand=brand,
                        mrp=mrp,
                        unit_cost=round(mrp * rng.uniform(0.45, 0.75), 2),
                        nouns=tuple(nouns),
                    )
                )
            rng.shuffle(sub_products)  # popularity is assigned by category order later
            products.extend(sub_products)
    # shuffle within category so popularity ranks mix subcategories
    out: list[Product] = []
    for cat in CATS:
        cp = [p for p in products if p.category == cat]
        rng.shuffle(cp)
        out.extend(cp)
    return out


def _pick_city(rng: random.Random, region: str):
    cities = CITIES[region]
    n_in_tier = {t: sum(1 for c in cities if c[2] == t) for t in TIER_W}
    weights = [TIER_W[c[2]] / n_in_tier[c[2]] for c in cities]
    return rng.choices(cities, weights=weights, k=1)[0]


def build_customers(rng: random.Random, n: int, start: date, end: date) -> list[Customer]:
    signup_lo = date(2023, 7, 1)
    signup_hi = end - timedelta(days=30)
    span = (signup_hi - signup_lo).days
    customers = []
    for i in range(1, n + 1):
        region = rng.choices(REGIONS, weights=REGION_W, k=1)[0]
        city, state, tier = _pick_city(rng, region)
        arch = rng.choices(ARCHETYPES, weights=[a.weight for a in ARCHETYPES], k=1)[0]
        signup = signup_lo + timedelta(days=int(rng.betavariate(1.4, 1.0) * span))
        customers.append(
            Customer(
                customer_id=f"C{i:06d}",
                signup=signup,
                city=city,
                state=state,
                region=region,
                tier=tier,
                acq_channel=rng.choices(CHANNELS, weights=arch.channel_w, k=1)[0],
                arch=arch.name,
                talk=min(3.0, max(0.25, rng.lognormvariate(math.log(arch.talk), 0.45))),
                lenient=rng.gauss(0, 0.05),
                lang=pick_language(rng, region, state, city, tier),
            )
        )
    return customers


def build_world(rng: random.Random, n_customers: int, start: date, end: date) -> World:
    return World(build_catalog(rng), build_customers(rng, n_customers, start, end))
