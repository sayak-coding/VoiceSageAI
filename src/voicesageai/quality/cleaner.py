"""The cleaning engine: raw string tables in, clean typed tables + quarantine + audit trail out.

Principles
  1. Nothing disappears silently: input rows == clean rows + quarantined rows, per table (enforced).
  2. Repair only what is recoverable with certainty-by-rule (case, whitespace, date format, encoding, sign);
     otherwise null the value (never invent) or quarantine the row.
  3. Every change is one row in the audit trail: table, row_key, column, rule, action, before, after.
     Free-text columns never store before/after values (they may contain personal data).
  4. Rules are declared in contracts/dq_policy.yaml and the source contracts, not hidden in code.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..contracts import allowed_values, load_contracts
from . import text as T
from .policy import load_policy

DT_FMTS = ["%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S"]
D_FMTS = ["%Y-%m-%d", "%d/%m/%Y"]
BOOL_MAP = {"true": True, "1": True, "false": False, "0": False}
TEXT_COLS = {"products": ["product_name"], "support_tickets": ["ticket_text"], "feedback": ["feedback_text"]}
EVENT_TS = {"orders": "order_ts", "support_tickets": "created_ts", "feedback": "created_ts"}
ID_COLS = {
    "customers": [], "orders": ["customer_id"], "support_tickets": ["customer_id", "order_id"],
    "feedback": ["customer_id", "order_id", "product_id"],
}  # fmt: skip


def _num_or_none(v):
    return None if pd.isna(v) else v


EVENT_COLS = ["table", "row_key", "column", "rule", "action", "before", "after"]


@dataclass
class CleanResult:
    tables: dict
    quarantine: dict
    audit: pd.DataFrame
    input_rows: dict

    def reconciliation(self) -> pd.DataFrame:
        rows = [
            dict(
                table=t, input_rows=n, clean_rows=len(self.tables[t]), quarantined_rows=len(self.quarantine[t]),
                balanced=n == len(self.tables[t]) + len(self.quarantine[t]),
            )
            for t, n in self.input_rows.items()
        ]  # fmt: skip
        return pd.DataFrame(rows)


class Cleaner:
    def __init__(self, raw: dict, contracts: dict | None = None, policy: dict | None = None):
        self.c = contracts or load_contracts()
        self.p = policy or load_policy()
        self.raw = {t: self._as_text(df) for t, df in raw.items()}
        self.w: dict[str, pd.DataFrame] = {}
        self.events: list[pd.DataFrame] = []
        self.quar: dict[str, list[pd.DataFrame]] = {t: [] for t in self.raw}
        self.flags: dict[str, dict] = {t: {} for t in self.raw}
        self.qkeys: dict[str, set] = {t: set() for t in self.raw}
        as_of = (
            pd.Timestamp.now().normalize() if str(self.p["as_of"]).lower() == "today" else pd.Timestamp(self.p["as_of"])
        )
        self.cutoff = as_of + pd.Timedelta(days=int(self.p["future_tolerance_days"]) + 1)

    # ------------------------------------------------------------------ plumbing
    @staticmethod
    def _as_text(df: pd.DataFrame) -> pd.DataFrame:
        """Every value as text or None, so frames built in memory behave exactly like landed CSV files."""
        df = df.reset_index(drop=True).astype(object)
        return df.where(df.notna(), None).map(lambda v: v if v is None or isinstance(v, str) else str(v))

    def _fields(self, table):
        return self.c["tables"][table]["fields"]

    def _start(self, table):
        df = self.raw[table].copy()
        pk = self.c["tables"][table]["primary_key"]
        df["_rk"] = df[pk].astype(str).agg("|".join, axis=1) if len(df) else pd.Series(dtype=str)
        df["_ri"] = range(len(df))
        self.w[table] = df

    def _ev(self, table, rk, column, rule, action, before=None, after=None):
        rk = list(rk)
        n = len(rk)
        if not n:
            return
        blank = [None] * n

        def vals(x):
            if x is None:
                return blank
            return [x] * n if isinstance(x, str) else list(x)

        keep = column not in TEXT_COLS.get(table, [])
        self.events.append(
            pd.DataFrame(
                {
                    "table": table, "row_key": rk, "column": column, "rule": rule, "action": action,
                    "before": vals(before) if keep else blank,
                    "after": vals(after) if keep else blank,
                }
            )
        )  # fmt: skip

    def _flag(self, table, mask, rule, detail=""):
        """Record that rows violate `rule`. Rows keep flowing through the remaining checks (so every violated rule
        is audited) and are moved to quarantine by `_flush`; the first rule raised becomes the primary reason."""
        df = self.w[table]
        mask = mask.fillna(False).astype(bool)
        if not mask.any():
            return
        bad = df[mask]
        self._ev(table, bad["_rk"], "*", rule, "quarantined", None, None)
        for ri in bad["_ri"]:
            self.flags[table].setdefault(int(ri), []).append((rule, detail))

    def _flush(self, table):
        flags = self.flags[table]
        if not flags:
            return
        df = self.w[table]
        mask = df["_ri"].isin(list(flags))
        bad = df[mask]
        src = self.raw[table].iloc[bad["_ri"].to_numpy()].copy()
        src.insert(0, "row_key", bad["_rk"].to_numpy())
        src["dq_rule"] = [flags[int(i)][0][0] for i in bad["_ri"]]
        src["dq_detail"] = ["; ".join(f"{r}:{d}" if d else r for r, d in flags[int(i)]) for i in bad["_ri"]]
        self.quar[table].append(src)
        self.qkeys[table].update(bad["_rk"])
        self.w[table] = df[~mask].reset_index(drop=True)
        self.flags[table] = {}

    def _set(self, table, col, new, rule, action="repaired", mask=None):
        """Assign `new` to df[col] where it differs (or where mask); audit each change."""
        df = self.w[table]
        old = df[col]
        diff = (new != old) & ~(new.isna() & old.isna()) if mask is None else mask
        diff = diff.fillna(False)
        if diff.any():
            self._ev(table, df.loc[diff, "_rk"], col, rule, action, old[diff], new[diff])
            df[col] = old.where(~diff, new)

    # ------------------------------------------------------------------ typed column helpers
    def _category(self, table, col, aliases=None, on_invalid="null"):
        df = self.w[table]
        spec = self._fields(table)[col]
        mp = {str(a).lower(): a for a in allowed_values(spec, self.c)}
        mp.update(aliases or {})
        s = df[col]
        new = s.str.strip().str.lower().map(mp)
        present = s.notna()
        self._set(table, col, new.where(new.notna(), s), "category_format", mask=present & new.notna() & (new != s))
        invalid = present & new.isna()
        if invalid.any():
            self._ev(table, df.loc[invalid, "_rk"], col, "invalid_category", "nulled", s[invalid], None)
            df[col] = df[col].where(~invalid, None)
        return invalid

    def _ids(self, table, cols):
        df = self.w[table]
        for col in cols:
            s = df[col]
            self._set(table, col, s.str.strip().str.upper().where(s.notna(), None), "id_format")

    def _parse_time(self, s, kind):
        fmts = DT_FMTS if kind == "datetime" else D_FMTS
        out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
        iso = np.zeros(len(s), dtype=bool)
        for i, f in enumerate(fmts):
            m = (out.isna() & s.notna()).to_numpy()
            if m.any():
                p = pd.to_datetime(s[m].str.strip(), format=f, errors="coerce")
                out[m] = p
                if i == 0:
                    iso[m] = p.notna().to_numpy()
        iso = pd.Series(iso, index=s.index)
        return out, iso

    def _time_cols(self, table):
        df = self.w[table]
        for col, spec in self._fields(table).items():
            if spec["type"] not in ("date", "datetime"):
                continue
            fmt = "%Y-%m-%d %H:%M:%S" if spec["type"] == "datetime" else "%Y-%m-%d"
            p, iso = self._parse_time(df[col], spec["type"])
            self._flag(table, df[col].notna() & p.isna(), "invalid_date", col)
            if spec.get("nullable") is False:  # a required time that is blank cannot be repaired: set the row aside
                blank = df[col].isna() | (df[col].astype(str).str.strip() == "")
                self._flag(table, blank, "missing_required_date", col)
            nonstd = df[col].notna() & p.notna() & ~iso
            new = p.dt.strftime(fmt).where(p.notna(), None)
            self._set(table, col, new, "date_format", mask=nonstd)

    def _numbers(self, table):
        df = self.w[table]
        for col, spec in self._fields(table).items():
            if spec["type"] not in ("int", "float"):
                continue
            num = pd.to_numeric(df[col], errors="coerce")
            bad = df[col].notna() & num.isna()
            if spec["type"] == "int":
                bad |= num.notna() & (num != num.round())
            self._flag(table, bad, "invalid_number", col)
            num = num.where(~bad, float("nan"))
            lo, hi = spec.get("min"), spec.get("max")
            out = pd.Series(False, index=df.index)
            if lo is not None:
                out |= num < lo
            if hi is not None:
                out |= num > hi
            if out.any():
                if col in self.p["sign_flip_columns"]:
                    flipped = num.abs()
                    ok = out & (num < 0) & (hi is None or flipped <= hi)
                    self._ev(table, df.loc[ok, "_rk"], col, "range_violation", "repaired", num[ok], flipped[ok])
                    num = num.where(~ok, flipped)
                    out &= ~ok
                if self.p["range_violation_action"].get(f"{table}.{col}", "null") == "quarantine":
                    self._flag(table, out, "range_violation", col)
                else:
                    self._ev(table, df.loc[out, "_rk"], col, "range_violation", "nulled", num[out], None)
                    num = num.where(~out, float("nan"))
            df[col] = num.astype("Int64") if spec["type"] == "int" else num.astype(float)

    def _bools(self, table):
        df = self.w[table]
        for col, spec in self._fields(table).items():
            if spec["type"] != "bool":
                continue
            m = df[col].str.strip().str.lower().map(BOOL_MAP)
            self._flag(table, df[col].notna() & m.isna(), "invalid_bool", col)
            df[col] = m.fillna(False).astype(bool)

    def _fill_unknown(self, table):
        df = self.w[table]
        for col in self.p["unknown_fill"].get(table, []):
            miss = df[col].isna()
            if miss.any():
                self._ev(table, df.loc[miss, "_rk"], col, "missing_required", "repaired", None, "Unknown")
                df[col] = df[col].where(~miss, "Unknown")

    def _strip_all(self, table):
        df = self.w[table]
        for col, spec in self._fields(table).items():
            if (
                spec["type"] == "string"
                and col not in TEXT_COLS.get(table, [])
                and allowed_values(spec, self.c) is None
            ):
                s = df[col]
                df[col] = s.str.strip().where(s.notna(), None)

    def _dedupe(self, table):
        """Exact copies are rejected first, before any repair, so they never generate repair events."""
        df = self.w[table]
        self._flag(table, df.duplicated(subset=list(self._fields(table)), keep="first"), "duplicate_row", "exact copy")
        self._flush(table)

    def _dedupe_pk(self, table):
        pk = self.c["tables"][table]["primary_key"]
        self._flag(table, self.w[table].duplicated(subset=pk, keep="first"), "duplicate_primary_key", "same key")

    def _fk(self, table, col, valid, on_orphan, parent):
        df = self.w[table]
        s = df[col]
        orphan = s.notna() & ~s.isin(valid)
        if not orphan.any():
            return
        cascade = orphan & s.isin(self.qkeys[parent])
        plain = orphan & ~cascade
        if on_orphan == "quarantine":
            self._flag(table, cascade, "cascade_parent_quarantined", f"{col}->{parent}")
            self._flag(table, plain, "orphan_foreign_key", f"{col}->{parent}")
        else:
            self._ev(table, df.loc[cascade, "_rk"], col, "cascade_parent_quarantined", "nulled", s[cascade], None)
            self._ev(table, df.loc[plain, "_rk"], col, "orphan_foreign_key", "nulled", s[plain], None)
            df[col] = s.where(~orphan, None)

    # ------------------------------------------------------------------ tables
    def _customers(self):
        t = "customers"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        for col in ("region", "city_tier", "acquisition_channel", "loyalty_tier"):
            self._category(t, col)
        self._time_cols(t)
        self._fill_unknown(t)
        self._dedupe_pk(t)
        self._flush(t)

    def _products(self):
        t = "products"
        self._start(t)
        self._dedupe(t)
        s = self.w[t]["product_name"]
        self._set(
            t, "product_name", s.map(lambda v: T.normalize_whitespace(v) if isinstance(v, str) else v), "whitespace"
        )
        self._strip_all(t)
        self._category(t, "category")
        self._numbers(t)
        self._fill_unknown(t)
        self._dedupe_pk(t)
        self._flush(t)

    def _deliveries(self):
        t = "deliveries"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        self._category(t, "delivery_status")
        self._time_cols(t)
        self._numbers(t)
        self._bools(t)
        self._fill_unknown(t)

    def _orders(self):
        t = "orders"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        self._ids(t, ID_COLS[t])
        self._category(t, "channel")
        self._category(t, "payment_method")
        self._category(t, "status")
        self._time_cols(t)
        self._numbers(t)
        self._fill_unknown(t)
        df = self.w[t]
        ts = pd.to_datetime(df["order_ts"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
        self._flag(t, ts > self.cutoff, "future_date", "order_ts")  # cannot be repaired by rule
        # invalid status: infer from the delivery record; no delivery record means the order never shipped
        miss = df["status"].isna()
        if miss.any():
            d = self.w["deliveries"].drop_duplicates("order_id").set_index("order_id")
            ret = df["order_id"].map(d["return_flag"])
            dst = df["order_id"].map(d["delivery_status"])
            inferred = pd.Series("Cancelled", index=df.index, dtype=object)
            has = ret.notna()
            inferred[has & (dst == "In Transit")] = "In Transit"
            inferred[has & (dst != "In Transit")] = "Delivered"
            inferred[has & (ret == True)] = "Returned"  # noqa: E712
            self._set(t, "status", inferred.where(miss, df["status"]), "invalid_category", mask=miss)
        self._fk(t, "customer_id", set(self.w["customers"]["customer_id"]), "quarantine", "customers")
        self._dedupe_pk(t)
        self._flush(t)

    def _order_items(self):
        t = "order_items"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        self._numbers(t)
        self._fk(t, "order_id", set(self.w["orders"]["order_id"]), "quarantine", "orders")
        self._fk(t, "product_id", set(self.w["products"]["product_id"]), "quarantine", "products")
        self._dedupe_pk(t)
        self._flush(t)

    def _deliveries_fk(self):
        t = "deliveries"
        self._fk(t, "order_id", set(self.w["orders"]["order_id"]), "quarantine", "orders")
        self._dedupe_pk(t)
        self._flush(t)

    def _tickets(self):
        t = "support_tickets"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        self._ids(t, ID_COLS[t])
        for col in ("contact_channel", "issue_category", "priority", "status"):
            self._category(t, col)
        self._time_cols(t)
        df = self.w[t]
        c, r = pd.to_datetime(df["created_ts"]), pd.to_datetime(df["resolved_ts"])
        swap = r.notna() & (r < c)
        if swap.any():
            self._ev(t, df.loc[swap, "_rk"], "created_ts|resolved_ts", "inconsistent_timestamps", "repaired",
                     df.loc[swap, "resolved_ts"], df.loc[swap, "created_ts"])  # fmt: skip
            a, b = df.loc[swap, "created_ts"].copy(), df.loc[swap, "resolved_ts"].copy()
            df.loc[swap, "created_ts"], df.loc[swap, "resolved_ts"] = b, a
        self._flag(t, pd.to_datetime(df["created_ts"], errors="coerce") > self.cutoff, "future_date", "created_ts")
        self._numbers(t)
        self._bools(t)
        self._text(t, "ticket_text", pii=True)
        self._fk(t, "customer_id", set(self.w["customers"]["customer_id"]), "quarantine", "customers")
        self._fk(t, "order_id", set(self.w["orders"]["order_id"]), "null", "orders")
        self._dedupe_pk(t)
        self._flush(t)

    def _text(self, table, col, pii=True):
        df = self.w[table]
        s = df[col]
        has = s.notna()
        raw = s.where(has, "")
        moj = raw.map(T.has_mojibake)
        ent = raw.map(T.has_entities)
        ws = raw.map(lambda v: v != T.WS_RE.sub(" ", v).strip())
        pre = raw.map(T.clean_text).where(has, None)
        for flag, rule in ((moj, "mojibake"), (ent, "html_entities"), (ws, "whitespace")):
            if flag.any():
                self._ev(table, df.loc[flag, "_rk"], col, rule, "repaired")
        df[col] = pre
        if pii:
            masks = self.p["pii"]
            kinds = pre.map(lambda v: T.mask_pii(v)[1] if isinstance(v, str) else [])
            for kind in ("phone", "email"):
                m = kinds.map(lambda k, kind=kind: kind in k)
                if m.any():
                    self._ev(table, df.loc[m, "_rk"], col, f"pii_{kind}", "masked")
            df[col] = pre.map(
                lambda v: T.mask_pii(v, masks["mask_phone"], masks["mask_email"])[0] if isinstance(v, str) else v
            )

    def _feedback(self):
        t = "feedback"
        self._start(t)
        self._dedupe(t)
        self._strip_all(t)
        self._ids(t, ID_COLS[t])
        self._category(t, "source")
        self._category(t, "language", aliases=self.p["language_aliases"])
        self._time_cols(t)
        self._flag(
            t, pd.to_datetime(self.w[t]["created_ts"], errors="coerce") > self.cutoff, "future_date", "created_ts"
        )
        self._numbers(t)
        self._text(t, "feedback_text", pii=True)
        df = self.w[t]
        self._flag(t, df["feedback_text"].isna() | (df["feedback_text"] == ""), "empty_text", "feedback_text")
        cfg = self.p["spam"]
        score = pd.Series(
            [
                T.spam_score(
                    tx if isinstance(tx, str) else "",
                    anonymous=pd.isna(cu) and pd.isna(o),
                    rating=_num_or_none(rt),
                    cfg=cfg,
                )
                for tx, cu, o, rt in zip(df["feedback_text"], df["customer_id"], df["order_id"], df["rating"])
            ],
            index=df.index, dtype=float,
        )  # fmt: skip
        self._flag(t, score >= cfg["threshold"], "spam_review", "lexical bot/promotional score")
        self._fk(t, "customer_id", set(self.w["customers"]["customer_id"]), "null", "customers")
        self._fk(t, "order_id", set(self.w["orders"]["order_id"]), "null", "orders")
        self._fk(t, "product_id", set(self.w["products"]["product_id"]), "null", "products")
        self._dedupe_pk(t)
        self._flush(t)
        self._near_duplicates(t)
        self._flush(t)

    def _near_duplicates(self, table):
        cfg = self.p["near_duplicate"]
        df = self.w[table]
        norm = df["feedback_text"].map(T.normalize_for_match)
        key = df[["customer_id", "order_id", "product_id"]].fillna("").agg("|".join, axis=1) + "#" + norm
        ts = pd.to_datetime(df["created_ts"])
        long_enough = norm.str.len() >= cfg["min_text_chars"]
        last_kept: dict = {}
        flag = pd.Series(False, index=df.index)
        for i in ts.sort_values(kind="stable").index:
            if not long_enough[i]:
                continue
            k, t0 = key[i], ts[i]
            prev = last_kept.get(k)
            if prev is not None and (t0 - prev).total_seconds() <= cfg["window_seconds"]:
                flag[i] = True
            else:
                last_kept[k] = t0
        self._flag(table, flag, "near_duplicate", f"same content within {cfg['window_seconds']}s")

    # ------------------------------------------------------------------ run
    def run(self) -> CleanResult:
        self._customers()
        self._products()
        self._deliveries()
        self._orders()
        self._order_items()
        self._deliveries_fk()
        self._tickets()
        self._feedback()
        tables = {}
        for t, df in self.w.items():
            tables[t] = df.drop(columns=["_rk", "_ri"]).reset_index(drop=True)
        quarantine = {}
        for t, parts in self.quar.items():
            quarantine[t] = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
                columns=["row_key", *self.raw[t].columns, "dq_rule", "dq_detail"])  # fmt: skip
        audit = pd.concat(self.events, ignore_index=True) if self.events else pd.DataFrame(columns=EVENT_COLS)
        res = CleanResult(tables, quarantine, audit[EVENT_COLS], {t: len(d) for t, d in self.raw.items()})
        bad = res.reconciliation()
        if not bad["balanced"].all():
            raise AssertionError(f"rows lost silently:\n{bad[~bad['balanced']]}")
        return res
