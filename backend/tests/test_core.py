from backend.app.services.schema_service import SchemaService
from backend.app.engine.sql_generator import SQLGenerator
from backend.app.engine.sql_executor import SQLExecutor
from backend.app.engine.sql_validator import SQLValidator

schema = SchemaService()
generator = SQLGenerator(schema)
executor = SQLExecutor()
validator = SQLValidator()

tests = [
    (
        "Count customers",
        {
            "intent": "retrieve", "target_entity": "customers",
            "aggregation": "COUNT", "action": None
        },
        "total_customers"
    ),
    (
        "Count orders",
        {
            "intent": "retrieve", "target_entity": "orders",
            "aggregation": "COUNT", "action": None
        },
        "total_orders"
    ),
    (
        "Average product price",
        {
            "intent": "aggregate", "target_entity": "products",
            "aggregation": "AVG", "action": None
        },
        "average_price"
    ),
    (
        "Cheapest products",
        {
            "intent": "retrieve", "target_entity": "products",
            "aggregation": None, "action": None,
            "sort_by": "price", "sort_direction": "ASC",
            "price_operator": None, "price_value": None, "limit": None
        },
        "price"
    ),
]

passed = 0

for name, analysis, expected in tests:
    try:
        query = generator.generate(analysis)
        validation = validator.validate(query["sql"])
        result = executor.execute(query)

        assert validation["valid"], validation
        assert result["row_count"] > 0, result
        assert expected in query["sql"], query["sql"]

        print(f"PASS: {name}")
        passed += 1

    except Exception as error:
        print(f"FAIL: {name} — {error}")

print(f"\nCORE TESTS: {passed}/{len(tests)} PASSED")

if passed != len(tests):
    raise SystemExit(1)
