-- stg_customers.sql
-- Staging model: clean and deduplicate raw customer records

WITH source AS (
    SELECT * FROM {{ source('raw', 'customers') }}
),

deduped AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY _ingested_at DESC
        ) AS row_num
    FROM source
    WHERE customer_id IS NOT NULL
),

cleaned AS (
    SELECT
        customer_id::VARCHAR                        AS customer_id,
        INITCAP(TRIM(first_name))                   AS first_name,
        INITCAP(TRIM(last_name))                    AS last_name,
        CONCAT(INITCAP(TRIM(first_name)), ' ', INITCAP(TRIM(last_name))) AS full_name,
        LOWER(TRIM(email))                          AS email,
        LOWER(TRIM(country))                        AS country,
        signup_date::DATE                           AS signup_date,
        COALESCE(phone, 'unknown')                  AS phone,
        _ingested_at
    FROM deduped
    WHERE row_num = 1
      AND email LIKE '%@%'  -- basic email validation
)

SELECT * FROM cleaned
