"""Loads the data-quality policy and derives the clean-layer contract."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from ..contracts import contract_path, load_contracts


def load_policy(contracts_dir: Path | None = None) -> dict:
    return yaml.safe_load(contract_path("dq_policy.yaml", contracts_dir).read_text(encoding="utf-8"))


def clean_contract(contracts: dict | None = None, policy: dict | None = None) -> dict:
    """Source contract + the documented relaxations of the clean layer ("Unknown" fills, nullable repairs)."""
    c = copy.deepcopy(contracts or load_contracts())
    p = policy or load_policy()
    for table, cols in p.get("unknown_fill", {}).items():
        for col in cols:
            spec = c["tables"][table]["fields"][col]
            allowed = spec.get("allowed")
            ref = spec.pop("allowed_ref", None)
            if ref:
                allowed = list(c["reference_values"][ref])
            if allowed is not None:
                spec["allowed"] = [*allowed, "Unknown"]
    for table, cols in p.get("clean_nullable", {}).items():
        for col in cols:
            c["tables"][table]["fields"][col]["nullable"] = True
    return c
