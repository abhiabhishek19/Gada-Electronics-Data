import csv
import math
import os
import pg8000.dbapi
from dotenv import load_dotenv

load_dotenv()

FEATURE_NAMES = [
    "Intercept",
    "Multi-View Session (2+ Views)",
    "Repeat Visitor (2+ Sessions)",
    "Has Categorized Taxonomy",
    "Has Branded Product",
    "Computers Category Entry",
    "High-Ticket Entry ($100+)",
    "Weekend Session",
]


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


def invert_matrix(mat: list[list[float]]) -> list[list[float]]:
    n = len(mat)
    aug = [mat[i][:] + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        for c in range(col, 2 * n):
            aug[col][c] /= div
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                factor = aug[r][col]
                for c in range(col, 2 * n):
                    aug[r][c] -= factor * aug[col][c]
    return [row[n:] for row in aug]


def run_logistic_driver_analysis():
    conn = get_conn()
    cur = conn.cursor()

    # Aggregate 490,398 sessions into exact sufficient-statistic covariate patterns
    cur.execute("""
        SELECT
            CASE WHEN s.view_count >= 2 THEN 1 ELSE 0 END AS multi_view,
            u.is_repeat_visitor,
            s.has_categorized_item,
            s.has_branded_item,
            CASE WHEN s.entry_main_category = 'computers' THEN 1 ELSE 0 END AS is_computers,
            CASE WHEN s.entry_price_tier IN ('Upper-Mid ($100-$299)', 'Premium ($300+)') THEN 1 ELSE 0 END AS high_ticket,
            CASE WHEN s.is_weekend THEN 1 ELSE 0 END AS is_weekend,
            COUNT(*) AS n_trials,
            SUM(s.is_purchase_session) AS n_success
        FROM mart_session_funnel s
        JOIN mart_user_cohorts_rfm u ON s.user_id = u.user_id
        WHERE s.user_session <> 'unknown_session'
        GROUP BY 1, 2, 3, 4, 5, 6, 7
    """)

    patterns = []
    total_trials = 0
    total_success = 0
    for row in cur.fetchall():
        x = [1.0] + [float(v) for v in row[:7]]
        trials = int(row[7])
        succ = int(row[8])
        patterns.append((x, trials, succ))
        total_trials += trials
        total_success += succ

    p = len(FEATURE_NAMES)
    beta = [0.0] * p

    # IRLS (Newton-Raphson) optimization
    for _ in range(15):
        grad = [0.0] * p
        hess = [[0.0] * p for _ in range(p)]
        for x, trials, succ in patterns:
            z = max(-30.0, min(30.0, sum(beta[j] * x[j] for j in range(p))))
            prob = 1.0 / (1.0 + math.exp(-z))
            diff = succ - trials * prob
            w = trials * prob * (1.0 - prob)
            for j in range(p):
                grad[j] += diff * x[j]
                for k in range(j, p):
                    hess[j][k] += w * x[j] * x[k]
        for j in range(p):
            for k in range(j):
                hess[j][k] = hess[k][j]

        cov_mat = invert_matrix(hess)
        step = [sum(cov_mat[j][k] * grad[k] for k in range(p)) for j in range(p)]
        for j in range(p):
            beta[j] += step[j]
        if max(abs(s) for s in step) < 1e-10:
            break

    # Final covariance matrix for standard errors, CIs, and p-values
    hess = [[0.0] * p for _ in range(p)]
    ll_model = 0.0
    scored_buckets = []
    for x, trials, succ in patterns:
        z = max(-30.0, min(30.0, sum(beta[j] * x[j] for j in range(p))))
        prob = 1.0 / (1.0 + math.exp(-z))
        ll_model += succ * math.log(max(prob, 1e-15)) + (trials - succ) * math.log(max(1.0 - prob, 1e-15))
        scored_buckets.append((prob, trials, succ))
        w = trials * prob * (1.0 - prob)
        for j in range(p):
            for k in range(j, p):
                hess[j][k] += w * x[j] * x[k]
    for j in range(p):
        for k in range(j):
            hess[j][k] = hess[k][j]
    cov_mat = invert_matrix(hess)

    # Null log-likelihood & McFadden's R2
    p_null = total_success / total_trials
    ll_null = total_success * math.log(p_null) + (total_trials - total_success) * math.log(1.0 - p_null)
    mcfadden_r2 = 1.0 - (ll_model / ll_null)

    # Exact ROC-AUC across all 490,398 sessions
    scored_buckets.sort(key=lambda t: t[0])  # ascending predicted probability
    total_neg = total_trials - total_success
    cum_neg_below = 0
    concordant = 0.0
    for prob, trials, succ in scored_buckets:
        neg = trials - succ
        concordant += succ * (cum_neg_below + 0.5 * neg)
        cum_neg_below += neg
    roc_auc = concordant / (total_success * total_neg)

    print("=== PHASE 5: DIAGNOSTIC CONVERSION DRIVER MODEL (LOGISTIC REGRESSION) ===")
    print(f"Sessions Modeled : {total_trials:,} | Purchasing Sessions: {total_success:,} ({p_null*100:.2f}%)")
    print(f"ROC-AUC Score    : {roc_auc:.4f} | McFadden Pseudo-R2: {mcfadden_r2:.4f}\n")

    header = f"{'Driver Feature':<32} | {'Log-Odds':>8} | {'Odds Ratio':>10} | {'95% OR CI':<19} | {'Z-Stat':>7} | {'p-value':>10}"
    print(header)
    print("-" * len(header))

    rows_out = []
    for j in range(p):
        se = math.sqrt(cov_mat[j][j])
        z_val = beta[j] / se
        p_val = 2.0 * (1.0 - norm_cdf(abs(z_val)))
        or_val = math.exp(beta[j])
        or_low = math.exp(beta[j] - 1.959963984540054 * se)
        or_high = math.exp(beta[j] + 1.959963984540054 * se)
        ci_str = f"[{or_low:.2f}x, {or_high:.2f}x]"
        print(f"{FEATURE_NAMES[j]:<32} | {beta[j]:>+8.4f} | {or_val:>9.2f}x | {ci_str:<19} | {z_val:>+7.2f} | {p_val:>10.2e}")
        if j > 0:
            rows_out.append([
                FEATURE_NAMES[j],
                f"{beta[j]:.4f}",
                f"{se:.4f}",
                f"{or_val:.3f}",
                f"{or_low:.3f}",
                f"{or_high:.3f}",
                f"{z_val:.2f}",
                f"{p_val:.2e}",
                f"{roc_auc:.4f}",
            ])

    # Sort drivers by Odds Ratio descending for CSV export
    rows_out.sort(key=lambda r: float(r[3]), reverse=True)
    os.makedirs("analysis", exist_ok=True)
    out_path = "analysis/conversion_driver_odds_ratios.csv"
    with open(out_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "feature", "log_odds", "std_error", "odds_ratio",
            "or_ci_low", "or_ci_high", "z_stat", "p_value", "model_roc_auc"
        ])
        writer.writerows(rows_out)

    cur.close()
    conn.close()
    print(f"\n=== PHASE 5 COMPLETE: Saved driver odds ratios to {out_path} ===")


if __name__ == "__main__":
    run_logistic_driver_analysis()
