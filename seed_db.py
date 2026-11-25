import sqlite3, random
from datetime import date, timedelta

random.seed(42)

conn = sqlite3.connect("data/subscriptions.db")
cur = conn.cursor()

cur.executescript("""
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS subscriptions;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT,
    segment TEXT              -- 'SMB' or 'ENTERPRISE'
);
CREATE TABLE subscriptions (
    subscription_id INTEGER PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    plan TEXT,                -- 'BASIC', 'PRO', 'ENTERPRISE'
    status TEXT,              -- 'ACTIVE' or 'CLOSED'
    start_date TEXT,          -- 'YYYY-MM-DD'
    monthly_amount REAL
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    subscription_id INTEGER REFERENCES subscriptions(subscription_id),
    order_type TEXT,          -- 'CREATE', 'AMEND', 'RENEWAL', 'CLOSE'
    order_date TEXT,          -- 'YYYY-MM-DD'
    amount REAL,
    sync_status TEXT          -- 'SUCCESS' or 'FAILED'
);
""")

cities = ["Gurugram", "Delhi", "Mumbai", "Pune", "Bengaluru"]
plans = {"BASIC": 999, "PRO": 2999, "ENTERPRISE": 9999}

for c in range(1, 51):
    cur.execute("INSERT INTO customers VALUES (?, ?, ?, ?)",
                (c, f"Customer {c}", random.choice(cities),
                 random.choice(["SMB", "ENTERPRISE"])))


order_id = 1
for s in range(1, 81):
    plan = random.choice(list(plans))
    status = random.choice(["ACTIVE", "ACTIVE", "ACTIVE", "CLOSED"])
    start = date(2025, 1, 1) + timedelta(days=random.randint(0, 600))
    cur.execute("INSERT INTO subscriptions VALUES (?, ?, ?, ?, ?, ?)",
                (s, random.randint(1, 50), plan, status,
                 start.isoformat(), plans[plan]))

    order_types = ["CREATE"] + random.choices(["AMEND", "RENEWAL"], k=random.randint(0, 3))
    if status == "CLOSED":
        order_types.append("CLOSE")

    for kind in order_types:
        order_date = start + timedelta(days=random.randint(0, 300))
        sync = random.choice(["SUCCESS"] * 9 + ["FAILED"])  # ~10% failures
        cur.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
                    (order_id, s, kind, order_date.isoformat(), plans[plan], sync))
        order_id += 1


conn.commit()
for table in ["customers", "subscriptions", "orders"]:
    count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(table, count)
conn.close()