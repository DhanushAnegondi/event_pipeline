WITH stg_orders AS (
    SELECT * FROM {{ ref('stg_orders') }}
)

SELECT
    order_id,
    user_id,
    product_id,
    quantity,
    total_amount,
    order_date,
    status,
    CAST(order_date AS DATE) AS order_date_day
FROM stg_orders
-- Fact tables usually filter out invalid base data or flag it
WHERE status != 'failed'
