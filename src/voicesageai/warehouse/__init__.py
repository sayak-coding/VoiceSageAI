"""Star-schema warehouse: engine adapter (DuckDB/SQLite), builder and SQL data tests."""

from .build import build
from .engine import Warehouse, duckdb_available
from .tests import decision_tests, intelligence_tests, kpi_tests, nlp_tests, run_tests

__all__ = [
    "Warehouse",
    "build",
    "decision_tests",
    "duckdb_available",
    "intelligence_tests",
    "kpi_tests",
    "nlp_tests",
    "run_tests",
]
