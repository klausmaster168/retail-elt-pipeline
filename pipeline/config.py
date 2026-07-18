"""Central paths and settings for the pipeline.

Everything is relative to the project root so the pipeline runs the same from a
shell, a test, or CI. Override the warehouse/raw locations in tests by passing
explicit paths to the functions in ``load``/``transform``/``quality``.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_ROOT / "pipeline" / "sql"
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
WAREHOUSE = DATA_DIR / "warehouse.duckdb"

# Source tables loaded from CSV into the raw layer, in dependency-safe order.
RAW_TABLES = ["customers", "products", "orders", "order_items"]

# Order statuses we consider "real revenue" and load into the fact table.
REVENUE_STATUSES = ("completed", "returned")
ALL_STATUSES = ("completed", "returned", "cancelled", "pending")
