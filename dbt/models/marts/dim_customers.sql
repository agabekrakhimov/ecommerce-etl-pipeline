-- dim_customers.sql
-- Dimension table: one row per customer with lifetime metrics

WITH customers AS (
    SELECT * FROM {{ ref('stg_customers') }}
),

orders AS (
    SELECT * FROM {{ ref('fct_orders') }}
),

customer_metrics AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id)        AS total_orders,
        SUM(line_total)                 AS lifetime_revenue,
        ROUND(AVG(line_total), 2)       AS avg_order_value,
        MIN(order_date)                 AS first_order_date,
        MAX(order_date)                 AS last_order_date,
        DATE_PART('day', MAX(order_date) - MIN(order_date)) AS customer_tenure_days
    FROM orders
    GROUP BY customer_id
),

final AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.email,
        c.country,
        c.signup_date,
        c.phone,

        -- Lifetime metrics
        COALESCE(m.total_orders, 0)         AS total_orders,
        COALESCE(m.lifetime_revenue, 0)     AS lifetime_revenue,
        COALESCE(m.avg_order_value, 0)      AS avg_order_value,
        m.first_order_date,
        m.last_order_date,
        COALESCE(m.customer_tenure_days, 0) AS customer_tenure_days,

        -- Customer segments
        CASE
            WHEN COALESCE(m.lifetime_revenue, 0) >= 5000 THEN 'VIP'
            WHEN COALESCE(m.lifetime_revenue, 0) >= 1000 THEN 'Regular'
            WHEN COALESCE(m.lifetime_revenue, 0) > 0     THEN 'New'
            ELSE 'Inactive'
        END AS customer_segment,

        c._ingested_at
    FROM customers c
    LEFT JOIN customer_metrics m ON c.customer_id = m.customer_id
)

SELECT * FROM final
