class SQLGenerator:

    def __init__(self, schema_service):
        self.schema_service = schema_service

    def generate(self, analysis):
        """
        Generate SQL from structured query analysis.

        Returns SQL and parameter values separately.
        """

        intent = analysis["intent"]
        target = analysis["target_entity"]
        action = analysis["action"]
        product = analysis["product"]

        # Case 1: Find customers who purchased a product
        if target == "customers" and action == "purchase":

            if not product:
                raise ValueError(
                    "A product must be specified before generating SQL."
                )

            start_table = "customers"
            end_table = "products"

            path = self.schema_service.get_join_path(
                start_table,
                end_table
            )

            if path is None:
                raise ValueError(
                    "No relationship path exists between customers and products."
                )

            sql = """
SELECT DISTINCT customers.customer_id, customers.name
FROM customers
"""

            # Build JOIN clauses from the discovered schema relationships
            for step in path:

                relationship = step["relationship"]
                conditions = []

                for source_col, target_col in zip(
                    relationship["from_columns"],
                    relationship["to_columns"]
                ):
                    conditions.append(
                        f"{relationship['from_table']}.{source_col} = "
                        f"{relationship['to_table']}.{target_col}"
                    )

                join_condition = " AND ".join(conditions)

                sql += (
                    f"JOIN {step['next_table']} "
                    f"ON {join_condition}\n"
                )

            sql += """
WHERE products.product_name = :product_name
"""

            return {
                "sql": sql.strip(),
                "parameters": {
                    "product_name": product
                }
            }

        # Case 2: List all products
        if target == "products" and intent == "retrieve":

            return {
                "sql": """
SELECT product_id, product_name, category, price
FROM products
""".strip(),
                "parameters": {}
            }

        # Case 3: Count all orders
        if target == "orders" and intent == "count":

            return {
                "sql": """
SELECT COUNT(*) AS total_orders
FROM orders
""".strip(),
                "parameters": {}
            }

        raise ValueError(
            "This query pattern is not supported by the current SQL generator."
        )
