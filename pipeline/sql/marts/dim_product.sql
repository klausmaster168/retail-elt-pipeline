CREATE OR REPLACE TABLE dim_product AS
SELECT
    product_id AS product_key,
    product_name,
    category,
    unit_cost,
    list_price
FROM stg_products;
