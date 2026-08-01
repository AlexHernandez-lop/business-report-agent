"""
Tool that translates natural language into SQL over DuckDB, using the
data dictionary (schema.md) as grounding to prevent the LLM from
hallucinating columns or tables that don't exist.
"""

import duckdb
from pathlib import Path

DB_PATH = Path(__file__).parent.parent.parent / "data" / "sales.duckdb"
SCHEMA_PATH = Path(__file__).parent.parent.parent / "data" / "schema.md"


def get_schema_context() -> str:
    return SCHEMA_PATH.read_text(encoding="utf-8")


def run_sql(query: str) -> list[dict]:
    """Executes SQL against the database and returns rows as a list of dicts.
    Raises an exception if the SQL is invalid — the worker must catch it and
    retry or report the error, never fabricate results."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        result = con.execute(query).fetchdf()
        return result.to_dict(orient="records")
    finally:
        con.close()
