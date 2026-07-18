"""Load raw CSV extracts into the DuckDB ``raw_*`` layer.

The raw layer is a faithful copy of the source — no cleaning here, on purpose.
All shaping happens downstream in staging/marts so the raw data stays auditable.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from . import config


def load_raw(con: duckdb.DuckDBPyConnection, raw_dir: Path | None = None) -> dict:
    """(Re)create every ``raw_<table>`` from its CSV. Returns row counts."""
    raw_dir = Path(raw_dir or config.RAW_DIR)
    counts = {}
    for name in config.RAW_TABLES:
        path = raw_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(
                f"missing source file {path} — run `python -m pipeline.run generate` first"
            )
        con.execute(
            f"CREATE OR REPLACE TABLE raw_{name} AS "
            f"SELECT * FROM read_csv_auto(?, header=true)",
            [str(path)],
        )
        counts[name] = con.execute(f"SELECT COUNT(*) FROM raw_{name}").fetchone()[0]
    return counts
