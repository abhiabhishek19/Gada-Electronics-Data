-- Query 1: Buyer RFM Segmentation & Revenue Contribution
WITH rfm_scores AS (
    SELECT
        user_id,
        recency_days,
        purchase_sessions AS frequency,
        total_spend AS monetary,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY purchase_sessions ASC, total_purchases ASC) AS f_score,
        NTILE(4) OVER (ORDER BY total_spend ASC) AS m_score
    FROM mart_user_cohorts_rfm
    WHERE purchase_sessions >= 1
      AND total_spend > 0
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN '1. Champions'
            WHEN f_score >= 3 AND m_score >= 2 THEN '2. Loyal Buyers'
            WHEN r_score >= 3 AND f_score <= 2 THEN '3. Recent / Promising'
            WHEN r_score = 2 AND m_score >= 3 THEN '4. At-Risk High Spend'
            ELSE '5. Hibernating / One-Time'
        END AS rfm_segment
    FROM rfm_scores
)
SELECT
    rfm_segment,
    COUNT(*) AS buyer_count,
    ROUND(COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER () * 100, 2) AS buyer_share_pct,
    ROUND(SUM(monetary), 2) AS total_revenue,
    ROUND(SUM(monetary) / SUM(SUM(monetary)) OVER () * 100, 2) AS revenue_share_pct,
    ROUND(AVG(monetary), 2) AS avg_ltv,
    ROUND(AVG(frequency), 2) AS avg_orders,
    ROUND(AVG(recency_days), 1) AS avg_recency_days
FROM segmented
GROUP BY rfm_segment
ORDER BY rfm_segment;
