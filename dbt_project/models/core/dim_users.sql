WITH stg_users AS (
    SELECT * FROM {{ ref('stg_users') }}
)

SELECT
    user_id,
    first_name,
    last_name,
    email,
    signup_date,
    EXTRACT(YEAR FROM signup_date) AS signup_year,
    EXTRACT(MONTH FROM signup_date) AS signup_month
FROM stg_users
