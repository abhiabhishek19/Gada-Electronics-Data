-- Query 1: Overall Session-Level Conversion Funnel
SELECT
    COUNT(*) AS valid_sessions,
    SUM(is_view_session) AS view_sessions,
    SUM(is_cart_session) AS cart_sessions,
    SUM(is_purchase_session) AS purchase_sessions,
    SUM(is_cart_abandoned) AS abandoned_cart_sessions,
    ROUND(SUM(is_cart_session)::NUMERIC / NULLIF(SUM(is_view_session), 0) * 100, 2) AS view_to_cart_pct,
    ROUND(SUM(is_purchase_session)::NUMERIC / NULLIF(SUM(is_cart_session), 0) * 100, 2) AS cart_to_purchase_pct,
    ROUND(SUM(is_purchase_session)::NUMERIC / NULLIF(SUM(is_view_session), 0) * 100, 2) AS view_to_purchase_pct,
    ROUND(SUM(is_cart_abandoned)::NUMERIC / NULLIF(SUM(is_cart_session), 0) * 100, 2) AS cart_abandonment_pct
FROM mart_session_funnel
WHERE user_session <> 'unknown_session';

-- Query 2: Funnel & Cart Abandonment by Entry Category (Top 10 Categories)
SELECT
    entry_main_category,
    COUNT(*) AS sessions,
    SUM(is_cart_session) AS cart_sessions,
    SUM(is_purchase_session) AS purchase_sessions,
    ROUND(SUM(is_cart_session)::NUMERIC / COUNT(*) * 100, 2) AS session_to_cart_pct,
    ROUND(SUM(is_purchase_session)::NUMERIC / COUNT(*) * 100, 2) AS session_to_purchase_pct,
    ROUND(SUM(is_cart_abandoned)::NUMERIC / NULLIF(SUM(is_cart_session), 0) * 100, 2) AS cart_abandonment_pct,
    ROUND(SUM(session_revenue), 2) AS gross_revenue
FROM mart_session_funnel
WHERE user_session <> 'unknown_session'
GROUP BY entry_main_category
ORDER BY sessions DESC
LIMIT 10;

-- Query 3: Funnel & Cart Abandonment by Entry Price Tier
SELECT
    entry_price_tier,
    COUNT(*) AS sessions,
    SUM(is_cart_session) AS cart_sessions,
    SUM(is_purchase_session) AS purchase_sessions,
    ROUND(SUM(is_purchase_session)::NUMERIC / COUNT(*) * 100, 2) AS session_to_purchase_pct,
    ROUND(SUM(is_cart_abandoned)::NUMERIC / NULLIF(SUM(is_cart_session), 0) * 100, 2) AS cart_abandonment_pct,
    ROUND(AVG(session_revenue) FILTER (WHERE is_purchase_session = 1), 2) AS avg_order_value
FROM mart_session_funnel
WHERE user_session <> 'unknown_session'
GROUP BY entry_price_tier
ORDER BY sessions DESC;
