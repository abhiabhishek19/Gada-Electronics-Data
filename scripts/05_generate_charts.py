import csv
import html
import os


def esc(text: str) -> str:
    return html.escape(str(text))


def svg_header(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="Arial, Helvetica, sans-serif">',
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.5"/>',
        f'  <text x="32" y="40" font-size="20" font-weight="700" fill="#0f172a">{esc(title)}</text>',
        f'  <text x="32" y="63" font-size="13" fill="#475569">{esc(subtitle)}</text>',
        f'  <line x1="32" y1="78" x2="{width - 32}" y2="78" stroke="#e2e8f0" stroke-width="1"/>',
    ]


def build_chart_1():
    with open("analysis/02_funnel_and_abandonment_q1.csv", encoding="utf-8") as f:
        q1 = next(csv.DictReader(f))
    with open("analysis/02_funnel_and_abandonment_q3.csv", encoding="utf-8") as f:
        q3 = list(csv.DictReader(f))

    order = ["Budget (<$25)", "Mid-Range ($25-$99)", "Upper-Mid ($100-$299)", "Premium ($300+)"]
    q3_map = {r["entry_price_tier"]: r for r in q3}
    tiers = [q3_map[k] for k in order if k in q3_map]

    w, h = 960, 440
    lines = svg_header(
        w, h,
        "E-Commerce Conversion Funnel & Price-Tier Cart Abandonment",
        "490,398 Valid Sessions | Overall View-to-Purchase: 4.98% | Cart Abandonment: 49.69%"
    )

    lines.append('  <text x="32" y="108" font-size="15" font-weight="700" fill="#1e293b">A. Session Conversion Funnel</text>')
    stages = [
        ("Product Views", int(q1["view_sessions"]), "100.0% of view sessions", "#1d4ed8"),
        ("Added to Cart", int(q1["cart_sessions"]), f"{q1['view_to_cart_pct']}% View-to-Cart", "#0284c7"),
        ("Completed Purchase", int(q1["purchase_sessions"]), f"{q1['view_to_purchase_pct']}% View-to-Purchase", "#059669"),
    ]
    max_val = stages[0][1]
    bar_max_w = 330
    for idx, (label, val, sub, color) in enumerate(stages):
        y = 135 + idx * 92
        bw = max(24, int(val / max_val * bar_max_w))
        lines.append(f'  <text x="32" y="{y + 18}" font-size="13" font-weight="600" fill="#0f172a">{esc(label)}</text>')
        lines.append(f'  <text x="32" y="{y + 36}" font-size="11.5" fill="#64748b">{esc(sub)}</text>')
        lines.append(f'  <rect x="32" y="{y + 44}" width="{bar_max_w}" height="24" rx="5" fill="#f1f5f9"/>')
        lines.append(f'  <rect x="32" y="{y + 44}" width="{bw}" height="24" rx="5" fill="{color}"/>')
        lines.append(f'  <text x="{32 + bw + 8}" y="{y + 60}" font-size="12.5" font-weight="700" fill="#0f172a">{val:,}</text>')

    lines.append('  <line x1="475" y1="95" x2="475" y2="410" stroke="#e2e8f0" stroke-width="1"/>')
    lines.append('  <text x="505" y="108" font-size="15" font-weight="700" fill="#1e293b">B. Cart Abandonment Rate by Price Tier</text>')
    lines.append('  <text x="505" y="126" font-size="11.5" fill="#64748b">Chi-Square = 302.44 (p = 2.94e-65) — sharp spike above $100</text>')

    r_bar_max = 200
    for idx, row in enumerate(tiers):
        y = 152 + idx * 65
        rate = float(row["cart_abandonment_pct"])
        aov = float(row["avg_order_value"])
        bw = int(rate / 70.0 * r_bar_max)
        color = "#dc2626" if rate >= 52.0 else "#f59e0b"
        lines.append(f'  <text x="505" y="{y + 15}" font-size="12" font-weight="600" fill="#0f172a">{esc(row["entry_price_tier"])}</text>')
        lines.append(f'  <text x="505" y="{y + 32}" font-size="11" fill="#64748b">AOV: ${aov:,.2f} | Carts: {int(row["cart_sessions"]):,}</text>')
        lines.append(f'  <rect x="675" y="{y + 6}" width="{r_bar_max}" height="24" rx="5" fill="#f1f5f9"/>')
        lines.append(f'  <rect x="675" y="{y + 6}" width="{bw}" height="24" rx="5" fill="{color}"/>')
        lines.append(f'  <text x="{675 + bw + 8}" y="{y + 22}" font-size="12.5" font-weight="700" fill="#0f172a">{rate:.2f}%</text>')

    lines.append("</svg>")
    with open("charts/01_funnel_and_abandonment.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build_chart_2():
    with open("analysis/04_cohort_retention_q1.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["cohort"] != "2021-03"]

    w, h = 960, 420
    lines = svg_header(
        w, h,
        "Monthly User Acquisition & Active Retention Matrix (Month 0 – Month 5)",
        "406,801 Users Acquired Sep 2020 – Feb 2021 | Steep Month-1 Decay Highlights Lifecycle Re-Engagement Opportunity"
    )

    cols = ["Cohort", "New Users", "Month 0", "Month 1", "Month 2", "Month 3", "Month 4", "Month 5"]
    col_x = [36, 130, 245, 355, 465, 575, 685, 795]
    col_w = [88, 105, 102, 102, 102, 102, 102, 102]

    for c_idx, title in enumerate(cols):
        align = "start" if c_idx == 0 else "middle"
        tx = col_x[c_idx] if c_idx == 0 else col_x[c_idx] + col_w[c_idx] // 2
        lines.append(f'  <text x="{tx}" y="108" text-anchor="{align}" font-size="12.5" font-weight="700" fill="#334155">{title}</text>')

    m_keys = ["m0_pct", "m1_pct", "m2_pct", "m3_pct", "m4_pct", "m5_pct"]
    for r_idx, row in enumerate(rows):
        y = 124 + r_idx * 44
        lines.append(f'  <text x="36" y="{y + 23}" font-size="13" font-weight="700" fill="#0f172a">{esc(row["cohort"])}</text>')
        lines.append(f'  <text x="{col_x[1] + col_w[1]//2}" y="{y + 23}" text-anchor="middle" font-size="12.5" fill="#334155">{int(row["cohort_users"]):,}</text>')

        max_valid_m = 5 - r_idx
        for m_idx, mk in enumerate(m_keys):
            cx = col_x[m_idx + 2]
            cw = col_w[m_idx + 2]
            if m_idx > max_valid_m:
                lines.append(f'  <rect x="{cx}" y="{y}" width="{cw}" height="34" rx="5" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1"/>')
                lines.append(f'  <text x="{cx + cw//2}" y="{y + 22}" text-anchor="middle" font-size="12" fill="#94a3b8">—</text>')
            else:
                val = float(row[mk])
                if m_idx == 0:
                    bg, fg = "#1e3a8a", "#ffffff"
                elif val >= 5.0:
                    bg, fg = "#1d4ed8", "#ffffff"
                elif val >= 2.0:
                    bg, fg = "#3b82f6", "#ffffff"
                elif val >= 0.7:
                    bg, fg = "#93c5fd", "#0f172a"
                else:
                    bg, fg = "#dbeafe", "#1e3a8a"
                lines.append(f'  <rect x="{cx}" y="{y}" width="{cw}" height="34" rx="5" fill="{bg}"/>')
                lines.append(f'  <text x="{cx + cw//2}" y="{y + 22}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{fg}">{val:.2f}%</text>')

    lines.append("</svg>")
    with open("charts/02_cohort_retention_heatmap.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build_chart_3():
    with open("analysis/05_rfm_segmentation_q1.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    w, h = 960, 440
    lines = svg_header(
        w, h,
        "RFM Buyer Segmentation: Customer Share vs. Gross Revenue Share",
        "21,304 Purchasing Users ($5.13M GMV) | Top 13.96% 'Champions' Generate 40.51% of Total Revenue ($698 Avg LTV)"
    )

    lines.append('  <rect x="32" y="96" width="14" height="14" rx="3" fill="#94a3b8"/>')
    lines.append('  <text x="52" y="108" font-size="12" font-weight="600" fill="#334155">Share of Buyers (%)</text>')
    lines.append('  <rect x="200" y="96" width="14" height="14" rx="3" fill="#059669"/>')
    lines.append('  <text x="220" y="108" font-size="12" font-weight="600" fill="#334155">Share of Gross Revenue (%)</text>')

    bar_x = 265
    max_bar_w = 460
    for idx, r in enumerate(rows):
        y = 132 + idx * 58
        b_share = float(r["buyer_share_pct"])
        r_share = float(r["revenue_share_pct"])
        ltv = float(r["avg_ltv"])
        rev = float(r["total_revenue"])

        bw_b = max(4, int(b_share / 45.0 * max_bar_w))
        bw_r = max(4, int(r_share / 45.0 * max_bar_w))

        lines.append(f'  <text x="32" y="{y + 16}" font-size="13" font-weight="700" fill="#0f172a">{esc(r["rfm_segment"])}</text>')
        lines.append(f'  <text x="32" y="{y + 33}" font-size="11" fill="#64748b">{int(r["buyer_count"]):,} buyers | LTV: ${ltv:,.2f}</text>')

        lines.append(f'  <rect x="{bar_x}" y="{y + 3}" width="{bw_b}" height="15" rx="3" fill="#94a3b8"/>')
        lines.append(f'  <text x="{bar_x + bw_b + 8}" y="{y + 15}" font-size="11.5" font-weight="600" fill="#475569">{b_share:.2f}% buyers</text>')

        lines.append(f'  <rect x="{bar_x}" y="{y + 22}" width="{bw_r}" height="16" rx="3" fill="#059669"/>')
        lines.append(f'  <text x="{bar_x + bw_r + 8}" y="{y + 34}" font-size="12" font-weight="700" fill="#065f46">{r_share:.2f}% rev (${rev/1e6:.2f}M)</text>')

    lines.append("</svg>")
    with open("charts/03_rfm_segment_value.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build_chart_4():
    with open("analysis/conversion_driver_odds_ratios.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    w, h = 960, 450
    lines = svg_header(
        w, h,
        "Diagnostic Conversion Drivers: Logistic Regression Odds Ratios (95% CI)",
        "490,398 Sessions Modeled | ROC-AUC = 0.7577 | Multi-View Engagement & Repeat Visits Lead Conversion Lift"
    )

    plot_x0 = 300
    plot_w = 450
    max_or = 5.0

    for tick in [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]:
        gx = plot_x0 + int(tick / max_or * plot_w)
        is_ref = (tick == 1.0)
        stroke = "#dc2626" if is_ref else "#e2e8f0"
        dash = ' stroke-dasharray="5,4"' if is_ref else ""
        sw = "1.8" if is_ref else "1"
        lines.append(f'  <line x1="{gx}" y1="100" x2="{gx}" y2="395" stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        lbl = "1.0x (No Lift)" if is_ref else f"{tick:.1f}x"
        lbl_col = "#dc2626" if is_ref else "#64748b"
        lines.append(f'  <text x="{gx}" y="415" text-anchor="middle" font-size="11.5" font-weight="600" fill="{lbl_col}">{lbl}</text>')

    for idx, r in enumerate(rows):
        y = 115 + idx * 40
        or_val = float(r["odds_ratio"])
        ci_l = float(r["or_ci_low"])
        ci_h = float(r["or_ci_high"])
        pval = float(r["p_value"])

        cx = plot_x0 + int(or_val / max_or * plot_w)
        x_l = plot_x0 + int(ci_l / max_or * plot_w)
        x_h = plot_x0 + int(ci_h / max_or * plot_w)

        if pval >= 0.05:
            color = "#64748b"
        elif or_val > 1.0:
            color = "#1d4ed8"
        else:
            color = "#d97706"

        lines.append(f'  <text x="32" y="{y + 15}" font-size="12.5" font-weight="600" fill="#0f172a">{esc(r["feature"])}</text>')
        lines.append(f'  <line x1="{x_l}" y1="{y + 11}" x2="{x_h}" y2="{y + 11}" stroke="{color}" stroke-width="3"/>')
        lines.append(f'  <circle cx="{cx}" cy="{y + 11}" r="5.5" fill="{color}"/>')
        sig_tag = " (ns)" if pval >= 0.05 else ""
        lines.append(f'  <text x="{max(x_h + 10, cx + 12)}" y="{y + 15}" font-size="12" font-weight="700" fill="#0f172a">{or_val:.2f}x [{ci_l:.2f}–{ci_h:.2f}]{sig_tag}</text>')

    lines.append("</svg>")
    with open("charts/04_conversion_driver_odds_ratios.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    os.makedirs("charts", exist_ok=True)
    build_chart_1()
    build_chart_2()
    build_chart_3()
    build_chart_4()
    print("=== PHASE 6 COMPLETE: Generated 4 vector charts in charts/ ===")


if __name__ == "__main__":
    main()
