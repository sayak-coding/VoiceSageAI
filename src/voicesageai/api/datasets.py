"""Several datasets behind one API.

The product can hold more than one dataset side by side: the simulated InsightRetail feed (`data/`) and, for example, the real
Olist data (`data_real/`). Each has its own warehouse, issue tracker, on-demand intelligence and cache; users, roles and the
audit log are shared. A request picks its dataset with the header `X-Dataset: <id>` (or `?dataset=<id>`); without it the
primary dataset answers. The data are never mixed: every number on a page comes from exactly one dataset.

How it works: the endpoint code uses `db`, `live`, `store` and `job`. Those are small proxies that forward to the dataset
selected for the current request (a context variable set by a middleware), so the endpoints did not have to change.
"""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from ..contracts import CONTRACTS_DIR, REQUEST_OVERRIDE
from .db import Db
from .issues import IssueStore
from .live import Live

DEFAULT_META = {
    "id": "simulated",
    "label": "Simulated data: InsightRetail India",
    "kind": "simulated",
    "currency": "INR",
    "currency_symbol": "₹",
    "locale": "en-IN",
    "language": "en",
    "refreshable": True,
    "historic": False,
    "risk_label": "Revenue at risk",
    "description": "System-generated retail data (customers, orders, deliveries, tickets and multilingual reviews), refreshable to the current date.",
    "attribution": "",
    "contracts": None,
}

CURRENT: ContextVar["Dataset | None"] = ContextVar("voicesage_dataset", default=None)


class NoRefresh:
    """Stands in for the refresh job of a dataset that cannot be refreshed (historic data)."""

    def __init__(self, meta: dict):
        self.meta = meta

    def status(self) -> dict:
        return {
            "state": "unavailable",
            "steps": [],
            "message": f"{self.meta['label']} is a fixed historic extract; there is nothing to refresh.",
        }

    @property
    def running(self) -> bool:
        return False

    def start(self, who: str = "?") -> dict:
        raise RuntimeError("This dataset is a fixed historic extract and cannot be refreshed.")


@dataclass
class Dataset:
    id: str
    meta: dict
    root: Path
    db: Db
    live: Live
    store: IssueStore
    contracts_dir: Path | None = None
    job: object = None
    memo: dict = field(default_factory=lambda: {"fp": None, "v": {}})


def _read_meta(root: Path, fallback: dict) -> dict:
    f = root / "dataset.json"
    meta = dict(fallback)
    if f.exists():
        meta.update(json.loads(f.read_text(encoding="utf-8")))
    return meta


class Registry:
    def __init__(self, primary_db: str | Path, issues_path=None, extra: dict[str, str | Path] | None = None):
        primary_db = Path(primary_db)
        self._items: dict[str, Dataset] = {}
        self.primary = self._add(primary_db, issues_path, DEFAULT_META)
        paths = dict(extra or {})
        if (
            extra is None and os.environ.get("VOICESAGE_REAL_DATA") == "1"
        ):  # opt-in: sibling folders with dataset.json + current.json (e.g. data_real) are shown only on request
            for d in sorted(primary_db.resolve().parent.parent.glob("data*")):
                if (
                    d.is_dir()
                    and d.resolve() != primary_db.resolve().parent
                    and (d / "dataset.json").exists()
                    and (d / "current.json").exists()
                ):
                    paths[d.name] = d / "current.json"
        for name, p in paths.items():
            try:
                self._add(Path(p), None, {**DEFAULT_META, "id": name, "kind": "real", "label": name})
            except Exception as err:  # a broken extra dataset must not take the primary one down
                print(f"dataset '{name}' not loaded: {err}")

    def _add(self, db_path: Path, issues_path, fallback: dict) -> Dataset:
        db = Db(db_path)
        root = db_path.resolve().parent
        meta = _read_meta(root, fallback)
        if meta["id"] in self._items:
            raise ValueError(f"duplicate dataset id {meta['id']}")
        cdir = meta.get("contracts")
        contracts = None if not cdir else (Path(cdir) if Path(cdir).is_absolute() else CONTRACTS_DIR.parent / cdir)
        ds = Dataset(meta["id"], meta, root, db, Live(db), IssueStore(issues_path or root / "issues.db"), contracts)
        self._items[ds.id] = ds
        return ds

    # ------------------------------------------------------------------ lookup
    def all(self) -> list[Dataset]:
        return list(self._items.values())

    def get(self, ds_id: str | None) -> Dataset | None:
        return self.primary if not ds_id else self._items.get(ds_id)

    def current(self) -> Dataset:
        return CURRENT.get() or self.primary

    @contextmanager
    def use(self, ds: Dataset):
        t1, t2 = CURRENT.set(ds), REQUEST_OVERRIDE.set(ds.contracts_dir)
        try:
            yield ds
        finally:
            CURRENT.reset(t1)
            REQUEST_OVERRIDE.reset(t2)

    def proxy(self, attr: str) -> "_Proxy":
        return _Proxy(self, attr)


class _Proxy:
    """Looks like `db` (or live, store, job) but forwards to the dataset of the current request."""

    def __init__(self, reg: Registry, attr: str):
        object.__setattr__(self, "_reg", reg)
        object.__setattr__(self, "_attr", attr)

    def __getattr__(self, name):
        return getattr(getattr(self._reg.current(), self._attr), name)
