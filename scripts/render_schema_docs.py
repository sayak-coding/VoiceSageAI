"""Render contracts/source_contracts.yaml into docs/source_schema.md."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def render() -> str:
    c = yaml.safe_load((ROOT / "contracts" / "source_contracts.yaml").read_text())
    refs = c["reference_values"]
    out = [
        f"# Source Schema: {c['client']}",
        "",
        "_Generated from `contracts/source_contracts.yaml`. Do not edit by hand._",
        "",
    ]
    for name, t in c["tables"].items():
        out += [
            f"## `{name}`",
            "",
            t["description"],
            "",
            f"- **Grain:** {t['grain']}",
            f"- **Primary key:** {', '.join(t['primary_key'])}",
        ]
        for fk in t.get("foreign_keys", []):
            out.append(f"- **FK:** `{fk['field']}` → `{fk['references']}`")
        out += ["", "| Field | Type | Nullable | Rules |", "|---|---|---|---|"]
        for f, s in t["fields"].items():
            rules = []
            if "allowed_ref" in s:
                rules.append("one of: " + ", ".join(refs[s["allowed_ref"]]))
            if "allowed" in s:
                rules.append("one of: " + ", ".join(map(str, s["allowed"])))
            if "min" in s:
                rules.append(f">= {s['min']}")
            if "max" in s:
                rules.append(f"<= {s['max']}")
            out.append(f"| `{f}` | {s['type']} | {'yes' if s['nullable'] else 'no'} | {'; '.join(rules)} |")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (ROOT / "docs" / "source_schema.md").write_text(render())
    print("wrote docs/source_schema.md")
