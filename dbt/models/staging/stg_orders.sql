-- stg_orders.sql
-- Staging model: clean and standardize raw orders data

WITH source AS (
    SELECT * FROM {{ source('raw', 'orders') }}
),

cleaned AS (
    SELECT
        order_id::VARCHAR                           AS order_id,
        customer_id::VARCHAR                        AS customer_id,
        product_id::VARCHAR                         AS product_id,
        order_date::DATE                            AS order_date,
        shipped_date::DATE                          AS shipped_date,
        quantity::INTEGER                           AS quantity,
        unit_price::NUMERIC(10, 2)                  AS unit_price,
        ROUND(quantity * unit_price, 2)             AS line_total,
        UPPER(TRIM(status))                         AS status,
        LOWER(TRIM(shipping_country))               AS shipping_country,
        _ingested_at
    FROM source
    WHERE order_id IS NOT NULL
      AND customer_id IS NOT NULL
      AND quantity > 0
      AND unit_price > 0
)

SELECT * FROM cleaned
