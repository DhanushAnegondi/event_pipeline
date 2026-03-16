WITH raw AS (
    SELECT * FROM {{ source('raw', 'RAW_USERS') }}
),

deduped AS (
    -- Get the most recent record per user if there are updates
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY loaded_at DESC) AS rn
    FROM raw
)

SELECT
    user_id,
    first_name,
    last_name,
    email,
    loaded_at,
    CAST(signup_date AS DATE) AS signup_date
FROM deduped
WHERE rn = 1
