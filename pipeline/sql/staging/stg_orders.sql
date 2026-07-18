CREATE OR REPLACE VIEW stg_orders AS
SELECT
    CAST(order_id AS INTEGER)     AS order_id,
    CAST(customer_id AS INTEGER)  AS customer_id,
    CAST(order_ts AS TIMESTAMP)   AS order_ts,
    LOWER(TRIM(status))           AS status
FROM raw_orders;
