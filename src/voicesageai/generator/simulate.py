"""Causal simulation: customers -> orders -> deliveries -> returns -> tickets -> feedback.

Planted issues (contracts/planted_issues.yaml) raise incident probabilities inside their
scope. Incidents lower a latent experience score which drives (a) tickets, (b) feedback
volume, sentiment and theme, and (c) the probability the customer orders again.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import pandas as pd

from .config import GeneratorConfig, Scenario
from .textgen import TextGen
from .world import (
    ARCH_BY_NAME,
    CATS,
    CHANNELS,
    COURIER_BY_REGION,
    COURIER_FACTOR,
    PAYMENTS,
    REGION_W,
    REGIONS,
    _pick_city,
    build_world,
    pick_language,
)

SEASON = {1: 1.05, 2: 0.90, 3: 1.0, 4: 0.95, 5: 1.0, 6: 0.95, 7: 1.10, 8: 1.05, 9: 1.0, 10: 1.35, 11: 1.50, 12: 1.15}
SEASON_MAX = 1.5
HOUR_W = [1, 1, 1, 1, 1, 2, 3, 5, 7, 8, 9, 10, 9, 8, 7, 7, 8, 9, 11, 13, 13, 11, 6, 3]
RETURN_BASE = {
    "Fashion": 0.17,
    "Electronics": 0.07,
    "Beauty & Personal Care": 0.05,
    "Home & Kitchen": 0.06,
    "Grocery": 0.02,
}
RETURN_ADD = {
    "poor_quality": 0.55,
    "wrong_item": 0.55,
    "damaged_packaging": 0.50,
    "not_as_described": 0.40,
    "size_fit": 0.40,
    "stale_expired": 0.50,
}
PROMISE_DAYS = {"Tier 1": 2, "Tier 2": 3, "Tier 3": 5}
GROCERY_PROMISE = {"Tier 1": 1, "Tier 2": 2, "Tier 3": 3}
TICKET_P = {
    "damaged_packaging": 0.60,
    "wrong_item": 0.60,
    "poor_quality": 0.45,
    "not_as_described": 0.40,
    "size_fit": 0.35,
    "stale_expired": 0.55,
    "refund_delay": 0.65,
    "return_pickup_issue": 0.55,
    "payment_failure": 0.35,
    "double_charge": 0.70,
    "price_discrepancy": 0.25,
    "hidden_charges": 0.20,
    "app_crash": 0.20,
    "checkout_bug": 0.15,
}
RES_BASE_H = {
    "Delivery": 20,
    "Product Quality": 36,
    "Refund/Return": 60,
    "Payment": 14,
    "Pricing": 24,
    "App/Website": 28,
    "Customer Service": 40,
    "Other": 12,
}
ORDER_TIME_THEMES = (
    "payment_failure",
    "app_crash",
    "checkout_bug",
    "price_discrepancy",
    "hidden_charges",
    "double_charge",
)
THEME_CAT = {"size_fit": "Fashion", "stale_expired": "Grocery"}
SOCIAL_THEMES = (
    "delivery_delay",
    "app_crash",
    "hidden_charges",
    "refund_delay",
    "unresponsive_support",
    "payment_failure",
    "stale_expired",
    "damaged_packaging",
)


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


@dataclass
class Dataset:
    tables: dict
    truth: dict
    planted: pd.DataFrame
    meta: dict


class Simulation:
    def __init__(self, cfg: GeneratorConfig):
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.scen = Scenario(cfg)
        self.themes = self.scen.themes
        self.tg = TextGen(self.rng, self.themes)
        self.start, self.end = self.scen.start, self.scen.end
        self.snap = cfg.as_of or datetime.combine(self.end, time(23, 59, 59))
        self.world = build_world(self.rng, cfg.n_customers, self.start, self.end)
        self.orders, self.items, self.deliveries = [], [], []
        self.tickets, self.feedback = [], []
        self.order_truth, self.ticket_truth, self.feedback_truth = [], [], []
        self._oid = self._tid = self._fid = 0

    # ------------------------------------------------------------------ run
    def run(self) -> Dataset:
        for c in self.world.customers:
            self._simulate_customer(c)
        self._extra_posts(int(0.04 * len(self.feedback)))
        return self._finalize()

    # ------------------------------------------------------------ customers
    def _next_date(self, d: date, mean: float) -> date:
        r = self.rng
        while True:
            d = d + timedelta(days=max(3, int(r.expovariate(1.0 / mean))))
            if d > self.end or r.random() < SEASON[d.month] / SEASON_MAX:
                return d

    def _simulate_customer(self, c) -> None:
        r = self.rng
        arch = ARCH_BY_NAME[c.arch]
        if r.random() < 0.05:
            return
        base = max(c.signup, self.start)
        d = base + timedelta(days=int(r.expovariate(1.0 / (5.0 if c.signup >= self.start else 25.0))))
        while d <= self.end:
            exp = self._place_order(c, arch, d)
            churn = arch.churn + 0.9 * max(0.0, 0.70 - exp)
            if exp > 0.88:
                churn *= 0.6
            if r.random() < min(churn, 0.9):
                break
            d = self._next_date(d, arch.gap * (1 + 1.2 * max(0.0, 0.70 - exp)))

    # --------------------------------------------------------------- orders
    def _place_order(self, c, arch, d: date) -> float:
        r, scen = self.rng, self.scen
        self._oid += 1
        oid = self._oid
        ts = datetime(d.year, d.month, d.day, r.choices(range(24), HOUR_W)[0], r.randrange(60), r.randrange(60))
        if ts > self.snap:  # feed "now" falls inside the last day: no orders from the future
            ts = self.snap - timedelta(seconds=r.randrange(60, 6 * 3600))
        channel = r.choices(CHANNELS, arch.channel_w)[0]
        payment = (
            r.choices(["UPI", "Card", "Wallet"], [0.55, 0.35, 0.10])[0]
            if channel == "Store"
            else r.choices(PAYMENTS, arch.pay_w)[0]
        )
        primary = r.choices(CATS, arch.cat_w)[0]
        sale_bonus = 0.08 if d.month in (1, 7, 8, 10, 11) else 0.0
        chosen: dict = {}
        for _ in range(r.choices([1, 2, 3, 4], [0.55, 0.28, 0.12, 0.05])[0]):
            cat = primary if r.random() < 0.72 else r.choices(CATS, arch.cat_w)[0]
            ps, cum = self.world.by_cat[cat]
            p = r.choices(ps, cum_weights=cum, k=1)[0]
            if p.product_id in chosen:
                continue
            qty = r.choices([1, 2, 3], [0.8, 0.15, 0.05])[0] if cat == "Grocery" else (1 if r.random() < 0.92 else 2)
            md = min(0.45, r.uniform(0, 0.25) + arch.markdown_bias + sale_bonus)
            chosen[p.product_id] = (p, qty, round(p.mrp * (1 - md), 2), md)
        items = list(chosen.values())
        cats = {i[0].category for i in items}
        subs = {i[0].sub_category for i in items}
        gross = round(sum(i[2] * i[1] for i in items), 2)
        coupon = round(min(gross * r.uniform(0.05, 0.20), 500), 2) if r.random() < arch.coupon_p else 0.0
        ship = 0.0 if (gross >= 499 or channel == "Store") else 49.0
        region = c.region

        o = dict(
            oid=oid,
            d=d,
            c=c,
            ts=ts,
            channel=channel,
            payment=payment,
            items=items,
            cats=cats,
            subs=subs,
            gross=gross,
            coupon=coupon,
            ship=ship,
            delay=0,
            delivered=None,
            promised=None,
            return_date=None,
            hidden_amt=None,
        )

        p_cancel = 0.035 + (0.03 if payment == "COD" else 0) + (0.01 if channel == "Marketplace" else 0)
        if r.random() < p_cancel:
            self._record_order(o, "Cancelled")
            self.order_truth.append(dict(oid=oid, incidents="", experience=0.55, delay_days=0, returned=False))
            return 0.55

        # ---- fulfilment
        if channel == "Store":
            courier, cf, promised_days = "InStore Pickup", 0.0, 1
        else:
            cb = COURIER_BY_REGION[region]
            courier = r.choices(list(cb), weights=list(cb.values()))[0]
            cf = COURIER_FACTOR[courier]
            table = GROCERY_PROMISE if cats == {"Grocery"} else PROMISE_DAYS
            promised_days = table[c.tier] + (1 if r.random() < 0.3 else 0)
        promised = d + timedelta(days=promised_days)
        delay = 0
        if channel != "Store":
            p_late = min(0.95, scen.prob("delivery_delay", d, region, channel, cats, subs) * cf)
            if r.random() < p_late:
                sev = scen.severity("delivery_delay", d, region, channel, cats, subs)
                delay = min(20, 1 + int(r.expovariate(1.0 / (1.5 + 4 * sev))))
            elif promised_days >= 2 and r.random() < 0.22:
                delay = -1
        failed = channel != "Store" and r.random() < 0.008
        delivered = promised + timedelta(days=delay)
        o.update(promised=promised, delay=delay, delivered=delivered, courier=courier)

        if not failed and delivered > self.end:  # still in transit at snapshot
            self._record_order(o, "In Transit")
            self.deliveries.append(
                dict(
                    oid=oid,
                    promised_date=promised,
                    delivered_date=None,
                    courier=courier,
                    delivery_status="In Transit",
                    return_flag=False,
                    refund_amount=0.0,
                )
            )
            self.order_truth.append(dict(oid=oid, incidents="", experience=0.70, delay_days=0, returned=False))
            return 0.70

        # ---- incidents
        incidents: dict[str, float] = {}
        if failed:
            o["delivered"] = promised + timedelta(days=5)
            o["delay"] = delay = 5
            incidents["delivery_delay"] = 0.50
        elif delay >= 2:
            incidents["delivery_delay"] = min(0.40, 0.10 * delay)
        for theme, spec in self.themes.items():
            if spec["stage"] != "order" or theme == "delivery_delay":
                continue
            if channel == "Store" and theme == "damaged_packaging":
                continue
            p = scen.prob(theme, d, region, channel, cats, subs)
            if p > 0 and r.random() < p:
                incidents[theme] = spec["penalty"]
        if "hidden_charges" in incidents:
            o["hidden_amt"] = r.choice([40, 59, 79, 99, 120])
            o["ship"] = ship = ship + o["hidden_amt"]

        # ---- returns
        returned = False
        if not failed:
            pr = max(RETURN_BASE[x] for x in cats) + sum(RETURN_ADD.get(t, 0) for t in incidents)
            if delay >= 5:
                pr += 0.10
            if r.random() < min(0.95, pr):
                rd = o["delivered"] + timedelta(days=r.randint(1, 7))
                if rd <= self.end:
                    returned, o["return_date"] = True, rd
        if returned:
            for theme, spec in self.themes.items():
                if spec["stage"] == "return":
                    p = scen.prob(theme, o["return_date"], region, channel, cats, subs)
                    if p > 0 and r.random() < p:
                        incidents[theme] = spec["penalty"]

        net = round(gross - coupon, 2)
        status = "Cancelled" if failed else ("Returned" if returned else "Delivered")
        dstatus = "Failed" if failed else ("Delayed" if delay >= 1 else "Delivered")
        self._record_order(o, status)
        self.deliveries.append(
            dict(
                oid=oid,
                promised_date=promised,
                delivered_date=None if failed else o["delivered"],
                courier=courier,
                delivery_status=dstatus,
                return_flag=returned,
                refund_amount=round(net + o["ship"], 2) if failed else (net if returned else 0.0),
            )
        )

        # ---- support ticket (may add support-stage incidents)
        tk = self._maybe_ticket(c, o, incidents)

        # ---- experience
        keep = 1.0
        for pen in incidents.values():
            keep *= 1 - pen
        exp = 0.80 + c.lenient + r.gauss(0, 0.07) - 0.9 * (1 - keep)
        if delay < 0:
            exp += 0.06
        if tk["helpful"]:
            exp += 0.06
        if tk["slow"]:
            exp -= 0.08
        eff_disc = coupon / gross + sum(i[3] for i in items) / len(items) if gross else 0
        o["good_value"] = eff_disc >= 0.30
        if o["delay"] < 0:
            o["fast"] = True
        exp = min(0.99, max(0.02, exp))
        self.order_truth.append(
            dict(oid=oid, incidents="|".join(incidents), experience=round(exp, 3), delay_days=delay, returned=returned)
        )
        self._maybe_feedback(c, o, incidents, exp, tk)
        return exp

    def _record_order(self, o, status) -> None:
        self.orders.append(
            dict(
                oid=o["oid"],
                customer_id=o["c"].customer_id,
                order_ts=o["ts"],
                channel=o["channel"],
                status=status,
                payment_method=o["payment"],
                order_value=o["gross"],
                discount=o["coupon"],
                shipping_fee=o["ship"],
            )
        )
        for p, qty, price, _ in o["items"]:
            self.items.append(dict(oid=o["oid"], product_id=p.product_id, quantity=qty, unit_price=price))

    # -------------------------------------------------------------- helpers
    def _ctx(self, o, theme: str | None) -> dict:
        r = self.rng
        items = o["items"]
        pick = None
        if theme == "poor_quality":
            pick = next((i for i in items if i[0].sub_category == "Earphones & Speakers"), None)
        elif theme in THEME_CAT:
            pick = next((i for i in items if i[0].category == THEME_CAT[theme]), None)
        p = (pick or r.choice(items))[0]
        ctx = {"nouns": p.nouns, "product_name": p.name, "sub_category": p.sub_category, "days": r.randint(3, 9)}
        if theme == "delivery_delay":
            ctx["days"] = max(2, o["delay"])
        elif theme == "refund_delay":
            ctx["days"] = r.randint(8, 21)
        elif theme == "unresponsive_support":
            ctx["days"] = r.randint(3, 10)
        if o.get("hidden_amt"):
            ctx["amt"] = o["hidden_amt"]
        return ctx

    def _lang(self, c) -> str:
        return c.lang if self.rng.random() < 0.85 else "en"

    # -------------------------------------------------------------- tickets
    def _maybe_ticket(self, c, o, incidents: dict) -> dict:
        r, scen = self.rng, self.scen
        none = {"helpful": False, "slow": False}
        weights = {}
        keep = 1.0
        for t in incidents:
            b = TICKET_P.get(t, 0.0)
            if t == "delivery_delay":
                b = min(0.7, 0.28 + 0.07 * o["delay"])
            if b > 0:
                weights[t] = b
                keep *= 1 - b
        p = 1 - keep
        if p > 0:
            p = min(0.9, p * (c.talk**0.35))
        if p > 0 and r.random() < p:
            trigger = r.choices(list(weights), weights=list(weights.values()))[0]
        elif r.random() < 0.012:
            trigger = None
        else:
            return none
        if trigger == "delivery_delay":
            base = o["promised"] + timedelta(days=1 + r.randrange(3))
        elif trigger in ("refund_delay", "return_pickup_issue"):
            base = (o["return_date"] or o["delivered"]) + timedelta(days=r.randint(4, 12))
        elif trigger in ORDER_TIME_THEMES:
            base = o["d"] + timedelta(days=r.randint(0, 1))
        elif trigger is None:
            base = o["d"] + timedelta(days=r.randint(0, 4))
        else:
            base = o["delivered"] + timedelta(days=r.randint(0, 3))
        created = datetime.combine(base, time(r.randint(8, 21), r.randrange(60), r.randrange(60)))
        if created > self.snap:
            return none
        region, channel, cats, subs = c.region, o["channel"], o["cats"], o["subs"]
        sup = {}
        for theme in ("unresponsive_support", "rude_support"):
            if r.random() < scen.prob(theme, created.date(), region, channel, cats, subs):
                sup[theme] = self.themes[theme]["penalty"]
        incidents.update(sup)
        pen = self.themes[trigger]["penalty"] if trigger else 0.0
        priority = r.choices(["Low", "Medium", "High"], [max(0.05, 0.55 - pen), 0.35, 0.10 + pen * 0.7])[0]
        cat = self.themes[trigger]["issue_category"] if trigger else "Other"
        res = r.lognormvariate(math.log(RES_BASE_H[cat]), 0.55)
        if cat == "Refund/Return" and "refund_delay" in incidents:
            sev = scen.severity("refund_delay", o["return_date"] or created.date(), region, channel, cats, subs)
            res *= 2.0 + 2.0 * sev
        unresp, rude = "unresponsive_support" in sup, "rude_support" in sup
        if unresp:
            sev = scen.severity("unresponsive_support", created.date(), region, channel, cats, subs)
            res *= 2.5 + 2.5 * sev
        if rude:
            res *= 1.1
        res *= {"Low": 1.3, "Medium": 1.0, "High": 0.75}[priority]
        open_p, esc_p = 0.02 + (0.10 if unresp else 0), 0.05 + (0.18 if unresp else 0)
        u = r.random()
        resolved, status, esc = None, "Open", False
        if u >= open_p:
            esc = u < open_p + esc_p
            if esc:
                res *= 1.8
            resolved = created + timedelta(hours=res)
            status = "Escalated" if esc else "Resolved"
            if resolved > self.snap:
                resolved, status = None, ("Escalated" if esc else "Open")
        csat, reopened, res_h = None, False, None
        if resolved is not None:
            res_h = (resolved - created).total_seconds() / 3600.0
            if r.random() < (0.40 if esc else 0.55):
                f = 4.6 - 1.1 * min(res_h / 48.0, 2.2) - (0.9 if rude else 0) - (0.5 if unresp else 0) + r.gauss(0, 0.6)
                csat = int(max(1, min(5, round(f))))
            reopened = r.random() < (
                0.04 + (0.25 if csat is not None and csat <= 2 else 0) + (0.12 if unresp else 0) + (0.06 if esc else 0)
            )
        secondary = None
        others = [t for t in incidents if t != trigger and t in weights]
        if trigger and others and r.random() < 0.25:
            secondary = r.choice(others)
        lang = c.lang if r.random() < 0.9 else "en"
        text, flags = self.tg.ticket(trigger, lang, self._ctx(o, trigger), secondary)
        self._tid += 1
        self.tickets.append(
            dict(
                tid=self._tid,
                oid=o["oid"],
                customer_id=c.customer_id,
                created_ts=created,
                resolved_ts=resolved,
                contact_channel=r.choices(["Phone", "Chat", "Email", "Social"], [0.35, 0.35, 0.20, 0.10])[0],
                issue_category=cat,
                priority=priority,
                status=status,
                csat_score=csat,
                reopened_flag=reopened,
                ticket_text=None if r.random() < 0.04 else text,
            )
        )
        self.ticket_truth.append(
            dict(
                tid=self._tid,
                true_theme=trigger or "general_neutral",
                secondary_theme=flags["secondary_theme"],
                incidents="|".join(incidents),
                language=lang,
                pii_injected=flags["pii"],
            )
        )
        helpful = resolved is not None and not esc and res_h < 24 and not sup and r.random() < 0.6
        slow = res_h is not None and res_h > 96
        return {"helpful": helpful, "slow": slow, "resolved": resolved}

    # ------------------------------------------------------------- feedback
    def _maybe_feedback(self, c, o, incidents: dict, exp: float, tk: dict) -> None:
        r = self.rng
        p = 0.17 * c.talk * (1.8 if exp < 0.45 else (1.15 if exp > 0.85 else 1.0))
        if tk["helpful"]:
            p *= 2.5  # customers thank fast support
        if o["return_date"]:
            p *= 1.4
        if r.random() >= min(p, 0.85):
            return
        source = r.choices(["review", "survey", "social"], [0.55, 0.30, 0.15] if exp >= 0.5 else [0.45, 0.30, 0.25])[0]
        p_neg = sigmoid((0.52 - exp) / 0.06)
        p_pos = sigmoid((exp - 0.72) / 0.06) * (1 - p_neg)
        u = r.random()
        sentiment = "negative" if u < p_neg else ("positive" if u < p_neg + p_pos else "neutral")
        names = list(incidents)
        secondary = None
        if sentiment == "negative":
            if names:
                theme = r.choices(names, weights=[incidents[t] for t in names])[0]
                rest = [t for t in names if t != theme]
                if rest and r.random() < 0.35:
                    secondary = r.choice(rest)
                elif r.random() < 0.12:
                    secondary = "great_quality"
            else:
                theme = "other_negative"
        elif sentiment == "positive":
            cands = [("great_quality", 0.35), ("other_positive", 0.15)]
            if o["delay"] <= 0:
                cands.append(("fast_delivery", 0.30 if o["delay"] < 0 else 0.12))
            if o.get("good_value"):
                cands.append(("good_value", 0.25))
            if tk["helpful"]:
                cands.append(("helpful_support", 0.80))
            theme = r.choices([x[0] for x in cands], weights=[x[1] for x in cands])[0]
            if r.random() < 0.15:
                alt = [x[0] for x in cands if x[0] != theme]
                secondary = r.choice(alt) if alt else None
        else:
            theme = min(names, key=lambda t: incidents[t]) if names and r.random() < 0.45 else "general_neutral"
        lang = self._lang(c)
        sarcastic = sentiment == "negative" and lang in ("en", "hinglish") and r.random() < 0.03
        text, flags = self.tg.feedback(
            theme, sentiment, lang, source, self._ctx(o, theme), secondary=secondary, sarcastic=sarcastic
        )
        score = sigmoid((exp - 0.5) / 0.15)  # experience -> 0..1 satisfaction
        rating = int(max(1, min(5, round(1 + 4 * score + r.gauss(0, 0.5)))))
        if r.random() < 0.03:
            rating = r.randint(1, 5)
        nps = int(max(0, min(10, round(10 * score + r.gauss(0, 1.5)))))
        if r.random() < 0.03:
            nps = r.randint(0, 10)
        base = o["delivered"]
        if source == "survey":
            if tk.get("resolved") and r.random() < 0.5:
                base = max(base, tk["resolved"].date())
            lag = 1 + int(r.expovariate(1 / 1.5))
        elif source == "review":
            lag = 2 + int(r.expovariate(1 / 4.0))
        else:
            lag = int(r.expovariate(1 / 3.0))
        created = datetime.combine(base + timedelta(days=lag), time(r.randint(7, 23), r.randrange(60), r.randrange(60)))
        if created > self.snap:
            return
        cust, order_id, product_id = c.customer_id, o["oid"], None
        if source == "review":
            product_id = r.choice(o["items"])[0].product_id
            rating = rating if r.random() < 0.98 else None
            nps = None
        elif source == "survey":
            rating = rating if r.random() < 0.85 else None
            nps = nps if r.random() < 0.90 else None
        else:
            rating = nps = None
            if r.random() >= 0.35:
                order_id = None
                if r.random() < 0.5:
                    cust = None
        self._add_feedback(
            source,
            cust,
            order_id,
            product_id,
            created,
            rating,
            nps,
            text,
            lang,
            sentiment,
            theme,
            flags,
            exp,
            c.region,
            o["channel"],
            sarcastic,
        )

    def _add_feedback(
        self,
        source,
        cust,
        order_id,
        product_id,
        created,
        rating,
        nps,
        text,
        lang,
        sentiment,
        theme,
        flags,
        exp,
        region,
        channel,
        sarcastic,
    ) -> None:
        self._fid += 1
        self.feedback.append(
            dict(
                fid=self._fid,
                source=source,
                customer_id=cust,
                oid=order_id,
                product_id=product_id,
                created_ts=created,
                rating=rating,
                nps_score=nps,
                feedback_text=text,
                language=lang,
            )
        )
        self.feedback_truth.append(
            dict(
                fid=self._fid,
                true_sentiment=sentiment,
                true_theme=theme,
                secondary_theme=flags["secondary_theme"],
                is_sarcastic=flags["is_sarcastic"],
                pii_injected=flags["pii"],
                is_spam=False,
                experience_score=round(exp, 3),
                region=region,
                channel=channel,
                language=lang,
            )
        )

    def _extra_posts(self, n: int) -> None:
        """Brand-level social posts not linked to any order or customer."""
        r, scen = self.rng, self.scen
        span = (self.end - self.start).days
        for _ in range(n):
            d = self.start + timedelta(days=r.randrange(span + 1))
            if r.random() >= SEASON[d.month] / SEASON_MAX:
                d = self.start + timedelta(days=r.randrange(span + 1))
            region = r.choices(REGIONS, weights=REGION_W)[0]
            elig = [i for i in scen.active_issues(d) if i.theme in SOCIAL_THEMES]
            channel = "App"
            if elig and r.random() < 0.6:
                iss = r.choices(elig, weights=[i.severity for i in elig])[0]
                theme, sentiment = iss.theme, "negative"
                if iss.region != "ALL":
                    region = iss.region
            else:
                roll = r.random()
                if roll < 0.35:
                    theme, sentiment = r.choice(["other_negative", "price_discrepancy", "delivery_delay"]), "negative"
                elif roll < 0.75:
                    theme, sentiment = r.choice(["other_positive", "good_value", "fast_delivery"]), "positive"
                else:
                    theme, sentiment = "general_neutral", "neutral"
            city, state, tier = _pick_city(r, region)
            lang = pick_language(r, region, state, city, tier)
            text, flags = self.tg.feedback(
                theme, sentiment, lang, "social", {"nouns": ("order",), "days": r.randint(3, 8)}
            )
            created = datetime.combine(d, time(r.randint(7, 23), r.randrange(60), r.randrange(60)))
            self._add_feedback(
                "social",
                None,
                None,
                None,
                created,
                None,
                None,
                text,
                lang,
                sentiment,
                theme,
                flags,
                0.5,
                region,
                channel,
                False,
            )

    # ------------------------------------------------------------ finalize
    def _finalize(self) -> Dataset:
        w = self.world
        o = pd.DataFrame(self.orders).sort_values(["order_ts", "oid"]).reset_index(drop=True)
        o["order_id"] = [f"O{i:08d}" for i in range(1, len(o) + 1)]
        omap = dict(zip(o["oid"], o["order_id"]))
        o_final = o[
            [
                "order_id",
                "customer_id",
                "order_ts",
                "channel",
                "status",
                "payment_method",
                "order_value",
                "discount",
                "shipping_fee",
            ]
        ]

        it = pd.DataFrame(self.items)
        it["order_id"] = it["oid"].map(omap)
        it = (
            it[["order_id", "product_id", "quantity", "unit_price"]]
            .sort_values(["order_id", "product_id"])
            .reset_index(drop=True)
        )

        dl = pd.DataFrame(self.deliveries)
        dl["order_id"] = dl["oid"].map(omap)
        dl = (
            dl[
                [
                    "order_id",
                    "promised_date",
                    "delivered_date",
                    "courier",
                    "delivery_status",
                    "return_flag",
                    "refund_amount",
                ]
            ]
            .sort_values("order_id")
            .reset_index(drop=True)
        )

        tk = pd.DataFrame(self.tickets).sort_values(["created_ts", "tid"]).reset_index(drop=True)
        tmap = {t: f"T{i:07d}" for i, t in enumerate(tk["tid"], 1)}
        tk["ticket_id"] = tk["tid"].map(tmap)
        tk["order_id"] = tk["oid"].map(omap)
        tk["csat_score"] = tk["csat_score"].astype("Int64")
        tk_final = tk[
            [
                "ticket_id",
                "order_id",
                "customer_id",
                "created_ts",
                "resolved_ts",
                "contact_channel",
                "issue_category",
                "priority",
                "status",
                "csat_score",
                "reopened_flag",
                "ticket_text",
            ]
        ]

        fb = pd.DataFrame(self.feedback).sort_values(["created_ts", "fid"]).reset_index(drop=True)
        fmap = {t: f"F{i:07d}" for i, t in enumerate(fb["fid"], 1)}
        fb["feedback_id"] = fb["fid"].map(fmap)
        fb["order_id"] = fb["oid"].map(omap)
        fb["rating"] = fb["rating"].astype("Int64")
        fb["nps_score"] = fb["nps_score"].astype("Int64")
        fb_final = fb[
            [
                "feedback_id",
                "source",
                "customer_id",
                "order_id",
                "product_id",
                "created_ts",
                "rating",
                "nps_score",
                "feedback_text",
                "language",
            ]
        ]

        # loyalty tier from realised net revenue (percentile among buyers)
        valid = o[o["status"].isin(["Delivered", "In Transit"])]
        rev = (
            (valid["order_value"] - valid["discount"]).groupby(valid["customer_id"]).sum().sort_values(ascending=False)
        )
        tier = {}
        n = len(rev)
        for rank, cid in enumerate(rev.index):
            q = rank / max(1, n)
            tier[cid] = "Gold" if q < 0.08 else ("Silver" if q < 0.28 else ("Bronze" if q < 0.60 else None))
        cust = pd.DataFrame(
            [
                dict(
                    customer_id=c.customer_id,
                    signup_date=c.signup,
                    city=c.city,
                    state=c.state,
                    region=c.region,
                    city_tier=c.tier,
                    acquisition_channel=c.acq_channel,
                    loyalty_tier=tier.get(c.customer_id),
                )
                for c in w.customers
            ]
        )
        prod = pd.DataFrame(
            [
                dict(
                    product_id=p.product_id,
                    sku=p.sku,
                    product_name=p.name,
                    category=p.category,
                    sub_category=p.sub_category,
                    brand=p.brand,
                    mrp=p.mrp,
                    unit_cost=p.unit_cost,
                )
                for p in w.products
            ]
        )

        ot = pd.DataFrame(self.order_truth)
        ot["order_id"] = ot["oid"].map(omap)
        tt = pd.DataFrame(self.ticket_truth)
        tt["ticket_id"] = tt["tid"].map(tmap)
        ft = pd.DataFrame(self.feedback_truth)
        ft["feedback_id"] = ft["fid"].map(fmap)
        truth = dict(
            order_incidents=ot[["order_id", "incidents", "experience", "delay_days", "returned"]]
            .sort_values("order_id")
            .reset_index(drop=True),
            ticket_labels=tt[["ticket_id", "true_theme", "secondary_theme", "incidents", "language", "pii_injected"]]
            .sort_values("ticket_id")
            .reset_index(drop=True),
            feedback_labels=ft[
                [
                    "feedback_id",
                    "true_sentiment",
                    "true_theme",
                    "secondary_theme",
                    "is_sarcastic",
                    "is_spam",
                    "pii_injected",
                    "experience_score",
                    "region",
                    "channel",
                    "language",
                ]
            ]
            .sort_values("feedback_id")
            .reset_index(drop=True),
            customer_truth=pd.DataFrame(
                [
                    dict(
                        customer_id=c.customer_id,
                        archetype=c.arch,
                        language_pref=c.lang,
                        talkativeness=round(c.talk, 3),
                        region=c.region,
                    )
                    for c in w.customers
                ]
            ),
        )
        planted = pd.DataFrame(
            [
                dict(
                    issue_id=i.id,
                    theme=i.theme,
                    category=i.category,
                    sub_category=i.sub_category,
                    region=i.region,
                    channel=i.channel,
                    start_date=i.start,
                    end_date=min(i.end, self.end),
                    severity=i.severity,
                    story=i.story,
                )
                for i in self.scen.issues
            ]
        )
        tables = dict(
            customers=cust,
            products=prod,
            orders=o_final,
            order_items=it,
            deliveries=dl,
            support_tickets=tk_final,
            feedback=fb_final,
        )
        meta = dict(
            seed=self.cfg.seed,
            scale=self.cfg.scale,
            n_customers=self.cfg.n_customers,
            start=str(self.start),
            end=str(self.end),
            rows={k: int(len(v)) for k, v in tables.items()},
        )
        return Dataset(tables=tables, truth=truth, planted=planted, meta=meta)
