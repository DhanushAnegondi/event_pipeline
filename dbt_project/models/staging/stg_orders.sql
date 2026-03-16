WITH raw AS (
    SELECT * FROM {{ source('raw', 'RAW_ORDERS') }}
)

SELECT
    order_id,
    user_id,
    product_id,
    quantity,
    total_amount,
    status,
    file_name,
    loaded_at,
    CAST(order_date AS TIMESTAMP) AS order_date
FROM raw
