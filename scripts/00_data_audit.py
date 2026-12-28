import csv
from collections import Counter

RAW_PATH = "data/raw/events.csv"


def run_audit() -> None:
    total_rows = 0
    event_types = Counter()
    null_counts = Counter()
    users = set()
    sessions = set()
    products = set()
    category_ids = set()
    coded_category_ids = set()
    zero_or_neg_prices = 0
    min_ts, max_ts = None, None
    seen_exact = set()
    exact_dupes = 0

    with open(RAW_PATH, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_rows += 1
            ts = row["event_time"].strip()
            etype = row["event_type"].strip()
            pid = row["product_id"].strip()
            cid = row["category_id"].strip()
            ccode = row["category_code"].strip()
            brand = row["brand"].strip()
            price_str = row["price"].strip()
            uid = row["user_id"].strip()
            sess = row["user_session"].strip()

            if min_ts is None or ts < min_ts:
                min_ts = ts
            if max_ts is None or ts > max_ts:
                max_ts = ts

            event_types[etype] += 1
            if not cid:
                null_counts["category_id"] += 1
            else:
                category_ids.add(cid)
                if ccode:
                    coded_category_ids.add(cid)

            if not ccode:
                null_counts["category_code"] += 1
            if not brand:
                null_counts["brand"] += 1
            if not sess:
                null_counts["user_session"] += 1
            else:
                sessions.add(sess)

            users.add(uid)
            products.add(pid)

            try:
                price_val = float(price_str)
                if price_val <= 0:
                    zero_or_neg_prices += 1
            except ValueError:
                null_counts["invalid_price"] += 1

            sig = (ts, etype, pid, uid, sess)
            if sig in seen_exact:
                exact_dupes += 1
            else:
                seen_exact.add(sig)

    print("=== PHASE 1: RAW DATA QUALITY AUDIT ===")
    print(f"Total Events          : {total_rows:,}")
    print(f"Date Range (UTC)      : {min_ts} -> {max_ts}")
    print(f"Unique Users          : {len(users):,}")
    print(f"Unique Sessions       : {len(sessions):,}")
    print(f"Unique Products       : {len(products):,}")
    print(f"Unique Category IDs   : {len(category_ids):,} (with category_code: {len(coded_category_ids):,})")
    print(f"Exact Duplicate Rows  : {exact_dupes:,}")
    print(f"Zero/Negative Prices  : {zero_or_neg_prices:,}")
    print("\nEvent Type Breakdown:")
    for k, v in event_types.most_common():
        print(f"  - {k:<10}: {v:,} ({v / total_rows * 100:.2f}%)")
    print("\nMissing / Blank Field Counts:")
    for k, v in null_counts.most_common():
        print(f"  - {k:<15}: {v:,} ({v / total_rows * 100:.2f}%)")


if __name__ == "__main__":
    run_audit()
