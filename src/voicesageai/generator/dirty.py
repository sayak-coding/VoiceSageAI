"""Realistic defect injection with a complete log, so the DQ layer can be scored on recall."""

from __future__ import annotations

import random
from datetime import date

import pandas as pd

from ..contracts import column_types, load_contracts
from .textgen import TextGen


def _future(v) -> str:
    """The same timestamp moved into the future: at least two years on, and always after the real current year, so the
    defect stays a future date whenever the feed is run."""
    s = str(v)
    year = max(int(s[:4]) + 2, date.today().year + 1)
    if s[5:10] == "02-29":  # not a leap day in the target year
        s = s[:5] + "02-28" + s[10:]
    return f"{year}{s[4:]}"


def to_raw(tables: dict, contracts: dict | None = None) -> dict:
    """Render typed tables as the string-ish frames a source system would export."""
    c = contracts or load_contracts()
    raw = {}
    for name, df in tables.items():
        df = df.copy()
        for col, typ in column_types(name, c).items():
            if typ == "datetime":
                df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d %H:%M:%S").where(df[col].notna(), None)
            elif typ == "date":
                df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d").where(df[col].notna(), None)
        for col in df.columns:
            if str(df[col].dtype) == "Int64":
                df[col] = df[col].astype(object).where(df[col].notna(), None)
        raw[name] = df.reset_index(drop=True)
    return raw


def _present(v) -> bool:
    """A real value: not None, not NaN (pandas stores missing cells as NaN, which is truthy) and not an empty string."""
    return v is not None and v == v and v != ""


def _unchanged(old, new) -> bool:
    gone = lambda v: v is None or v != v  # noqa: E731 - None and NaN both mean "missing"
    return (gone(old) and gone(new)) or (not gone(old) and not gone(new) and old == new)


class Injector:
    def __init__(self, raw: dict, truth: dict, rate: float, rng: random.Random, tg: TextGen):
        self.raw, self.truth, self.rate, self.rng, self.tg = raw, truth, rate, rng, tg
        self.log: list[dict] = []
        self.c = load_contracts()
        self._touched: set = set()  # (table, row, column) cells already mutated

    # ---- helpers
    def _rows(self, table: str, mult: float) -> list[int]:
        n = len(self.raw[table])
        k = int(round(n * self.rate * mult))
        return self.rng.sample(range(n), min(k, n)) if k else []

    def _key(self, table: str, i: int) -> str:
        pk = self.c["tables"][table]["primary_key"]
        return "|".join(str(self.raw[table].at[i, k]) for k in pk)

    def _set(self, table, rows, col, fn, dtype, force_object=True):
        df = self.raw[table]
        if force_object and df[col].dtype != object:
            df[col] = df[col].astype(object)
        for i in rows:
            if (table, i, col) in self._touched:
                continue
            self._touched.add((table, i, col))
            old = df.at[i, col]
            new = fn(old)
            if _unchanged(old, new):  # nothing was actually damaged (for example a missing value made missing again)
                continue
            df.at[i, col] = new
            self.log.append(
                dict(
                    table=table,
                    row_key=self._key(table, i),
                    column=col,
                    defect_type=dtype,
                    original_value=old,
                    injected_value=new,
                )
            )

    # ---- value defects
    def value_defects(self) -> None:
        r = self.rng
        casing = lambda v: r.choice([str(v).lower(), str(v).upper(), f" {v} ", f"{v} "])
        eu_dt = lambda v: f"{str(v)[8:10]}/{str(v)[5:7]}/{str(v)[0:4]} {str(v)[11:16]}"
        eu_d = lambda v: f"{str(v)[8:10]}/{str(v)[5:7]}/{str(v)[0:4]}"
        # customers
        self._set("customers", self._rows("customers", 1.0), "region", casing, "category_format")
        self._set("customers", self._rows("customers", 0.5), "city", lambda v: None, "missing_required")
        self._set("customers", self._rows("customers", 0.5), "signup_date", eu_d, "date_format")
        self._set("customers", self._rows("customers", 0.2), "loyalty_tier", lambda v: "Platinum", "invalid_category")
        # products
        self._set("products", self._rows("products", 0.8), "mrp", lambda v: -abs(float(v)), "range_violation")
        self._set("products", self._rows("products", 0.8), "brand", lambda v: None, "missing_required")
        self._set("products", self._rows("products", 1.0), "product_name", lambda v: f"  {v}  ", "whitespace")
        # orders
        self._set("orders", self._rows("orders", 1.0), "channel", casing, "category_format")
        self._set("orders", self._rows("orders", 0.3), "payment_method", lambda v: None, "missing_required")
        self._set("orders", self._rows("orders", 0.2), "order_value", lambda v: -abs(float(v)), "range_violation")
        self._set("orders", self._rows("orders", 0.6), "order_ts", eu_dt, "date_format")
        self._set(
            "orders",
            self._rows("orders", 0.1),
            "order_ts",
            _future,
            "future_date",
        )
        self._set("orders", self._rows("orders", 0.2), "status", lambda v: "Dispatched", "invalid_category")
        self._set("orders", self._rows("orders", 0.2), "customer_id", lambda v: "C999999", "orphan_foreign_key")
        # order_items
        self._set(
            "order_items", self._rows("order_items", 0.2), "quantity", lambda v: r.choice([0, -1]), "range_violation"
        )
        self._set(
            "order_items", self._rows("order_items", 0.1), "unit_price", lambda v: -abs(float(v)), "range_violation"
        )
        self._set("order_items", self._rows("order_items", 0.2), "product_id", lambda v: "P9999", "orphan_foreign_key")
        # deliveries
        self._set(
            "deliveries", self._rows("deliveries", 0.5), "delivered_date",
            lambda v: eu_d(v) if _present(v) else v, "date_format",
        )  # fmt: skip
        self._set("deliveries", self._rows("deliveries", 0.5), "delivery_status", casing, "category_format")
        self._set("deliveries", self._rows("deliveries", 0.3), "courier", lambda v: None, "missing_required")
        self._set(
            "deliveries",
            self._rows("deliveries", 0.1),
            "refund_amount",
            lambda v: -abs(float(v)) - 1,
            "range_violation",
        )
        # tickets
        t = self.raw["support_tickets"]
        swap = [i for i in self._rows("support_tickets", 0.8) if _present(t.at[i, "resolved_ts"])][:]
        for i in swap:  # resolved before created
            self._touched.update({("support_tickets", i, "created_ts"), ("support_tickets", i, "resolved_ts")})
            old = t.at[i, "resolved_ts"]
            t.at[i, "resolved_ts"] = t.at[i, "created_ts"]
            t.at[i, "created_ts"] = old
            self.log.append(
                dict(
                    table="support_tickets",
                    row_key=self._key("support_tickets", i),
                    column="created_ts|resolved_ts",
                    defect_type="inconsistent_timestamps",
                    original_value=old,
                    injected_value=t.at[i, "created_ts"],
                )
            )
        self._set(
            "support_tickets",
            self._rows("support_tickets", 0.3),
            "csat_score",
            lambda v: r.choice([0, 7]),
            "range_violation",
        )
        self._set("support_tickets", self._rows("support_tickets", 0.5), "issue_category", casing, "category_format")
        self._set("support_tickets", self._rows("support_tickets", 0.6), "created_ts", eu_dt, "date_format")
        self._set(
            "support_tickets", self._rows("support_tickets", 0.3), "customer_id", lambda v: str(v).lower(), "id_format"
        )
        # feedback
        self._set("feedback", self._rows("feedback", 0.3), "rating", lambda v: r.choice([0, 6]), "range_violation")
        self._set("feedback", self._rows("feedback", 0.2), "nps_score", lambda v: r.choice([-1, 11]), "range_violation")
        self._set("feedback", self._rows("feedback", 0.6), "source", casing, "category_format")
        self._set(
            "feedback",
            self._rows("feedback", 0.3),
            "language",
            lambda v: r.choice(["english", "Hindi", "EN"]),
            "invalid_category",
        )
        self._set("feedback", self._rows("feedback", 0.6), "created_ts", eu_dt, "date_format")
        self._set(
            "feedback",
            self._rows("feedback", 0.1),
            "created_ts",
            _future,
            "future_date",
        )
        self._set(
            "feedback",
            self._rows("feedback", 0.4),
            "order_id",
            lambda v: "O99999999" if _present(v) else v,
            "orphan_foreign_key",
        )
        self._set(
            "feedback",
            self._rows("feedback", 0.3),
            "customer_id",
            lambda v: str(v).lower() if _present(v) else v,
            "id_format",
        )
        self._set(
            "feedback",
            self._rows("feedback", 0.5),
            "feedback_text",
            lambda v: str(v).replace("&", "&amp;").replace("'", "&#39;"),
            "html_entities",
        )
        self._set(
            "feedback",
            self._rows("feedback", 0.5),
            "feedback_text",
            lambda v: str(v).replace("'", "â€™").replace("-", "â€“"),
            "mojibake",
        )
        self._set(
            "feedback",
            self._rows("feedback", 0.5),
            "feedback_text",
            lambda v: "   " + str(v).replace(" ", "  ", 2) + "  ",
            "whitespace",
        )
        self._set("feedback", self._rows("feedback", 0.3), "feedback_text", lambda v: "", "empty_text")
        self._set(
            "support_tickets",
            self._rows("support_tickets", 0.5),
            "ticket_text",
            lambda v: ("  " + str(v) + "  ") if _present(v) else v,
            "whitespace",
        )

    # ---- structural defects
    def structural_defects(self) -> None:
        r = self.rng
        for table, mult in (
            ("customers", 0.3),
            ("orders", 0.4),
            ("order_items", 0.3),
            ("deliveries", 0.2),
            ("support_tickets", 0.3),
            ("feedback", 0.8),
        ):
            rows = self._rows(table, mult)
            dup = self.raw[table].iloc[rows]
            for i in rows:
                self.log.append(
                    dict(
                        table=table,
                        row_key=self._key(table, i),
                        column="*",
                        defect_type="duplicate_row",
                        original_value="",
                        injected_value="exact copy",
                    )
                )
            self.raw[table] = pd.concat([self.raw[table], dup], ignore_index=True)
        # near-duplicate feedback/tickets: same content, new id, seconds apart
        fb = self.raw["feedback"]
        base_n = len(self.truth["feedback_labels"])
        rows = r.sample(range(base_n), min(base_n, int(round(base_n * self.rate * 0.6))))
        near = fb.iloc[rows].copy()
        new_ids, tl = [], []
        lab = self.truth["feedback_labels"].set_index("feedback_id")
        for j, (i, row) in enumerate(near.iterrows()):
            nid = f"F{900000 + j:07d}"
            old = row["feedback_id"]
            new_ids.append(nid)
            ts = pd.to_datetime(row["created_ts"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
            near.at[i, "created_ts"] = (
                (ts + pd.Timedelta(seconds=r.randint(5, 120))).strftime("%Y-%m-%d %H:%M:%S")
                if pd.notna(ts)
                else row["created_ts"]
            )
            if old in lab.index:
                rec = lab.loc[old].to_dict()
                rec["feedback_id"] = nid
                tl.append(rec)
            self.log.append(
                dict(
                    table="feedback",
                    row_key=nid,
                    column="*",
                    defect_type="near_duplicate",
                    original_value=old,
                    injected_value="new id, same content",
                )
            )
        near["feedback_id"] = new_ids
        self.raw["feedback"] = pd.concat([self.raw["feedback"], near], ignore_index=True)
        # spam / bot reviews
        n_spam = int(round(len(self.raw["feedback"]) * self.rate * 0.25))
        spam_rows, spam_lab = [], []
        for j in range(n_spam):
            sid = f"F{800000 + j:07d}"
            spam_ts = (
                f"2025-{r.randint(1, 12):02d}-{r.randint(1, 28):02d} "
                f"{r.randint(0, 23):02d}:{r.randint(0, 59):02d}:{r.randint(0, 59):02d}"
            )
            spam_rows.append(
                dict(
                    feedback_id=sid,
                    source=r.choice(["review", "social"]),
                    customer_id=None,
                    order_id=None,
                    product_id=None,
                    created_ts=spam_ts,
                    rating=5,
                    nps_score=None,
                    feedback_text=self.tg.spam(),
                    language="en",
                )
            )
            spam_lab.append(
                dict(
                    feedback_id=sid,
                    true_sentiment="neutral",
                    true_theme="general_neutral",
                    secondary_theme=None,
                    is_sarcastic=False,
                    is_spam=True,
                    pii_injected=None,
                    experience_score=None,
                    region=None,
                    channel=None,
                    language="en",
                )
            )
            self.log.append(
                dict(
                    table="feedback",
                    row_key=sid,
                    column="*",
                    defect_type="spam_review",
                    original_value="",
                    injected_value="bot/promotional text",
                )
            )
        if spam_rows:
            self.raw["feedback"] = pd.concat([self.raw["feedback"], pd.DataFrame(spam_rows)], ignore_index=True)
        extra = pd.DataFrame(tl + spam_lab)
        if len(extra):
            self.truth["feedback_labels"] = pd.concat([self.truth["feedback_labels"], extra], ignore_index=True)

    def pii_log(self) -> None:
        for name, tbl, key, lab in (
            ("feedback", "feedback", "feedback_id", self.truth["feedback_labels"]),
            ("support_tickets", "support_tickets", "ticket_id", self.truth["ticket_labels"]),
        ):
            hit = lab[lab["pii_injected"].notna()]
            for _, row in hit.iterrows():
                self.log.append(
                    dict(
                        table=tbl,
                        row_key=row[key],
                        column="feedback_text" if name == "feedback" else "ticket_text",
                        defect_type=f"pii_{row['pii_injected']}",
                        original_value="",
                        injected_value="contact detail in free text",
                    )
                )

    def run(self):
        self.value_defects()
        self.structural_defects()
        self.pii_log()
        return self.raw, self.truth, pd.DataFrame(self.log)
