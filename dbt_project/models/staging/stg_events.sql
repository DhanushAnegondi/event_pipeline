WITH raw AS (
    SELECT * FROM {{ source('raw', 'RAW_EVENTS') }}
)

SELECT
    raw_data:event_id::VARCHAR AS event_id,
    raw_data:user_id::VARCHAR AS user_id,
    raw_data:event_type::VARCHAR AS event_type,
    raw_data:event_timestamp::TIMESTAMP AS event_timestamp,
    raw_data:device_type::VARCHAR AS device_type,
    raw_data:session_id::VARCHAR AS session_id,
    raw_data:product_id::VARCHAR AS product_id,
    raw_data:price::FLOAT AS price,
    file_name,
    loaded_at
FROM raw
