-- 1. Session-Grain Funnel & Abandonment Mart (490K+ sessions)
DROP TABLE IF EXISTS mart_session_funnel;
CREATE TABLE mart_session_funnel AS
WITH session_base AS (
    SELECT
        e.user_session,
        MIN(e.user_id) AS user_id,
        MIN(e.event_time) AS session_start,
        MAX(e.event_time) AS session_end,
        EXTRACT(EPOCH FROM (MAX(e.event_time) - MIN(e.event_time)))::INT AS duration_sec,
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE e.event_type = 'view') AS view_count,
        COUNT(*) FILTER (WHERE e.event_type = 'cart') AS cart_count,
        COUNT(*) FILTER (WHERE e.event_type = 'purchase') AS purchase_count,
        COALESCE(SUM(e.event_price) FILTER (WHERE e.event_type = 'purchase'), 0) AS session_revenue,
        AVG(e.event_price) AS avg_browsed_price,
        MAX(p.is_branded) AS has_branded_item,
        MAX(c.has_taxonomy) AS has_categorized_item
    FROM fact_events e
    JOIN dim_products p ON e.product_id = p.product_id
    JOIN dim_categories c ON e.category_id = c.category_id
    GROUP BY e.user_session
),
entry_attr AS (
    SELECT DISTINCT ON (e.user_session)
        e.user_session,
        c.main_category AS entry_main_category,
        p.price_tier AS entry_price_tier
    FROM fact_events e
    JOIN dim_products p ON e.product_id = p.product_id
    JOIN dim_categories c ON e.category_id = c.category_id
    ORDER BY e.user_session, e.event_time ASC, e.event_id ASC
)
SELECT
    s.*,
    ea.entry_main_category,
    ea.entry_price_tier,
    CASE WHEN s.view_count > 0 THEN 1 ELSE 0 END AS is_view_session,
    CASE WHEN s.cart_count > 0 THEN 1 ELSE 0 END AS is_cart_session,
    CASE WHEN s.purchase_count > 0 THEN 1 ELSE 0 END AS is_purchase_session,
    CASE WHEN s.cart_count > 0 AND s.purchase_count = 0 THEN 1 ELSE 0 END AS is_cart_abandoned,
    EXTRACT(ISODOW FROM s.session_start)::INT IN (6, 7) AS is_weekend
FROM session_base s
JOIN entry_attr ea ON s.user_session = ea.user_session;

CREATE INDEX idx_mart_sess_user ON mart_session_funnel(user_id);
CREATE INDEX idx_mart_sess_cat ON mart_session_funnel(entry_main_category);

-- 2. User-Grain Cohort & RFM Mart (407K+ individual users)
DROP TABLE IF EXISTS mart_user_cohorts_rfm;
CREATE TABLE mart_user_cohorts_rfm AS
WITH dataset_max AS (
    SELECT MAX(event_time) AS max_ts FROM fact_events
),
user_agg AS (
    SELECT
        user_id,
        DATE_TRUNC('month', MIN(event_time))::DATE AS cohort_month,
        MIN(event_time) AS first_seen_ts,
        MAX(event_time) AS last_seen_ts,
        COUNT(DISTINCT user_session) AS total_sessions,
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE event_type = 'cart') AS total_carts,
        COUNT(*) FILTER (WHERE event_type = 'purchase') AS total_purchases,
        COUNT(DISTINCT user_session) FILTER (WHERE event_type = 'purchase') AS purchase_sessions,
        COALESCE(SUM(event_price) FILTER (WHERE event_type = 'purchase'), 0) AS total_spend
    FROM fact_events
    GROUP BY user_id
)
SELECT
    u.*,
    EXTRACT(DAY FROM (d.max_ts - u.last_seen_ts))::INT AS recency_days,
    CASE WHEN u.total_sessions >= 2 THEN 1 ELSE 0 END AS is_repeat_visitor,
    CASE WHEN u.purchase_sessions >= 2 THEN 1 ELSE 0 END AS is_repeat_buyer
FROM user_agg u
CROSS JOIN dataset_max d;

ALTER TABLE mart_user_cohorts_rfm ADD PRIMARY KEY (user_id);
ALTER TABLE mart_session_funnel ADD PRIMARY KEY (user_session);