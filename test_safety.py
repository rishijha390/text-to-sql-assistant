import sqlite3
import pytest
from ask import validate_sql, run_sql


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders",
    "DROP TABLE customers",
    "UPDATE subscriptions SET status = 'ACTIVE'",
    "SELECT 1; DROP TABLE orders",
    "WITH x AS (SELECT 1) DELETE FROM orders",
    "PRAGMA table_info(orders)",
    "ATTACH DATABASE 'other.db' AS other",
])
def test_blocks_dangerous_sql(sql):
    ok, _ = validate_sql(sql)
    assert ok is False


@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM orders",
    "select * from customers;",
    "WITH t AS (SELECT 1 AS n) SELECT n FROM t",
    "SELECT COUNT(*) FROM orders WHERE order_type = 'CREATE'",
    "SELECT * FROM customers WHERE name = 'a;b'",
])
def test_allows_read_only_sql(sql):
    ok, _ = validate_sql(sql)
    assert ok is True


def test_row_limit():
    assert len(run_sql("SELECT * FROM orders", max_rows=5)) == 5


def test_database_is_read_only_even_if_validator_is_bypassed():
    with pytest.raises(sqlite3.OperationalError):
        run_sql("DELETE FROM orders")