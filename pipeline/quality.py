"""A tiny data-quality engine.

Each check is a SQL query that returns a single integer ``violations`` column;
0 means the check passed. This mirrors how dbt tests and Great Expectations work
under the hood — an assertion expressed as "count the rows that break the rule" —
without pulling in a heavy dependency. Checks run against the built warehouse and
the pipeline fails loudly if any of them break.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

import duckdb

from . import config


@dataclass
class Check:
    name: str
    description: str
    sql: str


@dataclass
class CheckResult:
    name: str
    description: str
    violations: int

    @property
    def passed(self) -> bool:
        return self.violations == 0


_STATUS_LIST = ", ".join(f"'{s}'" for s in config.REVENUE_STATUSES)

CHECKS: List[Check] = [
    Check(
        "fact_no_null_keys",
        "fact_sales foreign keys are never null",
        "SELECT COUNT(*) FROM fact_sales "
        "WHERE customer_key IS NULL OR product_key IS NULL OR date_key IS NULL",
    ),
    Check(
        "fact_key_unique",
        "fact_sales grain (sales_key) is unique — no fan-out or double-load",
        "SELECT COUNT(*) FROM ("
        "  SELECT sales_key FROM fact_sales GROUP BY sales_key HAVING COUNT(*) > 1)",
    ),
    Check(
        "dim_customer_unique",
        "dim_customer has one row per customer_key",
        "SELECT COUNT(*) FROM ("
        "  SELECT customer_key FROM dim_customer GROUP BY customer_key HAVING COUNT(*) > 1)",
    ),
    Check(
        "fact_customer_ref_integrity",
        "every fact customer_key exists in dim_customer",
        "SELECT COUNT(*) FROM fact_sales f "
        "LEFT JOIN dim_customer d ON f.customer_key = d.customer_key "
        "WHERE d.customer_key IS NULL",
    ),
    Check(
        "fact_product_ref_integrity",
        "every fact product_key exists in dim_product",
        "SELECT COUNT(*) FROM fact_sales f "
        "LEFT JOIN dim_product d ON f.product_key = d.product_key "
        "WHERE d.product_key IS NULL",
    ),
    Check(
        "fact_status_accepted_values",
        f"fact status is one of the accepted revenue statuses ({_STATUS_LIST})",
        f"SELECT COUNT(*) FROM fact_sales WHERE status NOT IN ({_STATUS_LIST})",
    ),
    Check(
        "fact_net_revenue_non_negative",
        "net revenue is never negative",
        "SELECT COUNT(*) FROM fact_sales WHERE net_revenue < 0",
    ),
    Check(
        "fact_reconciles_to_source",
        "fact row count equals the eligible order-line count in staging",
        "SELECT ABS("
        "  (SELECT COUNT(*) FROM fact_sales) - ("
        "     SELECT COUNT(*) FROM stg_order_items oi "
        "     JOIN stg_orders o ON oi.order_id = o.order_id "
        f"    WHERE o.status IN ({_STATUS_LIST})))",
    ),
]


def run_checks(con: duckdb.DuckDBPyConnection) -> List[CheckResult]:
    results = []
    for check in CHECKS:
        violations = con.execute(check.sql).fetchone()[0]
        results.append(CheckResult(check.name, check.description, int(violations)))
    return results


def format_report(results: List[CheckResult]) -> str:
    lines = []
    for r in results:
        mark = "PASS" if r.passed else f"FAIL ({r.violations})"
        lines.append(f"  [{mark:>10}] {r.name} — {r.description}")
    passed = sum(r.passed for r in results)
    lines.append(f"\n  {passed}/{len(results)} data-quality checks passed")
    return "\n".join(lines)
