"""Organisation model: roles, scopes and departments.

Roles and scopes come from contracts/access.yaml; the department of each complaint theme comes from
contracts/actions.yaml. A *department-scoped* role (department user, department head) only ever sees the
themes of its own department.
"""

from __future__ import annotations

from functools import lru_cache

import yaml

from .contracts import contract_path


@lru_cache(maxsize=1)
def load_access() -> dict:
    return yaml.safe_load((contract_path("access.yaml")).read_text(encoding="utf-8"))


def roles() -> dict:
    return load_access()["roles"]


def role_scopes(role: str) -> list[str]:
    return list(roles()[role]["scopes"])


def role_label(role: str) -> str:
    return roles()[role].get("label", role)


def is_department_role(role: str) -> bool:
    return bool(roles()[role].get("department_scoped"))


@lru_cache(maxsize=1)
def _actions() -> dict:
    return yaml.safe_load((contract_path("actions.yaml")).read_text(encoding="utf-8"))["actions"]


def departments() -> list[str]:
    return sorted({a["department"] for a in _actions().values()})


def department_of(theme: str) -> str | None:
    return _actions().get(theme, {}).get("department")


def themes_of(department: str) -> list[str]:
    return [t for t, a in _actions().items() if a["department"] == department]


def role_options() -> list[dict]:
    """The roles an admin can assign on the user-management screen."""
    order = ["viewer", "admin", "dept_user", "dept_head", "analyst"]
    return [{"role": r, "label": role_label(r), "department_scoped": is_department_role(r), "scopes": role_scopes(r)}
            for r in order if r in roles()]  # fmt: skip
