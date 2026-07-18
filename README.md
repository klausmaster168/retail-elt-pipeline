# retail-elt-pipeline

An end-to-end **ELT pipeline** on DuckDB that takes messy raw source extracts and
produces a tested, decision-ready **star-schema warehouse** — with a data-quality
gate that fails the build if the numbers can't be trusted.

This is the data-engineering layer that sits *underneath* a BI dashboard: the part
that turns operational exports into clean, modeled, reconciled facts.

```bash
pip install -r requirements.txt
python -m pipeline.run generate     # write synthetic raw source CSVs
python -m pipeline.run run          # load → transform → data-quality gate
python -m pipeline.run analytics    # example queries over the star schema
python -m pytest -q                 # 10 tests
```

## What it does

```
raw CSV extracts ──load──▶ raw_*  ──transform──▶ staging views ──▶ star schema ──gate──▶ analytics
 (orders, customers,      (DuckDB)   (typed/clean)    dim_customer / dim_product      data-quality
  products, items)                                    dim_date / fact_sales           checks (fail = exit 1)
```

- **Extract** — `generate_source.py` writes a reproducible, seeded retail dataset
  (customers, products, orders, order lines). It carries the mess a real feed has —
  a duplicate customer row, a null region — so the model has something to clean.
- **Load** — the raw layer is a faithful, un-cleaned copy of the source (auditable).
- **Transform** — plain, layered `.sql` models (dbt-style): staging views cast and
  clean; marts build the dimensions and the fact. The **`fact_sales`** load is an
  **idempotent merge** (upsert + delete-absent) keyed on a stable surrogate, so
  re-running syncs the fact to the source with no duplicates and no stale rows.
- **Data-quality gate** — eight checks (null keys, unique grain, referential
  integrity, accepted values, non-negative revenue, source reconciliation…). Any
  violation exits non-zero, so this drops straight into CI or an orchestrator as a gate.
- **Analytics** — example marts queries (revenue by category, monthly revenue &
  margin, revenue by segment) that a BI tool would sit on top of.

## Why it's built this way

- **ELT, not ETL.** Land raw first, transform *in* the warehouse. The raw layer stays
  a source of truth you can re-derive everything from.
- **SQL models as files.** The transforms live in `pipeline/sql/` as readable `.sql`,
  not Python string soup — reviewable by an analyst, and rebuildable by re-running.
- **Star schema on purpose.** Conformed dimensions + a single fact grain keep measures
  reusable and the analytical queries simple and fast.
- **The merge is the hard part.** Upsert-*only* silently leaves stale rows when a
  record becomes ineligible; the reconciliation check catches exactly that, which is
  why the fact load pairs the upsert with a delete. (Try it: the check will flag a
  drift the moment the merge is wrong.)
- **Quality is a gate, not a notebook cell.** Trust in a warehouse comes from the
  build going red when the data is wrong — so the checks return an exit code.

## Project structure

```
pipeline/
  config.py            paths + settings
  generate_source.py   reproducible synthetic raw extracts (with realistic mess)
  load.py              CSV → raw_* layer (DuckDB)
  transform.py         runs the SQL models in dependency order
  quality.py           the data-quality check engine (SQL rules → violation counts)
  run.py               CLI: generate / run / analytics  (exit 1 if the gate fails)
  sql/
    staging/           stg_customers, stg_products, stg_orders, stg_order_items (views)
    marts/             dim_customer, dim_product, dim_date, fact_sales
tests/                 10 tests: modeling, dedupe, idempotent merge, quality catches corruption
```

## Verifying the quality gate really works

The default run is green because the model absorbs the source mess. To watch the gate
turn red, inject a corrupt fact row:

```bash
python -m pipeline.run run --inject-bad-row   # 3/8 checks pass, exit code 1
```

The test suite (`tests/test_quality.py`) does the same programmatically — corrupting the
warehouse and asserting the affected checks flip to fail.

## Tech stack

- **Engine:** DuckDB (in-process OLAP)
- **Language:** Python (stdlib only for generation) · SQL
- **Testing:** pytest · GitHub Actions CI (tests + a full end-to-end pipeline run)

## License

MIT
