import os
import sys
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


def execute_sql_file(filepath: str) -> None:
    with open(filepath, mode="r", encoding="utf-8") as f:
        sql_text = f.read()

    conn = get_conn()
    cur = conn.cursor()

    # Strip single-line comments and split statements safely
    cleaned_lines = [
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    ]
    statements = [s.strip() for s in "\n".join(cleaned_lines).split(";") if s.strip()]

    for stmt in statements:
        cur.execute(stmt)

    conn.commit()
    print(f"Executed {len(statements)} statements from {filepath} successfully.")

    # Print Phase 2 verification summary if marts exist
    cur.execute("""
        SELECT
            (SELECT COUNT(*) FROM mart_session_funnel) AS sessions,
            (SELECT COUNT(*) FROM mart_user_cohorts_rfm) AS users,
            (SELECT ROUND(SUM(session_revenue), 2) FROM mart_session_funnel) AS mart_rev,
            (SELECT ROUND(SUM(event_price), 2) FROM fact_events WHERE event_type = 'purchase') AS fact_rev
    """)
    row = cur.fetchone()
    print(f"Sessions in Mart : {row[0]:,}")
    print(f"Users in Mart    : {row[1]:,}")
    print(f"Mart Revenue     : ${row[2]:,.2f}")
    print(f"Fact Revenue     : ${row[3]:,.2f}")

    cur.close()
    conn.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "sql/01_build_marts.sql"
    execute_sql_file(target)
