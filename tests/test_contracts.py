from pathlib import Path

import yaml

C = yaml.safe_load((Path(__file__).resolve().parents[1] / "contracts" / "source_contracts.yaml").read_text())
TYPES = {"string", "int", "float", "bool", "date", "datetime"}


def test_every_table_has_pk_in_fields():
    for name, t in C["tables"].items():
        for k in t["primary_key"]:
            assert k in t["fields"], f"{name}: pk {k} missing"


def test_field_types_valid():
    for name, t in C["tables"].items():
        for f, s in t["fields"].items():
            assert s["type"] in TYPES, f"{name}.{f}"
            assert "nullable" in s, f"{name}.{f}"


def test_foreign_keys_resolve():
    for name, t in C["tables"].items():
        for fk in t.get("foreign_keys", []):
            assert fk["field"] in t["fields"], f"{name}: {fk['field']}"
            ref_t, ref_f = fk["references"].split(".")
            assert ref_f in C["tables"][ref_t]["fields"], fk


def test_allowed_refs_exist():
    for t in C["tables"].values():
        for s in t["fields"].values():
            if "allowed_ref" in s:
                assert s["allowed_ref"] in C["reference_values"]
