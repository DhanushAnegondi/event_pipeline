WITH stg_events AS (
    SELECT * FROM {{ ref('stg_events') }}
)

SELECT
    event_id,
    user_id,
    session_id,
    event_type,
    event_timestamp,
    device_type,
    product_id,
    price,
    CAST(event_timestamp AS DATE) AS event_date
FROM stg_events
