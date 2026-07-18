"""CLI orchestrator: extract -> load -> transform -> data-quality gate.

    python -m pipeline.run generate            # write synthetic raw source CSVs
    python -m pipeline.run run                 # load -> transform -> test the warehouse
    python -m pipeline.run run --inject-bad-row  # same, but show the quality gate fail (exit 1)
    python -m pipeline.run analytics           # print a few example marts queries

Exit code is non-zero if any data-quality check fails — so this is safe to wire
straight into CI or an orchestrator (Airflow/Dagster) as a gate.
"""

from __future__ import annotations

import argparse
import sys

import duckdb

from . import config, generate_source, load, quality, transform


def _connect() -> duckdb.DuckDBPyConnection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(config.WAREHOUSE))


def cmd_generate(args) -> int:
    counts = generate_source.generate(config.RAW_DIR, clean=args.clean)
    print(f"Generated raw source in {config.RAW_DIR}: {counts}")
    return 0


def cmd_run(args) -> int:
    if args.regen:
        generate_source.generate(config.RAW_DIR, clean=args.clean)
    con = _connect()
    try:
        print("• load  ", load.load_raw(con))
        transform.transform(con)
        print("• transform  built dim_customer / dim_product / dim_date / fact_sales")
        if args.inject_bad_row:
            # Corrupt the warehouse on purpose to show the quality gate turn red.
            con.execute(
                "INSERT INTO fact_sales VALUES "
                "('BAD-1', 999001, 999999, 999999, DATE '2025-01-01', 'weird', 1, "
                "10.0, 0.0, -5.0, 3.0, -8.0)"
            )
            print("• (injected a corrupt fact row to demonstrate the gate)")
        results = quality.run_checks(con)
        print("• quality")
        print(quality.format_report(results))
        return 0 if all(r.passed for r in results) else 1
    finally:
        con.close()


def cmd_analytics(args) -> int:
    con = _connect()
    try:
        queries = {
            "Top 5 categories by net revenue": """
                SELECT p.category, ROUND(SUM(f.net_revenue), 2) AS net_revenue
                FROM fact_sales f JOIN dim_product p ON f.product_key = p.product_key
                GROUP BY p.category ORDER BY net_revenue DESC LIMIT 5""",
            "Monthly revenue & margin": """
                SELECT d.year, d.month,
                       ROUND(SUM(f.net_revenue), 2) AS net_revenue,
                       ROUND(SUM(f.margin), 2)      AS margin
                FROM fact_sales f JOIN dim_date d ON f.date_key = d.date_key
                GROUP BY d.year, d.month ORDER BY d.year, d.month LIMIT 12""",
            "Revenue by customer segment": """
                SELECT c.segment, ROUND(SUM(f.net_revenue), 2) AS net_revenue
                FROM fact_sales f JOIN dim_customer c ON f.customer_key = c.customer_key
                GROUP BY c.segment ORDER BY net_revenue DESC""",
        }
        for title, sql in queries.items():
            print(f"\n== {title} ==")
            print(con.sql(sql))
        return 0
    finally:
        con.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline.run", description="Retail ELT pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write synthetic raw source CSVs")
    g.add_argument("--clean", action="store_true", help="omit the planted data-quality issues")
    g.set_defaults(func=cmd_generate)

    r = sub.add_parser("run", help="load -> transform -> data-quality checks")
    r.add_argument("--regen", action="store_true", help="regenerate source data first")
    r.add_argument("--clean", action="store_true", help="use a clean source (with --regen)")
    r.add_argument("--inject-bad-row", action="store_true",
                   help="inject a corrupt fact row to demonstrate the quality gate failing")
    r.set_defaults(func=cmd_run)

    a = sub.add_parser("analytics", help="print example analytical queries")
    a.set_defaults(func=cmd_analytics)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
