"""Access to the machine-readable contracts (source schema, themes, actions, thresholds ...).

A *dataset* (for example the real Olist data) may bring its own overrides: set the environment variable
`VOICESAGE_CONTRACTS_OVERRIDE` to a folder, and any contract file that exists there is used instead of the default
one in `contracts/`. Files that are not in the override folder fall back to the defaults, so an override folder holds
only what differs (for Olist: source_contracts.yaml and monitoring.yaml).
"""

from __future__ import annotations

import os
from contextvars import ContextVar
from pathlib import Path

import yaml

CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"
OVERRIDE_ENV = "VOICESAGE_CONTRACTS_OVERRIDE"


# The API serves several datasets in one process; each request sets this to its dataset's override folder (or None).
REQUEST_OVERRIDE: ContextVar[Path | None] = ContextVar("voicesage_contracts_override", default=None)


def override_dir() -> Path | None:
    v = REQUEST_OVERRIDE.get()
    if v is not None:
        return Path(v)
    v = os.environ.get(OVERRIDE_ENV, "").strip()
    return Path(v) if v else None


def contract_path(name: str, contracts_dir: Path | None = None) -> Path:
    """Path of contract file `name`: the explicit folder if given, else the override folder, else the default."""
    if contracts_dir is not None:
        return Path(contracts_dir) / name
    ov = override_dir()
    if ov is not None and (ov / name).exists():
        return ov / name
    return CONTRACTS_DIR / name


def load_contracts(contracts_dir: Path | None = None) -> dict:
    return yaml.safe_load(contract_path("source_contracts.yaml", contracts_dir).read_text(encoding="utf-8"))


def allowed_values(field_spec: dict, contracts: dict) -> list | None:
    if "allowed" in field_spec:
        return field_spec["allowed"]
    if "allowed_ref" in field_spec:
        return contracts["reference_values"][field_spec["allowed_ref"]]
    return None


def column_types(table: str, contracts: dict) -> dict:
    return {f: s["type"] for f, s in contracts["tables"][table]["fields"].items()}
