"""Transform / modeling tests — the star schema is correct and defends itself
against a messy source."""

from __future__ import annotations

import duckdb

from pipeline import generate_source, load, transform
from pipeline.config import REVENUE_STATUSES
from tests.conftest import build_warehouse


def test_star_schema_tables_exist(clean_con):
    tables = {r[0] for r in clean_con.execute("SHOW TABLES").fetchall()}
    assert {"dim_customer", "dim_product", "dim_date", "fact_sales"} <= tables


def test_fact_only_revenue_statuses(clean_con):
    statuses = {r[0] for r in clean_con.execute("SELECT DISTINCT status FROM fact_sales").fetchall()}
    assert statuses <= set(REVENUE_STATUSES)


def test_fact_measures_are_consistent(clean_con):
    # net = gross - discount ; margin = net - cost — arithmetic must hold on every row.
    bad = clean_con.execute(
        """
        SELECT COUNT(*) FROM fact_sales
        WHERE ABS(net_revenue - (gross_revenue - discount_amount)) > 1e-9
           OR ABS(margin - (net_revenue - cost)) > 1e-9
        """
    ).fetchone()[0]
    assert bad == 0


def test_fact_grain_is_unique(clean_con):
    dups = clean_con.execute(
        "SELECT COUNT(*) FROM (SELECT sales_key FROM fact_sales GROUP BY sales_key HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    assert dups == 0


def test_dim_date_is_contiguous(clean_con):
    # No gaps: distinct days == span between min and max + 1.
    span, distinct = clean_con.execute(
        "SELECT DATEDIFF('day', MIN(date_key), MAX(date_key)) + 1, COUNT(*) FROM dim_date"
    ).fetchone()
    assert span == distinct


def test_dim_customer_dedupes_dirty_source(tmp_path):
    # The dirty source plants a duplicate customer row; the dimension must not fan out.
    con = build_warehouse(tmp_path / "raw", clean=False, n_orders=120, n_customers=30, n_products=10)
    raw_dups = con.execute(
        "SELECT COUNT(*) FROM (SELECT customer_id FROM raw_customers GROUP BY customer_id HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    dim_dups = con.execute(
        "SELECT COUNT(*) FROM (SELECT customer_key FROM dim_customer GROUP BY customer_key HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    assert raw_dups >= 1  # the source really was dirty
    assert dim_dups == 0  # ...and the model cleaned it
    con.close()


def test_incremental_upsert_is_idempotent_and_additive(tmp_path):
    raw = tmp_path / "raw"
    generate_source.generate(raw, clean=True, n_orders=200, n_customers=40, n_products=15)
    con = duckdb.connect()
    load.load_raw(con, raw)
    transform.transform(con)
    n1 = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]

    # Re-running the same data must not duplicate rows (idempotent upsert).
    load.load_raw(con, raw)
    transform.transform(con)
    n2 = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    assert n2 == n1

    # A new batch of orders must flow in — and still no duplicated grain.
    generate_source.generate(
        raw, clean=True, n_orders=50, n_customers=40, n_products=15,
        start_order_id=100_000, write_dimensions=False,
    )
    load.load_raw(con, raw)
    transform.transform(con)
    n3 = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    dups = con.execute(
        "SELECT COUNT(*) FROM (SELECT sales_key FROM fact_sales GROUP BY sales_key HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    assert n3 > n2
    assert dups == 0
    con.close()
