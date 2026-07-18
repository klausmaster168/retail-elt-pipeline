"""Shared fixtures: build a small warehouse in an in-memory DuckDB from freshly
generated source data, so every test runs against a real, isolated pipeline."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from pipeline import generate_source, load, transform


def build_warehouse(raw_dir: Path, clean: bool = True, **gen_kwargs) -> duckdb.DuckDBPyConnection:
    defaults = dict(n_orders=300, n_customers=50, n_products=20)
    defaults.update(gen_kwargs)
    generate_source.generate(raw_dir, clean=clean, **defaults)
    con = duckdb.connect()  # in-memory
    load.load_raw(con, raw_dir)
    transform.transform(con)
    return con


@pytest.fixture
def clean_con(tmp_path):
    con = build_warehouse(tmp_path / "raw", clean=True)
    yield con
    con.close()
