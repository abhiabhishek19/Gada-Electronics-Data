# E-Commerce Funnel, Cohort Retention & Conversion Analytics

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Star_Schema_%26_Marts-336791?style=flat-square&logo=postgresql&logoColor=white)
![Python](https://img.shields.io/badge/Python-Statistical_Modeling-3776AB?style=flat-square&logo=python&logoColor=white)
![Focus](https://img.shields.io/badge/Focus-Product_%26_Growth_Analytics-059669?style=flat-square)

**Where does an online electronics store lose $5M+ in potential revenue—and which levers actually make shoppers buy?**

This project analyzes **885,129 clickstream events** across **407,283 shoppers** and **490,398 sessions** (**$5.13M GMV**, Sep 2020 – Feb 2021). Combining **PostgreSQL analytical marts**, **statistical hypothesis testing**, and **logistic regression**, it diagnoses checkout drop-offs, quantifies the revenue cost of missing catalog metadata, and sizes **+$360K to +$587K** in actionable growth opportunities.

---

## Project Scorecard

| Total Gross Revenue | Sessions & Users | Overall Conversion | Cart Abandonment | Model Accuracy |
| :---: | :---: | :---: | :---: | :---: |
| **$5.13M** | **490,398** sessions | **4.98%** (`View → Buy`) | **49.69%** (`20,508` carts) | **0.7577** ROC-AUC |
| `24,344` orders \| `$87.16` median AOV | `407,283` unique shoppers | `8.45%` `View → Cart` | Peaks at **57.19%** (`$300+`) | `490K` sessions modeled |

---

## 3 High-Impact Growth Recommendations

| Growth Lever | What the Data Shows | Recommended Action | Est. Revenue Impact |
| :--- | :--- | :--- | :--- |
| **1. Fix Missing Product Categories** | **26.7%** of traffic (`144,093` sessions) lands on items missing `category_code`. Those sessions convert at **3.28%** vs. **5.66%** for categorized items (**+72.7% lift**, `p < 1e-16`). | Enforce category tagging at SKU upload and backfill top uncategorized sellers (`product_id = 1821813` alone drove **$213.8K**). | **+$139K – $145K** GMV *(from a conservative +1.0 pp conversion lift)* |
| **2. Recover `$100+` Abandoned Carts** | Cart abandonment jumps from **45.06%** (`<$25`) to **52.02%** (`$100–$299`) and **57.19%** (`$300+`), leaving **9,967** high-ticket carts unpurchased. | Trigger automated 1-hour cart reminders offering EMI/installment options and price-drop alerts on carts **≥ $100**. | **+$221K – $442K** GMV *(at a 5%–10% cart recovery rate)* |
| **3. Convert First-Time Buyers Early** | Month-1 retention drops to **2.05%–2.76%** (`11.69%` repeat buyers), while **Champions** (`13.96%` of buyers) drive **40.51% ($2.08M)** of revenue. | Target **5,440 Recent/Promising** one-time buyers (`$207.92` avg spend) with a Day-14 accessory cross-sell campaign. | Moves high-AOV buyers into repeat **Loyal / Champion** tiers |

---

## Visual Walkthrough

### 1. Checkout Funnel & High-Ticket Cart Drop-Off
* **Biggest Leak (`View → Cart`):** **91.55%** of browsing sessions leave without adding to cart (`8.45%` add-to-cart rate), while **58.99%** of cart sessions complete checkout.
* **Sticker Shock Above $100:** Cart abandonment climbs **+12.13 percentage points** from budget items (`45.06%`) to `$300+` electronics (`57.19%`).

![Funnel and Abandonment](charts/01_funnel_and_abandonment.svg)

---

### 2. Monthly User Cohorts & Retention Decay
* **Holiday Surge, Steep Drop-Off:** User acquisition peaked in Oct–Nov 2020 (`173K+` new shoppers), but Month-1 active retention settled at **2.05%–2.76%** across full cohorts.
* **Retention Opportunity:** Only **12.87%** of visitors return for a second session—making post-purchase lifecycle nudges critical.

![Cohort Retention Heatmap](charts/02_cohort_retention_heatmap.svg)

---

### 3. RFM Buyer Segmentation (Who Drives the Revenue?)
* **Pareto Revenue Concentration:** **Champions** (`13.96%`) and **Loyal Buyers** (`24.86%`) represent **38.82%** of buyers yet generate **64.39% ($3.30M)** of total GMV.
* **Win-Back Target:** **1,181 At-Risk High Spend** customers (`$255.63` avg LTV, `90` days inactive) represent **$301.9K** in prior spend.

![RFM Segment Value](charts/03_rfm_segment_value.svg)

---

### 4. What Actually Drives Purchase Conversion? (Odds Ratios)
* **Top Predictors:** Viewing **2+ products** (`4.40x` odds) and **returning for a repeat session** (`2.50x` odds) are the strongest behavioral conversion signals.
* **Uncovering Simpson's Paradox:** Branded items appear to convert better on their own (`5.10%` vs. `4.56%`), but once category mix (`computers` entry `1.47x`) and taxonomy completeness (`1.31x`) are controlled together, brand labels alone drop to `0.84x`—proving **discoverability and category mix matter more than brand tags alone**.

![Conversion Driver Odds Ratios](charts/04_conversion_driver_odds_ratios.svg)

---

## Statistical Validation Summary

Order values are heavily right-skewed (**$210.53 mean** vs. **$87.16 median**, **P90 = $518.71**), so both parametric proportion tests and non-parametric rank tests were run across all **490,398** valid sessions:

| Hypothesis Tested | Method | Key Result | p-value | Takeaway |
| :--- | :--- | :--- | :---: | :--- |
| **H1: Branded vs. Unbranded Lift** | Two-Proportion Z-Test | `5.10%` vs. `4.56%` (`+11.7%` lift) | `1.48e-13` | Significant alone, but confounded by category mix in H5 |
| **H2: Categorized vs. Uncategorized** | Two-Proportion Z-Test | `5.66%` vs. `3.28%` (`+72.7%` lift) | `< 1e-16` | Missing taxonomy severely depresses conversion |
| **H3: Weekend vs. Weekday Spend** | Mann-Whitney U Test | `$87.66` vs. `$86.51` median AOV | `0.246` | No significant difference in order size by day of week |
| **H4: Price Tier vs. Abandonment** | Chi-Square Test (`df=3`) | `45.06%` (`<$25`) → `57.19%` (`$300+`) | `2.94e-65` | Abandonment rises sharply once cart value crosses `$100` |

---

## Data Engineering & Proposed Experiments

### Warehouse & Data Quality Highlights
* **19-Digit Key Integrity:** Preserved 19-digit `user_id` (`407,283`) and `category_id` (`718`) keys as exact 64-bit `BIGINT`s in PostgreSQL—preventing 15-digit Excel/float truncation collisions.
* **Clean Deduplication:** Stripped **655 exact duplicate log rows** (`884,474` clean events loaded) and isolated `165` null-session events (`0.02%`) so funnel denominators remain exact.
* **Dimensional Marts:** Modeled 3 core tables (`dim_categories`, `dim_products`, `fact_events`) and 2 pre-aggregated marts (`mart_session_funnel`, `mart_user_cohorts_rfm`) reconciling **$5,125,113.92** to the penny.

### Next Steps: Proposed A/B Tests
1. **Taxonomy Backfill Holdout:** Backfill `category_code` on a randomized 50% slice of uncategorized SKUs and measure 14-day `View → Cart` lift against unmapped controls.
2. **High-Ticket Cart Recovery Trigger:** Split abandoned `$100+` carts into a control group vs. a 1-hour triggered email featuring EMI payment options to measure net conversion lift.

---

## Repository Structure & Quickstart

```text
├── scripts/
│   ├── 00_data_audit.py            # Raw CSV data quality & precision audit (885,129 rows)
│   ├── 01_clean_and_load.py        # String-safe Python ETL into PostgreSQL star schema
│   ├── run_sql.py                  # PostgreSQL SQL executor & revenue reconciliation gate
│   ├── 02_run_business_sql.py      # Modular SQL runner exporting analysis/*.csv
│   ├── 03_hypothesis_testing.py    # Z-tests, Mann-Whitney U, and Chi-Square tests
│   ├── 04_conversion_drivers.py    # Maximum-likelihood IRLS Logistic Regression model
│   └── 05_generate_charts.py       # Vector SVG chart generator
├── sql/
│   ├── 01_build_marts.sql          # Session funnel & user cohort/RFM mart definitions
│   ├── 02_funnel_and_abandonment.sql
│   ├── 03_revenue_and_catalog_pareto.sql
│   ├── 04_cohort_retention.sql
│   └── 05_rfm_segmentation.sql
├── analysis/                       # Reproducible CSV outputs from SQL & models
├── charts/                         # Vector SVG charts rendered in README
└── requirements.txt
