"""Run the SQL models in dependency order: staging views, then dimensions,
then the fact upsert.

Keeping the transformations as plain ``.sql`` files (rather than Python string
soup) is deliberate — it's how a dbt project reads, it keeps the logic reviewable
by a data analyst, and it lets the warehouse be rebuilt by re-running files.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from . import config

# Marts run in an explicit order: dimensions first (fact joins them), fact last.
MART_ORDER = ["dim_customer", "dim_product", "dim_date", "fact_sales"]


def _run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    sql = path.read_text()
    # DuckDB's execute runs one statement at a time; split on ';' (our SQL has
    # no semicolons inside literals).
    for stmt in (s.strip() for s in sql.split(";")):
        if stmt:
            con.execute(stmt)


def transform(con: duckdb.DuckDBPyConnection, sql_dir: Path | None = None) -> None:
    sql_dir = Path(sql_dir or config.SQL_DIR)
    for path in sorted((sql_dir / "staging").glob("*.sql")):
        _run_sql_file(con, path)
    for name in MART_ORDER:
        _run_sql_file(con, sql_dir / "marts" / f"{name}.sql")
