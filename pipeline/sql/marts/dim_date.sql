-- Date dimension built as a contiguous spine from the observed order range,
-- so time-series analysis has no gaps even on days with zero orders.
CREATE OR REPLACE TABLE dim_date AS
WITH bounds AS (
    SELECT MIN(CAST(order_ts AS DATE)) AS d0,
           MAX(CAST(order_ts AS DATE)) AS d1
    FROM stg_orders
),
days AS (
    SELECT CAST(UNNEST(generate_series(
               CAST(d0 AS TIMESTAMP), CAST(d1 AS TIMESTAMP), INTERVAL 1 DAY
           )) AS DATE) AS date_key
    FROM bounds
)
SELECT
    date_key,
    EXTRACT(year  FROM date_key) AS year,
    EXTRACT(month FROM date_key) AS month,
    EXTRACT(day   FROM date_key) AS day,
    EXTRACT(dow   FROM date_key) AS day_of_week,
    CASE WHEN EXTRACT(dow FROM date_key) IN (0, 6) THEN TRUE ELSE FALSE END AS is_weekend
FROM days;
