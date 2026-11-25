import sqlite3
conn = sqlite3.connect("data/subscriptions.db")

queries = {
    "Failed orders": "SELECT COUNT(*) FROM orders WHERE sync_status = 'FAILED'",
    "Orders by type": "SELECT order_type, COUNT(*) FROM orders GROUP BY order_type",
    "Active subscriptions": "SELECT COUNT(*) FROM subscriptions WHERE status = 'ACTIVE'",
    "Customers per city": "SELECT city, COUNT(*) FROM customers GROUP BY city",
}

for name, sql in queries.items():
    print(name, "->", conn.execute(sql).fetchall())
conn.close()