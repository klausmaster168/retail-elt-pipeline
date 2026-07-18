"""Generate a reproducible synthetic retail dataset as raw CSV source files.

This stands in for the operational systems an ELT job would extract from (an
orders DB, a product master, a CRM). Everything is seeded, so the same seed
always produces the same data — which is what lets the transforms and
data-quality checks be tested against known answers.

To keep it realistic, the default feed carries the kind of mess a real source
has — a duplicate customer row and a null region — which the staging/marts layer
is built to clean (dedupe on the natural key, ``NULLIF`` the blank). Pass
``clean=True`` for a pristine feed with neither. Either way the warehouse comes
out passing every quality check; that the model *absorbs* the mess is the point.
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

REGIONS = ["North", "South", "East", "West"]
SEGMENTS = ["Consumer", "SMB", "Enterprise"]
CATEGORIES = ["Labels", "Decals", "Membrane Switches", "Nameplates", "Overlays"]
STATUS_WEIGHTS = [("completed", 0.70), ("returned", 0.08), ("cancelled", 0.12), ("pending", 0.10)]


def _weighted_choice(rng: random.Random, weighted):
    r = rng.random()
    cum = 0.0
    for value, w in weighted:
        cum += w
        if r <= cum:
            return value
    return weighted[-1][0]


def generate(
    raw_dir: Path,
    seed: int = 42,
    n_customers: int = 200,
    n_products: int = 60,
    n_orders: int = 2000,
    start_order_id: int = 1,
    write_dimensions: bool = True,
    clean: bool = False,
) -> dict:
    """Write raw CSVs into ``raw_dir`` and return simple row counts.

    ``start_order_id`` + ``write_dimensions=False`` let you generate an
    incremental batch of *new* orders on top of an existing extract.
    """
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    if write_dimensions:
        _write_customers(raw_dir, rng, n_customers, clean)
        _write_products(raw_dir, rng, n_products)

    orders, items = _build_orders(rng, n_orders, n_customers, n_products, start_order_id, clean)
    mode = "w" if write_dimensions else "a"
    _write_orders(raw_dir, orders, mode)
    _write_items(raw_dir, items, mode)

    return {"orders": len(orders), "order_items": len(items)}


def _write_customers(raw_dir, rng, n, clean):
    rows = []
    base = date(2023, 1, 1)
    for cid in range(1, n + 1):
        region = rng.choice(REGIONS)
        # planted issue: one customer has a NULL region
        if not clean and cid == 7:
            region = ""
        rows.append(
            {
                "customer_id": cid,
                "name": f"Customer {cid:04d}",
                "region": region,
                "segment": rng.choice(SEGMENTS),
                "signup_date": (base + timedelta(days=rng.randint(0, 900))).isoformat(),
            }
        )
    # planted issue: a duplicate customer_id row
    if not clean:
        dup = dict(rows[0])
        dup["name"] = "Customer 0001 (dup)"
        rows.append(dup)
    _write_csv(raw_dir / "customers.csv", rows,
               ["customer_id", "name", "region", "segment", "signup_date"])


def _write_products(raw_dir, rng, n):
    rows = []
    for pid in range(1, n + 1):
        cost = round(rng.uniform(0.20, 8.00), 2)
        rows.append(
            {
                "product_id": pid,
                "product_name": f"SKU-{pid:04d}",
                "category": rng.choice(CATEGORIES),
                "unit_cost": cost,
                "list_price": round(cost * rng.uniform(1.4, 3.2), 2),
            }
        )
    _write_csv(raw_dir / "products.csv", rows,
               ["product_id", "product_name", "category", "unit_cost", "list_price"])


def _build_orders(rng, n_orders, n_customers, n_products, start_order_id, clean):
    orders, items = [], []
    start = datetime(2025, 1, 1)
    for i in range(n_orders):
        oid = start_order_id + i
        status = _weighted_choice(rng, STATUS_WEIGHTS)
        ts = start + timedelta(days=rng.randint(0, 364), hours=rng.randint(0, 23),
                               minutes=rng.randint(0, 59))
        orders.append(
            {
                "order_id": oid,
                "customer_id": rng.randint(1, n_customers),
                "order_ts": ts.isoformat(sep=" ", timespec="seconds"),
                "status": status,
            }
        )
        chosen = rng.sample(range(1, n_products + 1), rng.randint(1, 5))
        for pid in chosen:
            items.append(
                {
                    "order_id": oid,
                    "product_id": pid,
                    "quantity": rng.randint(1, 40),
                    "unit_price": round(rng.uniform(0.50, 12.0), 2),
                    "discount": round(rng.choice([0, 0, 0, 0.05, 0.1, 0.15, 0.25]), 2),
                }
            )
    return orders, items


def _write_orders(raw_dir, rows, mode):
    _write_csv(raw_dir / "orders.csv", rows,
               ["order_id", "customer_id", "order_ts", "status"], mode)


def _write_items(raw_dir, rows, mode):
    _write_csv(raw_dir / "order_items.csv", rows,
               ["order_id", "product_id", "quantity", "unit_price", "discount"], mode)


def _write_csv(path: Path, rows, fieldnames, mode: str = "w"):
    write_header = mode == "w" or not path.exists()
    with open(path, mode, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    from .config import RAW_DIR

    counts = generate(RAW_DIR)
    print(f"Wrote raw source data to {RAW_DIR}: {counts}")
