import csv
import io
import os
import pg8000.dbapi
from dotenv import load_dotenv

load_dotenv()

RAW_PATH = "data/raw/events.csv"


def get_conn():
    return pg8000.dbapi.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "ecommerce_analytics"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", ""),
    )


def build_and_load() -> None:
    categories = {}  # category_id -> category_code
    products = {}    # product_id -> dict(category_id, brand, latest_price)
    events_buf = io.StringIO()
    events_writer = csv.writer(events_buf, lineterminator="\n")

    seen_exact = set()
    loaded_events = 0
    skipped_dupes = 0

    with open(RAW_PATH, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts = row["event_time"].strip()
            etype = row["event_type"].strip().lower()
            pid = int(row["product_id"].strip())
            cid_raw = row["category_id"].strip()
            cid = int(cid_raw) if cid_raw else 0
            ccode = row["category_code"].strip().replace("\r", "")
            brand = row["brand"].strip().replace("\r", "").lower()
            price = round(float(row["price"].strip() or 0.0), 2)
            uid = int(row["user_id"].strip())
            sess = row["user_session"].strip() or "unknown_session"

            # Deduplicate exact duplicate log entries
            sig = (ts, etype, pid, uid, sess)
            if sig in seen_exact:
                skipped_dupes += 1
                continue
            seen_exact.add(sig)

            # Track category taxonomy (prefer non-empty category_code)
            if cid not in categories or (not categories[cid] and ccode):
                categories[cid] = ccode

            # Track product attributes (prefer non-empty brand/category, keep latest price)
            if pid not in products:
                products[pid] = {
                    "category_id": cid,
                    "brand": brand,
                    "price": price,
                }
            else:
                if not products[pid]["brand"] and brand:
                    products[pid]["brand"] = brand
                if products[pid]["category_id"] == 0 and cid != 0:
                    products[pid]["category_id"] = cid
                if price > 0:
                    products[pid]["price"] = price

            events_writer.writerow([
                ts,
                etype,
                pid,
                cid,
                brand if brand else "unbranded",
                price,
                uid,
                sess,
            ])
            loaded_events += 1

    # Build dim_categories CSV buffer
    cat_buf = io.StringIO()
    cat_writer = csv.writer(cat_buf, lineterminator="\n")
    for cid, ccode in categories.items():
        parts = ccode.split(".") if ccode else []
        main_cat = parts[0] if len(parts) >= 1 else "uncategorized"
        sub_cat = parts[1] if len(parts) >= 2 else "uncategorized"
        cat_writer.writerow([
            cid,
            ccode if ccode else "uncategorized",
            main_cat,
            sub_cat,
            1 if ccode else 0,
        ])

    # Build dim_products CSV buffer
    prod_buf = io.StringIO()
    prod_writer = csv.writer(prod_buf, lineterminator="\n")
    for pid, info in products.items():
        p = info["price"]
        if p < 25:
            tier = "Budget (<$25)"
        elif p < 100:
            tier = "Mid-Range ($25-$99)"
        elif p < 300:
            tier = "Upper-Mid ($100-$299)"
        else:
            tier = "Premium ($300+)"

        b = info["brand"]
        prod_writer.writerow([
            pid,
            info["category_id"],
            b if b else "unbranded",
            1 if b else 0,
            p,
            tier,
        ])

    conn = get_conn()
    cur = conn.cursor()

    ddl = """
    DROP TABLE IF EXISTS fact_events CASCADE;
    DROP TABLE IF EXISTS dim_products CASCADE;
    DROP TABLE IF EXISTS dim_categories CASCADE;

    CREATE TABLE dim_categories (
        category_id BIGINT PRIMARY KEY,
        category_code VARCHAR(255) NOT NULL,
        main_category VARCHAR(100) NOT NULL,
        sub_category VARCHAR(100) NOT NULL,
        has_taxonomy SMALLINT NOT NULL
    );

    CREATE TABLE dim_products (
        product_id BIGINT PRIMARY KEY,
        category_id BIGINT NOT NULL REFERENCES dim_categories(category_id),
        brand VARCHAR(150) NOT NULL,
        is_branded SMALLINT NOT NULL,
        catalog_price NUMERIC(10, 2) NOT NULL,
        price_tier VARCHAR(30) NOT NULL
    );

    CREATE TABLE fact_events (
        event_id BIGSERIAL PRIMARY KEY,
        event_time TIMESTAMPTZ NOT NULL,
        event_type VARCHAR(20) NOT NULL,
        product_id BIGINT NOT NULL REFERENCES dim_products(product_id),
        category_id BIGINT NOT NULL REFERENCES dim_categories(category_id),
        brand VARCHAR(150) NOT NULL,
        event_price NUMERIC(10, 2) NOT NULL,
        user_id BIGINT NOT NULL,
        user_session VARCHAR(64) NOT NULL
    );
    """
    for stmt in ddl.strip().split(";"):
        if stmt.strip():
            cur.execute(stmt)

    cat_buf.seek(0)
    cur.execute(
        "COPY dim_categories (category_id, category_code, main_category, sub_category, has_taxonomy) FROM STDIN WITH (FORMAT csv)",
        stream=cat_buf,
    )

    prod_buf.seek(0)
    cur.execute(
        "COPY dim_products (product_id, category_id, brand, is_branded, catalog_price, price_tier) FROM STDIN WITH (FORMAT csv)",
        stream=prod_buf,
    )

    events_buf.seek(0)
    cur.execute(
        "COPY fact_events (event_time, event_type, product_id, category_id, brand, event_price, user_id, user_session) FROM STDIN WITH (FORMAT csv)",
        stream=events_buf,
    )

    indexes = """
    CREATE INDEX idx_fact_events_type ON fact_events(event_type);
    CREATE INDEX idx_fact_events_user ON fact_events(user_id);
    CREATE INDEX idx_fact_events_session ON fact_events(user_session);
    CREATE INDEX idx_fact_events_time ON fact_events(event_time);
    CREATE INDEX idx_fact_events_cat ON fact_events(category_id);
    """
    for stmt in indexes.strip().split(";"):
        if stmt.strip():
            cur.execute(stmt)

    conn.commit()
    cur.close()
    conn.close()

    print("=== PHASE 2: POSTGRESQL LOAD COMPLETE ===")
    print(f"Categories Loaded : {len(categories):,}")
    print(f"Products Loaded   : {len(products):,}")
    print(f"Events Loaded     : {loaded_events:,} (Exact duplicates skipped: {skipped_dupes:,})")


if __name__ == "__main__":
    build_and_load()
