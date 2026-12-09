class SQLGenerator:

    def __init__(self, schema_service):
        self.schema_service = schema_service

    def generate(self, analysis):

        intent = analysis["intent"]
        target = analysis["target_entity"]
        action = analysis["action"]

        parameters = {}

        # 1. Customers who purchased a particular product
        if target == "customers" and action == "purchase":

            product = analysis["product"]

            if not product:
                raise ValueError(
                    "A product must be specified before generating SQL."
                )

            path = self.schema_service.get_join_path(
                "customers", "products"
            )

            if path is None:
                raise ValueError("No relationship path found.")

            sql = """
SELECT DISTINCT customers.customer_id, customers.name
FROM customers
"""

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

                sql += (
                    f"JOIN {step['next_table']} "
                    f"ON {' AND '.join(conditions)}\n"
                )

            sql += """
WHERE products.product_name = :product_name
"""

            parameters["product_name"] = product

            return {
                "sql": sql.strip(),
                "parameters": parameters
            }

        # 3. Count customers or orders
        if (
            target in ["customers", "orders"]
            and (intent == "count" or analysis.get("aggregation") == "COUNT")
        ):

            return {
                "sql": f"""
SELECT COUNT(*) AS total_{target}
FROM {target}
""".strip(),
                "parameters": {}
            }

        # List all orders, optionally limited to the latest N orders.
        if target == "orders" and intent == "retrieve":

            sql = """
SELECT
    order_id,
    customer_id,
    order_date,
    status
FROM orders
ORDER BY order_date DESC, order_id DESC
"""

            limit = analysis.get("limit")

            if limit is not None:
                if not isinstance(limit, int) or not 1 <= limit <= 100:
                    raise ValueError("Limit must be between 1 and 100.")

                sql += "\nLIMIT :limit"
                parameters["limit"] = limit

            return {
                "sql": sql.strip(),
                "parameters": parameters
            }

        # 2. Customers filtered by city
        if target == "customers" and intent == "retrieve":

            sql = """
SELECT customer_id, name, email, city
FROM customers
"""

            if analysis["city"]:
                sql += "\nWHERE city = :city"
                parameters["city"] = analysis["city"]

            return {
                "sql": sql.strip(),
                "parameters": parameters
            }

        # 4. Average product price
        if target == "products" and analysis["aggregation"] == "AVG":

            return {
                "sql": """
SELECT AVG(price) AS average_price
FROM products
""".strip(),
                "parameters": {}
            }

        # 5. Rank products using the clarified ranking metric
        if (
            target == "products"
            and analysis.get("ranking_metric") in [
                "total_spending",
                "number_of_orders"
            ]
        ):

            ranking_metric = analysis["ranking_metric"]

            ranking_queries = {
                "total_spending": """
SELECT
    products.product_id,
    products.product_name,
    products.category,
    SUM(order_items.quantity * order_items.unit_price) AS total_spending
FROM products
JOIN order_items
    ON products.product_id = order_items.product_id
GROUP BY
    products.product_id,
    products.product_name,
    products.category
ORDER BY total_spending DESC, products.product_id ASC
""",
                "number_of_orders": """
SELECT
    products.product_id,
    products.product_name,
    products.category,
    COUNT(DISTINCT order_items.order_id) AS number_of_orders
FROM products
JOIN order_items
    ON products.product_id = order_items.product_id
GROUP BY
    products.product_id,
    products.product_name,
    products.category
ORDER BY number_of_orders DESC, products.product_id ASC
"""
            }

            if ranking_metric not in ranking_queries:
                raise ValueError("Unsupported product ranking metric.")

            sql = ranking_queries[ranking_metric].strip()

            # Apply an optional product category filter.
            category = analysis.get("category")

            if category:
                group_by_index = sql.find("GROUP BY")

                if group_by_index == -1:
                    raise ValueError(
                        "Could not safely apply the product category filter."
                    )

                sql = (
                    sql[:group_by_index]
                    + "WHERE products.category = :category\n"
                    + sql[group_by_index:]
                )

                parameters["category"] = category

            limit = analysis.get("limit")

            if limit is not None:
                if not isinstance(limit, int) or not 1 <= limit <= 100:
                    raise ValueError("Limit must be between 1 and 100.")

                sql += "\nLIMIT :limit"
                parameters["limit"] = limit

            return {
                "sql": sql,
                "parameters": parameters
            }

        # 6. List and filter products
        if target == "products" and intent == "retrieve":

            sql = """
SELECT product_id, product_name, category, price
FROM products
"""

            price_operator = analysis["price_operator"]
            price_value = analysis["price_value"]

            # Only allow predefined SQL comparison operators
            allowed_operators = {"<", ">", "<=", ">="}

            if price_operator is not None:

                if price_operator not in allowed_operators:
                    raise ValueError("Unsupported price operator.")

                if price_value is None:
                    raise ValueError("Price value is missing.")

                sql += f"\nWHERE price {price_operator} :price"
                parameters["price"] = price_value

            # Sorting
            sort_by = analysis["sort_by"]
            sort_direction = analysis["sort_direction"]

            if sort_by is not None:

                allowed_columns = {
                    "price": "price"
                }

                allowed_directions = {"ASC", "DESC"}

                if sort_by not in allowed_columns:
                    raise ValueError("Unsupported sorting column.")

                if sort_direction not in allowed_directions:
                    raise ValueError("Unsupported sorting direction.")

                sql += (
                    f"\nORDER BY {allowed_columns[sort_by]} "
                    f"{sort_direction}"
                )

            # Limit results
            limit = analysis["limit"]

            if limit is not None:

                if not isinstance(limit, int) or not 1 <= limit <= 100:
                    raise ValueError("Limit must be between 1 and 100.")

                sql += "\nLIMIT :limit"
                parameters["limit"] = limit

            return {
                "sql": sql.strip(),
                "parameters": parameters
            }

        raise ValueError(
            "This query pattern is not supported by the current SQL generator."
        )
