import re

from sqlalchemy import text

from backend.app.database.connection import engine


class QueryAnalyzer:

    def __init__(self):
        """
        Load database values used for entity recognition.
        """

        with engine.connect() as connection:

            products = connection.execute(
                text("SELECT product_name FROM products")
            )

            self.products = [
                row[0] for row in products.fetchall()
            ]

            cities = connection.execute(
                text("""
                    SELECT DISTINCT city
                    FROM customers
                    WHERE city IS NOT NULL
                """)
            )

            self.cities = [
                row[0] for row in cities.fetchall()
            ]

            # Load product categories dynamically
            categories = connection.execute(
                text("""
                    SELECT DISTINCT category
                    FROM products
                    WHERE category IS NOT NULL
                """)
            )

            self.categories = [
                row[0] for row in categories.fetchall()
            ]

    def normalize(self, value):
        words = re.findall(r"[a-z0-9]+", value.lower())

        normalized = []

        for word in words:
            if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
                word = word[:-1]

            normalized.append(word)

        return " ".join(normalized)

    def analyze(self, question):

        question = question.lower().strip()

        # 1. Detect intent
        if any(word in question for word in [
            "how many", "count", "number of"
        ]):
            intent = "count"

        elif any(word in question for word in [
            "average", "avg"
        ]):
            intent = "aggregate"
            aggregation = "AVG"

        elif any(word in question for word in [
            "total", "sum"
        ]):
            intent = "aggregate"
            aggregation = "SUM"

        else:
            intent = "retrieve"
            aggregation = None

        if intent == "count":
            aggregation = "COUNT"

        elif intent != "aggregate":
            aggregation = None

        # 2. Detect target entity
        target_entity = None

        entities = {
            "customers": ["customer", "customers"],
            "products": ["product", "products"],
            "orders": ["order", "orders"],
            "payments": ["payment", "payments"]
        }

        normalized_question = self.normalize(question)
        question_words = normalized_question.split()

        for entity, keywords in entities.items():
            if any(
                self.normalize(keyword) in question_words
                for keyword in keywords
            ):
                target_entity = entity
                break

        # 3. Detect purchase action
        if any(word in question_words for word in [
            "purchased", "bought", "purchase", "buy"
        ]):
            action = "purchase"
        else:
            action = None

        # 4. Identify products dynamically
        matched_product = None

        for product in self.products:

            normalized_product = self.normalize(product)

            if normalized_product in normalized_question:
                matched_product = product
                break

        # 5. Identify customer city dynamically
        matched_city = None

        for city in self.cities:

            if self.normalize(city) in normalized_question:
                matched_city = city
                break

        # 6. Identify product category dynamically
        matched_category = None

        for category in self.categories:
            normalized_category = self.normalize(category)

            if normalized_category in normalized_question:
                matched_category = category
                break

        # 6. Detect numeric price filters
        price_operator = None
        price_value = None

        price_patterns = [
            (r"(?:below|under|less than|cheaper than)\s+(\d+(?:\.\d+)?)", "<"),
            (r"(?:above|over|greater than|more than)\s+(\d+(?:\.\d+)?)", ">"),
            (r"(?:at most|up to)\s+(\d+(?:\.\d+)?)", "<="),
            (r"(?:at least)\s+(\d+(?:\.\d+)?)", ">=")
        ]

        for pattern, operator in price_patterns:

            match = re.search(pattern, question)

            if match:
                price_operator = operator
                price_value = float(match.group(1))
                break

        # 7. Detect sorting preference
        sort_by = None
        sort_direction = None

        if any(term in question for term in [
            "most expensive", "highest price", "costliest"
        ]):
            sort_by = "price"
            sort_direction = "DESC"

        elif any(term in question for term in [
            "cheapest", "lowest price", "least expensive"
        ]):
            sort_by = "price"
            sort_direction = "ASC"

        # 8. Detect result limit
        limit = None

        limit_match = re.search(
            r"\b(?:top|first|latest)\s+(\d+)\b",
            question
        )

        if limit_match:
            limit = int(limit_match.group(1))

        return {
            "original_question": question,
            "intent": intent,
            "target_entity": target_entity,
            "action": action,
            "product": matched_product,
            "city": matched_city,
            "category": matched_category,
            "price_operator": price_operator,
            "price_value": price_value,
            "sort_by": sort_by,
            "sort_direction": sort_direction,
            "limit": limit,
            "aggregation": aggregation
        }
