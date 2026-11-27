import sqlite3
conn = sqlite3.connect("data/subscriptions.db")

queries = {
    "Failed orders": "SELECT COUNT(*) FROM orders WHERE sync_status = 'FAILED'",
    "Orders by type": "SELECT order_type, COUNT(*) FROM orders GROUP BY order_type",
    "Active subscriptions": "SELECT COUNT(*) FROM subscriptions WHERE status = 'ACTIVE'",
    "Customers per city": "SELECT city, COUNT(*) FROM customers GROUP BY city",
        "Failed orders per city": """
        SELECT c.city, COUNT(*) FROM orders o
        JOIN subscriptions s ON o.subscription_id = s.subscription_id
        JOIN customers c ON s.customer_id = c.customer_id
        WHERE o.sync_status = 'FAILED'
        GROUP BY c.city ORDER BY 2 DESC""",
    "Active ENTERPRISE plans": "SELECT COUNT(*) FROM subscriptions WHERE plan = 'ENTERPRISE' AND status = 'ACTIVE'",
    "All orders in March 2026": "SELECT sync_status, COUNT(*) FROM orders WHERE order_date LIKE '2026-03-%' GROUP BY sync_status",
}

for name, sql in queries.items():
    print(name, "->", conn.execute(sql).fetchall())
conn.close()