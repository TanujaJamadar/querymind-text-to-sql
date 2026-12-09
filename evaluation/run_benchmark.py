import csv
import json
import statistics
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from sqlalchemy import text

import backend.app.main as app_module


ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "evaluation" / "dataset.json"
REPORT_DIR = ROOT / "evaluation" / "reports"

# Reference SQL is independent of the SQL generator.
REFERENCE_SQL = {
    "C01": ("SELECT customer_id, name, email, city FROM customers", {}),
    "C02": ("SELECT customer_id, name, email, city FROM customers WHERE city = :city", {"city": "Mumbai"}),
    "C03": ("SELECT customer_id, name, email, city FROM customers WHERE city = :city", {"city": "Pune"}),
    "C04": ("SELECT customer_id, name, email, city FROM customers WHERE city = :city", {"city": "Hyderabad"}),
    "C05": (
        """SELECT DISTINCT c.customer_id, c.name
           FROM customers c
           JOIN orders o ON c.customer_id = o.customer_id
           JOIN order_items oi ON o.order_id = oi.order_id
           JOIN products p ON oi.product_id = p.product_id
           WHERE p.product_name = :product_name""",
        {"product_name": "Laptop"},
    ),
    "P01": ("SELECT product_id, product_name, category, price FROM products", {}),
    "P02": ("SELECT product_id, product_name, category, price FROM products ORDER BY price ASC", {}),
    "P03": ("SELECT product_id, product_name, category, price FROM products ORDER BY price DESC", {}),
    "P04": ("SELECT product_id, product_name, category, price FROM products WHERE price < :price", {"price": 1000}),
    "P05": ("SELECT product_id, product_name, category, price FROM products WHERE price > :price", {"price": 1000}),
    "A01": ("SELECT COUNT(*) AS total_customers FROM customers", {}),
    "A02": ("SELECT COUNT(*) AS total_orders FROM orders", {}),
    "A03": ("SELECT AVG(price) AS average_price FROM products", {}),
    "A04": ("SELECT COUNT(*) AS total_orders FROM orders", {}),
    "A05": ("SELECT COUNT(*) AS total_customers FROM customers", {}),
    "O01": ("SELECT order_id, customer_id, order_date, status FROM orders ORDER BY order_date DESC, order_id DESC", {}),
    "O02": ("SELECT order_id, customer_id, order_date, status FROM orders ORDER BY order_date DESC, order_id DESC", {}),
    "O03": ("SELECT order_id, customer_id, order_date, status FROM orders ORDER BY order_date DESC, order_id DESC LIMIT 3", {}),
    "O04": ("SELECT order_id, customer_id, order_date, status FROM orders ORDER BY order_date DESC, order_id DESC LIMIT 5", {}),
    "O05": ("SELECT order_id, customer_id, order_date, status FROM orders ORDER BY order_date DESC, order_id DESC LIMIT 2", {}),
}


def load_dataset():
    with DATASET_PATH.open() as file:
        return json.load(file)["cases"]


def reference_rows(case_id):
    sql, params = REFERENCE_SQL[case_id]
    from backend.app.database.connection import engine

    with engine.connect() as connection:
        result = connection.execute(text(sql), params)
        return jsonable_encoder([dict(row._mapping) for row in result.fetchall()])


def rows_match(actual, expected, preserve_order=False):
    actual_values = [json.dumps(row, sort_keys=True, default=str) for row in actual]
    expected_values = [json.dumps(row, sort_keys=True, default=str) for row in expected]

    if not preserve_order:
        actual_values.sort()
        expected_values.sort()

    return actual_values == expected_values


def check_analysis(analysis, case):
    checks = {
        "expected_target": "target_entity",
        "expected_action": "action",
        "expected_product": "product",
        "expected_city": "city",
        "expected_aggregation": "aggregation",
        "expected_sort_by": "sort_by",
        "expected_sort_direction": "sort_direction",
        "expected_price_operator": "price_operator",
        "expected_limit": "limit",
    }

    for expected_key, actual_key in checks.items():
        if expected_key in case:
            expected = case[expected_key]
            actual = analysis.get(actual_key)

            if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
                if abs(expected - actual) > 0.0001:
                    return False, f"{actual_key}: expected {expected}, got {actual}"

            elif expected != actual:
                return False, f"{actual_key}: expected {expected}, got {actual}"

    if "expected_price_value" in case:
        actual = analysis.get("price_value")
        expected = case["expected_price_value"]
        if actual is None or abs(float(actual) - float(expected)) > 0.0001:
            return False, f"price_value: expected {expected}, got {actual}"

    return True, "Analysis fields matched"


def check_execution(response, case):
    if response.status_code != 200:
        return False, f"HTTP {response.status_code}: {response.text}"

    body = response.json()
    execution = body.get("execution")

    if not execution:
        return False, "No SQL execution returned"

    if not execution.get("validation", {}).get("valid"):
        return False, "Generated SQL failed validation"

    if case["id"] not in REFERENCE_SQL:
        return False, "No reference query defined"

    expected = reference_rows(case["id"])
    actual = execution.get("results", [])

    preserve_order = case["id"] in {
        "P02", "P03", "O01", "O02", "O03", "O04", "O05"
    }

    if not rows_match(actual, expected, preserve_order):
        return False, (
            f"Result mismatch: actual rows={len(actual)}, "
            f"expected rows={len(expected)}"
        )

    return True, f"Results matched ({len(actual)} rows)"


def run_case(client, case):
    case_id = case["id"]
    mode = case["mode"]

    started = time.perf_counter()

    try:
        if mode == "execute":
            response = client.post(
                "/query",
                json={"question": case["question"]}
            )

            if response.status_code != 200:
                passed = False
                detail = f"HTTP {response.status_code}: {response.text}"
            else:
                body = response.json()
                analysis_ok, analysis_detail = check_analysis(
                    body.get("analysis", {}), case
                )
                execution_ok, execution_detail = check_execution(response, case)

                passed = analysis_ok and execution_ok
                detail = f"{analysis_detail}; {execution_detail}"

        elif mode == "clarify":
            response = client.post(
                "/query",
                json={"question": case["question"]}
            )

            if response.status_code != 200:
                passed = False
                detail = f"HTTP {response.status_code}: {response.text}"
            else:
                body = response.json()
                questions = body.get("clarification", {}).get("questions", [])
                actual_types = [item.get("type") for item in questions]
                expected_type = case["expected_clarification"]

                passed = expected_type in actual_types
                detail = (
                    f"Expected clarification={expected_type}; "
                    f"actual={actual_types}"
                )

        elif mode == "follow_up":
            # Establish a real ranking conversation.
            start = client.post(
                "/query",
                json={"question": "Show me the top products"}
            )

            if start.status_code != 200:
                passed = False
                detail = f"Could not start ranking conversation: {start.text}"
            else:
                session_id = start.json()["session_id"]

                answer = client.post(
                    f"/conversation/{session_id}/answer",
                    json={"answer": "Total spending"}
                )

                if answer.status_code != 200 or answer.json().get("status") != "ready":
                    passed = False
                    detail = f"Ranking clarification failed: {answer.text}"
                else:
                    follow = client.post(
                        f"/conversation/{session_id}/follow-up",
                        json={"question": case["question"]}
                    )

                    if follow.status_code != 200:
                        passed = False
                        detail = f"Follow-up HTTP {follow.status_code}: {follow.text}"
                    else:
                        body = follow.json()
                        execution = body.get("execution", {})
                        valid = execution.get("validation", {}).get("valid", False)

                        expected_analysis = body.get("analysis", {})
                        expected_change = case["change"]
                        expected_value = case["value"]

                        change_ok = expected_analysis.get({
                            "category": "category",
                            "limit": "limit",
                            "ranking_metric": "ranking_metric"
                        }[expected_change]) == expected_value

                        expected_sql, expected_params = {
                            "F01": (
                                """SELECT products.product_id, products.product_name,
products.category,
SUM(order_items.quantity * order_items.unit_price) AS total_spending
FROM products
JOIN order_items ON products.product_id = order_items.product_id
WHERE products.category = :category
GROUP BY products.product_id, products.product_name, products.category
ORDER BY total_spending DESC, products.product_id ASC""",
                                {"category": "Electronics"},
                            ),
                            "F02": (
                                """SELECT products.product_id, products.product_name,
products.category,
SUM(order_items.quantity * order_items.unit_price) AS total_spending
FROM products
JOIN order_items ON products.product_id = order_items.product_id
WHERE products.category = :category
GROUP BY products.product_id, products.product_name, products.category
ORDER BY total_spending DESC, products.product_id ASC""",
                                {"category": "Furniture"},
                            ),
                            "F03": (
                                """SELECT products.product_id, products.product_name,
products.category,
SUM(order_items.quantity * order_items.unit_price) AS total_spending
FROM products
JOIN order_items ON products.product_id = order_items.product_id
GROUP BY products.product_id, products.product_name, products.category
ORDER BY total_spending DESC, products.product_id ASC
LIMIT :limit""",
                                {"limit": 3},
                            ),
                            "F04": (
                                """SELECT products.product_id, products.product_name,
products.category,
COUNT(DISTINCT order_items.order_id) AS number_of_orders
FROM products
JOIN order_items ON products.product_id = order_items.product_id
GROUP BY products.product_id, products.product_name, products.category
ORDER BY number_of_orders DESC, products.product_id ASC""",
                                {},
                            ),
                            "F05": (
                                """SELECT products.product_id, products.product_name,
products.category,
SUM(order_items.quantity * order_items.unit_price) AS total_spending
FROM products
JOIN order_items ON products.product_id = order_items.product_id
GROUP BY products.product_id, products.product_name, products.category
ORDER BY total_spending DESC, products.product_id ASC""",
                                {},
                            ),
                        }[case_id]

                        from backend.app.database.connection import engine

                        with engine.connect() as connection:
                            reference = connection.execute(
                                text(expected_sql), expected_params
                            )
                            expected_rows = jsonable_encoder([
                                dict(row._mapping)
                                for row in reference.fetchall()
                            ])

                        actual_rows = execution.get("results", [])
                        result_ok = rows_match(actual_rows, expected_rows)

                        passed = valid and change_ok and result_ok
                        detail = (
                            f"SQL valid={valid}; change matched={change_ok}; "
                            f"result matched={result_ok}"
                        )

        elif mode == "unsupported":
            response = client.post(
                "/query",
                json={"question": case["question"]}
            )

            passed = response.status_code >= 400
            detail = (
                "Unsupported query rejected"
                if passed
                else f"Expected rejection, got HTTP {response.status_code}"
            )

        else:
            passed = False
            detail = f"Unknown benchmark mode: {mode}"

    except Exception as error:
        passed = False
        detail = f"{type(error).__name__}: {error}"

    elapsed_ms = (time.perf_counter() - started) * 1000

    return {
        "id": case_id,
        "category": case["category"],
        "mode": mode,
        "question": case["question"],
        "passed": passed,
        "latency_ms": round(elapsed_ms, 2),
        "detail": detail,
    }


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    cases = load_dataset()

    # Explicitly use the deterministic fallback: no Gemini API calls.
    app_module.gemini_service = None

    results = []

    print("\nQUERYMIND — DETERMINISTIC BENCHMARK")
    print("=" * 55)

    with TestClient(app_module.app) as client:
        for case in cases:
            result = run_case(client, case)
            results.append(result)

            label = "PASS" if result["passed"] else "FAIL"
            print(
                f"{label}: {result['id']} [{result['category']}] "
                f"{result['latency_ms']} ms"
            )
            if not result["passed"]:
                print("   ", result["detail"])

    passed = sum(item["passed"] for item in results)
    latencies = [item["latency_ms"] for item in results]

    category_results = defaultdict(lambda: {"passed": 0, "total": 0})

    for item in results:
        group = category_results[item["category"]]
        group["total"] += 1
        group["passed"] += int(item["passed"])

    execution_cases = [r for r in results if r["mode"] == "execute"]
    clarification_cases = [r for r in results if r["mode"] == "clarify"]
    follow_up_cases = [r for r in results if r["mode"] == "follow_up"]
    unsupported_cases = [r for r in results if r["mode"] == "unsupported"]

    def rate(items):
        if not items:
            return None
        return round(
            sum(item["passed"] for item in items) / len(items) * 100, 2
        )

    report = {
        "benchmark": "QueryMind 40-question benchmark",
        "model_mode": "deterministic_fallback",
        "gemini_api_calls": 0,
        "timestamp": datetime.now().astimezone().isoformat(),
        "metrics": {
            "total_questions": len(results),
            "passed": passed,
            "failed": len(results) - passed,
            "overall_pass_rate_percent": rate(results),
            "execution_result_accuracy_percent": rate(execution_cases),
            "clarification_accuracy_percent": rate(clarification_cases),
            "follow_up_resolution_accuracy_percent": rate(follow_up_cases),
            "unsupported_rejection_accuracy_percent": rate(unsupported_cases),
            "mean_latency_ms": round(statistics.mean(latencies), 2) if latencies else None,
            "median_latency_ms": round(statistics.median(latencies), 2) if latencies else None,
        },
        "categories": dict(category_results),
        "results": results,
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = REPORT_DIR / f"benchmark_{timestamp}.json"
    csv_path = REPORT_DIR / f"benchmark_{timestamp}.csv"

    json_path.write_text(json.dumps(report, indent=2))

    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id", "category", "mode", "question",
                "passed", "latency_ms", "detail"
            ],
        )
        writer.writeheader()
        writer.writerows(results)

    print("\n" + "=" * 55)
    print("BENCHMARK SUMMARY")
    print("=" * 55)
    print(f"Total questions:             {len(results)}")
    print(f"Passed:                      {passed}")
    print(f"Failed:                      {len(results) - passed}")
    print(f"Overall pass rate:           {rate(results)}%")
    print(f"Execution result accuracy:   {rate(execution_cases)}%")
    print(f"Clarification accuracy:      {rate(clarification_cases)}%")
    print(f"Follow-up resolution:        {rate(follow_up_cases)}%")
    print(f"Unsupported rejection:       {rate(unsupported_cases)}%")
    print(f"Mean latency:                {report['metrics']['mean_latency_ms']} ms")
    print(f"Median latency:              {report['metrics']['median_latency_ms']} ms")
    print(f"\nJSON report: {json_path}")
    print(f"CSV report:  {csv_path}")

    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
