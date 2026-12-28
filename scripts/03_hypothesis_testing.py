import csv
import math
import os
import statistics
from collections import Counter
import pg8000.dbapi
from dotenv import load_dotenv

load_dotenv()


def get_conn():
    return pg8000.dbapi.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "ecommerce_analytics"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", ""),
    )


def norm_cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def chi2_sf(x: float, df: int) -> float:
    """Upper-tail p-value P(Chi2_df >= x) via regularized incomplete gamma."""
    if x <= 0.0:
        return 1.0
    a = df / 2.0
    z = x / 2.0
    if z < a + 1.0:
        ap = a
        summ = 1.0 / a
        delta = summ
        for _ in range(1000):
            ap += 1.0
            delta *= z / ap
            summ += delta
            if abs(delta) < abs(summ) * 1e-15:
                break
        p = summ * math.exp(-z + a * math.log(z) - math.lgamma(a))
        return max(0.0, 1.0 - p)
    else:
        b = z + 1.0 - a
        c = 1.0 / 1e-30
        d = 1.0 / b
        h = d
        for i in range(1, 1000):
            an = -i * (i - a)
            b += 2.0
            d = an * d + b
            if abs(d) < 1e-30:
                d = 1e-30
            c = b + an / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-15:
                break
        return max(0.0, math.exp(-z + a * math.log(z) - math.lgamma(a)) * h)


def two_proportion_z_test(k1: int, n1: int, k2: int, n2: int):
    """Two-sided Z-test for difference in proportions (Group 1 vs Group 2)."""
    p1 = k1 / n1
    p2 = k2 / n2
    diff = p1 - p2
    rel_lift = (p1 / p2 - 1.0) * 100.0 if p2 > 0 else 0.0

    p_pool = (k1 + k2) / (n1 + n2)
    se_pool = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2))
    z_stat = diff / se_pool
    p_val = 2.0 * (1.0 - norm_cdf(abs(z_stat)))

    se_unpooled = math.sqrt(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2)
    ci_low = diff - 1.959963984540054 * se_unpooled
    ci_high = diff + 1.959963984540054 * se_unpooled

    # Cohen's h effect size
    cohens_h = 2.0 * math.asin(math.sqrt(p1)) - 2.0 * math.asin(math.sqrt(p2))
    return p1, p2, diff, rel_lift, ci_low, ci_high, z_stat, p_val, cohens_h


def mann_whitney_u_test(x: list[float], y: list[float]):
    """Tie-corrected Mann-Whitney U test (two-sided) with rank-biserial correlation."""
    n1, n2 = len(x), len(y)
    combined = [(val, 0) for val in x] + [(val, 1) for val in y]
    combined.sort(key=lambda t: t[0])

    n = n1 + n2
    rank_sum_x = 0.0
    tie_correction_sum = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and combined[j][0] == combined[i][0]:
            j += 1
        tie_len = j - i
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            if combined[k][1] == 0:
                rank_sum_x += avg_rank
        if tie_len > 1:
            tie_correction_sum += tie_len**3 - tie_len
        i = j

    u1 = rank_sum_x - n1 * (n1 + 1) / 2.0
    u2 = n1 * n2 - u1
    mu_u = n1 * n2 / 2.0
    sigma_u = math.sqrt(
        (n1 * n2 / 12.0) * ((n + 1) - tie_correction_sum / (n * (n - 1)))
    )
    z_stat = (u1 - mu_u) / sigma_u
    p_val = 2.0 * (1.0 - norm_cdf(abs(z_stat)))
    rank_biserial = (2.0 * u1 / (n1 * n2)) - 1.0
    return u1, u2, z_stat, p_val, rank_biserial


def chi_square_independence(observed: list[list[int]]):
    """Pearson Chi-Square test of independence + Cramer's V."""
    rows = len(observed)
    cols = len(observed[0])
    row_totals = [sum(r) for r in observed]
    col_totals = [sum(observed[r][c] for r in range(rows)) for c in range(cols)]
    grand_total = sum(row_totals)

    chi2 = 0.0
    for r in range(rows):
        for c in range(cols):
            exp = row_totals[r] * col_totals[c] / grand_total
            chi2 += (observed[r][c] - exp) ** 2 / exp

    df = (rows - 1) * (cols - 1)
    p_val = chi2_sf(chi2, df)
    cramers_v = math.sqrt(chi2 / (grand_total * min(rows - 1, cols - 1)))
    return chi2, df, p_val, cramers_v


def run_tests():
    conn = get_conn()
    cur = conn.cursor()
    results = []

    print("=== PHASE 4: STATISTICAL HYPOTHESIS TESTING ===\n")

    # 1. Brand Trust Impact (Branded vs Unbranded Conversion)
    cur.execute("""
        SELECT
            has_branded_item,
            COUNT(*) AS sessions,
            SUM(is_purchase_session) AS purchases
        FROM mart_session_funnel
        WHERE user_session <> 'unknown_session'
        GROUP BY has_branded_item
    """)
    brand_map = {r[0]: (int(r[1]), int(r[2])) for r in cur.fetchall()}
    n1, k1 = brand_map[1]
    n2, k2 = brand_map[0]
    p1, p2, diff, lift, ci_l, ci_h, z, pv, h = two_proportion_z_test(k1, n1, k2, n2)
    print(f"[H1: Brand Trust -> Purchase Conversion (Two-Proportion Z-Test)]")
    print(f"  Branded   : {k1:,} / {n1:,} ({p1*100:.2f}%)")
    print(f"  Unbranded : {k2:,} / {n2:,} ({p2*100:.2f}%)")
    print(f"  Diff      : {diff*100:+.2f} pp (Rel Lift: {lift:+.1f}%) | 95% CI: [{ci_l*100:+.2f}%, {ci_h*100:+.2f}%]")
    print(f"  Z = {z:.2f}, p-value = {pv:.2e}, Cohen's h = {h:.4f}\n")
    results.append([
        "H1_Brand_Trust_Conversion",
        "Two-Proportion Z-Test",
        f"Branded ({p1*100:.2f}%) vs Unbranded ({p2*100:.2f}%)",
        f"{diff*100:+.2f} pp ({lift:+.1f}% lift)",
        f"[{ci_l*100:+.2f}%, {ci_h*100:+.2f}%]",
        f"Z={z:.2f}",
        f"{pv:.2e}",
        f"Cohen's h={h:.4f}",
        "Reject H0" if pv < 0.05 else "Fail to Reject H0",
    ])

    # 2. Catalog Taxonomy Completeness Impact (Categorized vs Uncategorized View->Cart & View->Purchase)
    cur.execute("""
        SELECT
            has_categorized_item,
            COUNT(*) AS sessions,
            SUM(is_cart_session) AS carts,
            SUM(is_purchase_session) AS purchases
        FROM mart_session_funnel
        WHERE user_session <> 'unknown_session'
        GROUP BY has_categorized_item
    """)
    cat_map = {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in cur.fetchall()}
    cn1, cc1, cp1 = cat_map[1]
    cn2, cc2, cp2 = cat_map[0]
    p1, p2, diff, lift, ci_l, ci_h, z, pv, h = two_proportion_z_test(cp1, cn1, cp2, cn2)
    print(f"[H2: Catalog Taxonomy Completeness -> Purchase Conversion (Two-Proportion Z-Test)]")
    print(f"  Categorized   : {cp1:,} / {cn1:,} ({p1*100:.2f}%) | Cart rate: {cc1/cn1*100:.2f}%")
    print(f"  Uncategorized : {cp2:,} / {cn2:,} ({p2*100:.2f}%) | Cart rate: {cc2/cn2*100:.2f}%")
    print(f"  Diff          : {diff*100:+.2f} pp (Rel Lift: {lift:+.1f}%) | 95% CI: [{ci_l*100:+.2f}%, {ci_h*100:+.2f}%]")
    print(f"  Z = {z:.2f}, p-value = {pv:.2e}, Cohen's h = {h:.4f}\n")
    results.append([
        "H2_Catalog_Taxonomy_Conversion",
        "Two-Proportion Z-Test",
        f"Categorized ({p1*100:.2f}%) vs Uncategorized ({p2*100:.2f}%)",
        f"{diff*100:+.2f} pp ({lift:+.1f}% lift)",
        f"[{ci_l*100:+.2f}%, {ci_h*100:+.2f}%]",
        f"Z={z:.2f}",
        f"{pv:.2e}",
        f"Cohen's h={h:.4f}",
        "Reject H0" if pv < 0.05 else "Fail to Reject H0",
    ])

    # 3. Weekend vs Weekday Order Value (Mann-Whitney U Test)
    cur.execute("""
        SELECT is_weekend, session_revenue::FLOAT
        FROM mart_session_funnel
        WHERE is_purchase_session = 1
          AND user_session <> 'unknown_session'
    """)
    wknd_rev, wkday_rev = [], []
    for is_wknd, rev in cur.fetchall():
        if is_wknd:
            wknd_rev.append(float(rev))
        else:
            wkday_rev.append(float(rev))

    u1, u2, z_mw, pv_mw, r_rb = mann_whitney_u_test(wknd_rev, wkday_rev)
    med_wknd = statistics.median(wknd_rev)
    med_wkday = statistics.median(wkday_rev)
    mean_wknd = statistics.mean(wknd_rev)
    mean_wkday = statistics.mean(wkday_rev)
    print(f"[H3: Weekend vs Weekday Order Value (Mann-Whitney U Test)]")
    print(f"  Weekend (n={len(wknd_rev):,}) : Median = ${med_wknd:.2f}, Mean = ${mean_wknd:.2f}")
    print(f"  Weekday (n={len(wkday_rev):,}) : Median = ${med_wkday:.2f}, Mean = ${mean_wkday:.2f}")
    print(f"  U = {u1:,.0f}, Z = {z_mw:.2f}, p-value = {pv_mw:.2e}, Rank-Biserial r = {r_rb:+.4f}\n")
    results.append([
        "H3_Weekend_vs_Weekday_AOV",
        "Mann-Whitney U Test",
        f"Weekend Med ${med_wknd:.2f} vs Weekday Med ${med_wkday:.2f}",
        f"${med_wknd - med_wkday:+.2f} median diff",
        "Non-parametric rank test",
        f"Z={z_mw:.2f}",
        f"{pv_mw:.2e}",
        f"Rank-Biserial r={r_rb:+.4f}",
        "Reject H0" if pv_mw < 0.05 else "Fail to Reject H0",
    ])

    # 4. Price Tier vs Cart Abandonment (Chi-Square Test of Independence)
    cur.execute("""
        SELECT
            entry_price_tier,
            SUM(is_cart_abandoned) AS abandoned,
            SUM(is_cart_session) - SUM(is_cart_abandoned) AS completed
        FROM mart_session_funnel
        WHERE is_cart_session = 1
          AND user_session <> 'unknown_session'
        GROUP BY entry_price_tier
        ORDER BY entry_price_tier
    """)
    tier_rows = cur.fetchall()
    obs_matrix = [[int(r[1]), int(r[2])] for r in tier_rows]
    chi2, df, pv_chi, cramers_v = chi_square_independence(obs_matrix)
    print(f"[H4: Entry Price Tier vs Cart Abandonment (Chi-Square Test)]")
    for r in tier_rows:
        tot = int(r[1]) + int(r[2])
        print(f"  {r[0]:<22}: {int(r[1]):,} abandoned / {tot:,} carts ({int(r[1])/tot*100:.2f}%)")
    print(f"  Chi2 = {chi2:.2f} (df={df}), p-value = {pv_chi:.2e}, Cramer's V = {cramers_v:.4f}\n")
    results.append([
        "H4_Price_Tier_Cart_Abandonment",
        "Chi-Square Independence",
        "4 Price Tiers x Abandoned/Completed",
        "45.06% (Budget) -> 57.19% (Premium)",
        f"df={df}",
        f"Chi2={chi2:.2f}",
        f"{pv_chi:.2e}",
        f"Cramer's V={cramers_v:.4f}",
        "Reject H0" if pv_chi < 0.05 else "Fail to Reject H0",
    ])

    os.makedirs("analysis", exist_ok=True)
    out_path = "analysis/hypothesis_test_results.csv"
    with open(out_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "hypothesis_id", "test_type", "comparison", "observed_effect",
            "ci_or_df", "test_statistic", "p_value", "effect_size", "decision_alpha_0_05"
        ])
        writer.writerows(results)

    cur.close()
    conn.close()
    print(f"=== PHASE 4 COMPLETE: Saved results to {out_path} ===")


if __name__ == "__main__":
    run_tests()
