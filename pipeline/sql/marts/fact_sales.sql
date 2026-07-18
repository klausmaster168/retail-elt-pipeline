-- Sales fact at the order-line grain, loaded with an idempotent MERGE keyed on a
-- stable surrogate (order_id + product_id):
--   * upsert    — new/changed source lines are inserted or updated
--   * delete    — lines no longer eligible/present in the source are removed
-- Re-running syncs the fact to the current source with no duplication and no
-- stale rows. That upsert+delete pair is what keeps an incrementally-loaded
-- warehouse correct across daily runs, instead of drifting from the source.
CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key       VARCHAR PRIMARY KEY,
    order_id        INTEGER,
    product_key     INTEGER,
    customer_key    INTEGER,
    date_key        DATE,
    status          VARCHAR,
    quantity        INTEGER,
    gross_revenue   DOUBLE,
    discount_amount DOUBLE,
    net_revenue     DOUBLE,
    cost            DOUBLE,
    margin          DOUBLE
);

-- Desired state of the fact from the current source.
CREATE OR REPLACE TEMP TABLE _fact_new AS
SELECT
    CAST(oi.order_id AS VARCHAR) || '-' || CAST(oi.product_id AS VARCHAR) AS sales_key,
    oi.order_id,
    oi.product_id                        AS product_key,
    o.customer_id                        AS customer_key,
    CAST(o.order_ts AS DATE)             AS date_key,
    o.status,
    oi.quantity,
    oi.quantity * oi.unit_price                          AS gross_revenue,
    oi.quantity * oi.unit_price * oi.discount            AS discount_amount,
    oi.quantity * oi.unit_price * (1 - oi.discount)      AS net_revenue,
    oi.quantity * p.unit_cost                            AS cost,
    oi.quantity * oi.unit_price * (1 - oi.discount)
        - oi.quantity * p.unit_cost                      AS margin
FROM stg_order_items oi
JOIN stg_orders    o ON oi.order_id  = o.order_id
JOIN stg_products  p ON oi.product_id = p.product_id
WHERE o.status IN ('completed', 'returned');

INSERT INTO fact_sales
SELECT * FROM _fact_new
ON CONFLICT (sales_key) DO UPDATE SET
    product_key     = EXCLUDED.product_key,
    customer_key    = EXCLUDED.customer_key,
    date_key        = EXCLUDED.date_key,
    status          = EXCLUDED.status,
    quantity        = EXCLUDED.quantity,
    gross_revenue   = EXCLUDED.gross_revenue,
    discount_amount = EXCLUDED.discount_amount,
    net_revenue     = EXCLUDED.net_revenue,
    cost            = EXCLUDED.cost,
    margin          = EXCLUDED.margin;

DELETE FROM fact_sales WHERE sales_key NOT IN (SELECT sales_key FROM _fact_new);

DROP TABLE _fact_new;
