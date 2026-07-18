-- Clean + type the raw customer feed. Views keep staging cheap and always fresh.
CREATE OR REPLACE VIEW stg_customers AS
SELECT
    CAST(customer_id AS INTEGER)      AS customer_id,
    TRIM(name)                        AS customer_name,
    NULLIF(TRIM(region), '')          AS region,
    TRIM(segment)                     AS segment,
    CAST(signup_date AS DATE)         AS signup_date
FROM raw_customers;
