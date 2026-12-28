import csv
import os
import pg8000.dbapi
from dotenv import load_dotenv

load_dotenv()

SQL_FILES = [
    "sql/02_funnel_and_abandonment.sql",
    "sql/03_revenue_and_catalog_pareto.sql",
    "sql/04_cohort_retention.sql",
    "sql/05_rfm_segmentation.sql",
]


def get_conn():
    return pg8000.dbapi.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "ecommerce_analytics"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", ""),
    )


def print_table(headers, rows):
    str_rows = [["" if v is None else str(v) for v in row] for row in rows]
    widths = [
        max(len(h), *(len(r[i]) for r in str_rows)) if str_rows else len(h)
        for i, h in enumerate(headers)
    ]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    sep = "-+-".join("-" * w for w in widths)
    print(fmt.format(*headers))
    print(sep)
    for r in str_rows:
        print(fmt.format(*r))


def run_all():
    os.makedirs("analysis", exist_ok=True)
    conn = get_conn()
    cur = conn.cursor()

    for filepath in SQL_FILES:
        stem = os.path.splitext(os.path.basename(filepath))[0]
        with open(filepath, mode="r", encoding="utf-8") as f:
            raw_sql = f.read()

        # Extract query blocks separated by semicolons while keeping title comments
        blocks = [b.strip() for b in raw_sql.split(";") if b.strip()]
        print(f"\n==================== {filepath} ====================")

        for idx, block in enumerate(blocks, start=1):
            lines = block.splitlines()
            title = next((ln.lstrip("- ").strip() for ln in lines if ln.strip().startswith("--")), f"Query {idx}")
            query_sql = "\n".join(ln for ln in lines if not ln.strip().startswith("--")).strip()
            if not query_sql:
                continue

            cur.execute(query_sql)
            headers = [desc[0] for desc in cur.description]
            rows = cur.fetchall()

            print(f"\n[{title}]")
            print_table(headers, rows)

            out_csv = f"analysis/{stem}_q{idx}.csv"
            with open(out_csv, mode="w", encoding="utf-8", newline="") as out_f:
                writer = csv.writer(out_f)
                writer.writerow(headers)
                writer.writerows(rows)

    cur.close()
    conn.close()
    print("\n=== PHASE 3 COMPLETE: All CSV outputs saved to analysis/ ===")


if __name__ == "__main__":
    run_all()
