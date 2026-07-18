CREATE OR REPLACE VIEW stg_products AS
SELECT
    CAST(product_id AS INTEGER)   AS product_id,
    TRIM(product_name)            AS product_name,
    TRIM(category)                AS category,
    CAST(unit_cost AS DOUBLE)     AS unit_cost,
    CAST(list_price AS DOUBLE)    AS list_price
FROM raw_products;
