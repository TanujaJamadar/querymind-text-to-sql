import re

from sqlalchemy import text
from backend.app.database.connection import engine


class QueryAnalyzer:

    def __init__(self):
        """
        Load available product names from PostgreSQL.
        """

        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT product_name FROM products")
            )

            self.products = [
                row[0] for row in result.fetchall()
            ]

    def normalize(self, value):
        """
        Normalize words and handle simple plural forms.
        """

        words = re.findall(r"[a-z0-9]+", value.lower())

        normalized_words = []

        for word in words:
            if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
                word = word[:-1]

            normalized_words.append(word)

        return " ".join(normalized_words)

    def analyze(self, question):

        question = question.lower().strip()

        # Detect intent
        if any(word in question for word in ["how many", "count", "number of"]):
            intent = "count"

        elif any(word in question for word in ["total", "sum"]):
            intent = "aggregate"

        elif any(word in question for word in ["show", "list", "find", "display", "get"]):
            intent = "retrieve"

        else:
            intent = "unknown"

        # Detect target entity
        target_entity = None

        entities = {
            "customers": ["customer", "customers"],
            "products": ["product", "products"],
            "orders": ["order", "orders"],
            "payments": ["payment", "payments"]
        }

        normalized_question = self.normalize(question)

        for entity, keywords in entities.items():
            if any(
                self.normalize(keyword) in normalized_question.split()
                for keyword in keywords
            ):
                target_entity = entity
                break

        # Detect purchase action
        if "purchased" in question or "bought" in question:
            action = "purchase"
        else:
            action = None

        # Dynamically identify products from the database
        matched_product = None

        for product in self.products:

            normalized_product = self.normalize(product)

            if normalized_product in normalized_question:
                matched_product = product
                break

        return {
            "original_question": question,
            "intent": intent,
            "target_entity": target_entity,
            "action": action,
            "product": matched_product
        }
