-- fct_orders.sql
-- Fact table: one row per order line item, enriched with customer and product info

WITH orders AS (
    SELECT * FROM {{ ref('stg_orders') }}
),

customers AS (
    SELECT * FROM {{ ref('stg_customers') }}
),

products AS (
    SELECT * FROM {{ ref('stg_products') }}
),

joined AS (
    SELECT
        -- Order identifiers
        o.order_id,
        o.customer_id,
        o.product_id,

        -- Dates
        o.order_date,
        o.shipped_date,
        DATE_PART('day', o.shipped_date - o.order_date) AS days_to_ship,

        -- Measures
        o.quantity,
        o.unit_price,
        o.line_total,
        ROUND(o.line_total - (p.unit_cost * o.quantity), 2) AS gross_profit,
        CASE
            WHEN o.line_total > 0
            THEN ROUND((o.line_total - (p.unit_cost * o.quantity)) / o.line_total * 100, 2)
            ELSE 0
        END AS gross_margin_pct,

        -- Order attributes
        o.status,
        o.shipping_country,

        -- Customer attributes
        c.full_name AS customer_name,
        c.country AS customer_country,

        -- Product attributes
        p.product_name,
        p.category AS product_category,

        -- Metadata
        o._ingested_at

    FROM orders o
    LEFT JOIN customers c ON o.customer_id = c.customer_id
    LEFT JOIN products  p ON o.product_id  = p.product_id
)

SELECT * FROM joined
