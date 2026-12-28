-- Query 1: Monthly User Acquisition & Active Retention Matrix (Month 0 to Month 5)
WITH user_activity_months AS (
    SELECT DISTINCT
        u.user_id,
        u.cohort_month,
        DATE_TRUNC('month', e.event_time)::DATE AS activity_month,
        (
            (EXTRACT(YEAR FROM DATE_TRUNC('month', e.event_time)) - EXTRACT(YEAR FROM u.cohort_month)) * 12
            + (EXTRACT(MONTH FROM DATE_TRUNC('month', e.event_time)) - EXTRACT(MONTH FROM u.cohort_month))
        )::INT AS month_offset
    FROM mart_user_cohorts_rfm u
    JOIN fact_events e ON u.user_id = e.user_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_users
    FROM mart_user_cohorts_rfm
    GROUP BY cohort_month
)
SELECT
    TO_CHAR(c.cohort_month, 'YYYY-MM') AS cohort,
    c.cohort_users,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 0)::NUMERIC / c.cohort_users * 100, 2) AS m0_pct,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 1)::NUMERIC / c.cohort_users * 100, 2) AS m1_pct,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 2)::NUMERIC / c.cohort_users * 100, 2) AS m2_pct,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 3)::NUMERIC / c.cohort_users * 100, 2) AS m3_pct,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 4)::NUMERIC / c.cohort_users * 100, 2) AS m4_pct,
    ROUND(COUNT(DISTINCT a.user_id) FILTER (WHERE a.month_offset = 5)::NUMERIC / c.cohort_users * 100, 2) AS m5_pct
FROM cohort_sizes c
LEFT JOIN user_activity_months a ON c.cohort_month = a.cohort_month
GROUP BY c.cohort_month, c.cohort_users
ORDER BY c.cohort_month;

-- Query 2: Repeat Visitor & Repeat Buyer Summary Across All Users
SELECT
    COUNT(*) AS total_users,
    SUM(is_repeat_visitor) AS repeat_visitors,
    ROUND(SUM(is_repeat_visitor)::NUMERIC / COUNT(*) * 100, 2) AS repeat_visitor_pct,
    COUNT(*) FILTER (WHERE purchase_sessions >= 1) AS total_buyers,
    SUM(is_repeat_buyer) AS repeat_buyers,
    ROUND(SUM(is_repeat_buyer)::NUMERIC / NULLIF(COUNT(*) FILTER (WHERE purchase_sessions >= 1), 0) * 100, 2) AS repeat_buyer_pct
FROM mart_user_cohorts_rfm;
