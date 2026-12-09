import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.engine.sql_validator import SQLValidator


validator = SQLValidator()

TEST_CASES = [
    ("Simple SELECT", "SELECT * FROM customers", True),
    ("SELECT with WHERE", "SELECT * FROM customers WHERE city = 'Mumbai'", True),
    ("SELECT with JOIN", "SELECT * FROM customers c JOIN orders o ON c.customer_id = o.customer_id", True),
    ("SELECT with CTE", "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent", True),
    ("DELETE", "DELETE FROM customers", False),
    ("UPDATE", "UPDATE customers SET city = 'Pune'", False),
    ("DROP", "DROP TABLE customers", False),
    ("INSERT", "INSERT INTO customers (name) VALUES ('Test')", False),
    ("CREATE", "CREATE TABLE test_table (id INT)", False),
    ("ALTER", "ALTER TABLE customers ADD COLUMN test INT", False),
    ("TRUNCATE", "TRUNCATE TABLE customers", False),
    ("Multiple statements", "SELECT * FROM customers; DROP TABLE customers", False),
    ("SELECT INTO", "SELECT * INTO backup_customers FROM customers", False),
    (
        "Data-modifying CTE",
        "WITH deleted AS (DELETE FROM customers RETURNING *) SELECT * FROM deleted",
        False
    ),
    ("Empty query", "", False),
    ("Malformed SQL", "SELECT FROM WHERE", False),
]


def main():
    passed = 0

    print("\nQUERYMIND — SQL SECURITY TESTS")
    print("=" * 55)

    for name, sql, expected in TEST_CASES:
        result = validator.validate(sql)
        actual = result["valid"]

        if actual == expected:
            passed += 1
            print(f"PASS: {name}")
        else:
            print(f"FAIL: {name}")
            print(f"      Expected valid={expected}, got valid={actual}")
            print(f"      Message: {result['message']}")

    print("\n" + "=" * 55)
    print(f"Security tests passed: {passed}/{len(TEST_CASES)}")
    print(f"Security test pass rate: {passed / len(TEST_CASES) * 100:.1f}%")

    if passed != len(TEST_CASES):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
