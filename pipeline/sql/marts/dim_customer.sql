-- Customer dimension. Deduplicated on the natural key so a messy source feed
-- (duplicate rows) can't fan out the fact grain on join.
CREATE OR REPLACE TABLE dim_customer AS
SELECT
    customer_id AS customer_key,
    ANY_VALUE(customer_name) AS customer_name,
    ANY_VALUE(region)        AS region,
    ANY_VALUE(segment)       AS segment,
    MIN(signup_date)         AS signup_date
FROM stg_customers
GROUP BY customer_id;
