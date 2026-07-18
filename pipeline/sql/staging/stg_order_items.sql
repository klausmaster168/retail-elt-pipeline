CREATE OR REPLACE VIEW stg_order_items AS
SELECT
    CAST(order_id AS INTEGER)     AS order_id,
    CAST(product_id AS INTEGER)   AS product_id,
    CAST(quantity AS INTEGER)     AS quantity,
    CAST(unit_price AS DOUBLE)    AS unit_price,
    CAST(discount AS DOUBLE)      AS discount
FROM raw_order_items;
