-- Query 1: Purchasing Session AOV Distribution (Mean vs. Median vs. P90)
SELECT
    COUNT(*) AS purchasing_sessions,
    ROUND(SUM(session_revenue), 2) AS total_gross_revenue,
    ROUND(AVG(session_revenue), 2) AS mean_aov,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY session_revenue)::NUMERIC, 2) AS median_aov,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY session_revenue)::NUMERIC, 2) AS p90_order_value
FROM mart_session_funnel
WHERE is_purchase_session = 1
  AND user_session <> 'unknown_session';

-- Query 2: Category Revenue Pareto (Cumulative Revenue Share)
WITH cat_rev AS (
    SELECT
        c.main_category,
        COUNT(*) AS purchase_items,
        ROUND(SUM(e.event_price), 2) AS revenue
    FROM fact_events e
    JOIN dim_categories c ON e.category_id = c.category_id
    WHERE e.event_type = 'purchase'
    GROUP BY c.main_category
)
SELECT
    main_category,
    purchase_items,
    revenue,
    ROUND(revenue / SUM(revenue) OVER () * 100, 2) AS rev_share_pct,
    ROUND(SUM(revenue) OVER (ORDER BY revenue DESC) / SUM(revenue) OVER () * 100, 2) AS cumulative_rev_pct
FROM cat_rev
ORDER BY revenue DESC
LIMIT 10;

-- Query 3: Top 3 Best-Selling Products in Top 5 Categories (Fixes Legacy rankING < 3 Bug)
WITH top_cats AS (
    SELECT c.main_category
    FROM fact_events e
    JOIN dim_categories c ON e.category_id = c.category_id
    WHERE e.event_type = 'purchase'
      AND c.main_category <> 'uncategorized'
    GROUP BY c.main_category
    ORDER BY SUM(e.event_price) DESC
    LIMIT 5
),
ranked_products AS (
    SELECT
        c.main_category,
        p.product_id,
        p.brand,
        COUNT(*) AS units_sold,
        ROUND(SUM(e.event_price), 2) AS product_revenue,
        ROW_NUMBER() OVER (
            PARTITION BY c.main_category
            ORDER BY COUNT(*) DESC, SUM(e.event_price) DESC
        ) AS category_rank
    FROM fact_events e
    JOIN dim_products p ON e.product_id = p.product_id
    JOIN dim_categories c ON e.category_id = c.category_id
    WHERE e.event_type = 'purchase'
      AND c.main_category IN (SELECT main_category FROM top_cats)
    GROUP BY c.main_category, p.product_id, p.brand
)
SELECT
    main_category,
    category_rank,
    product_id,
    brand,
    units_sold,
    product_revenue
FROM ranked_products
WHERE category_rank <= 3
ORDER BY main_category, category_rank;
