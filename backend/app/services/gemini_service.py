import json
import os
import re

from google import genai


class GeminiService:
    """Uses Gemini to interpret natural-language questions for QueryMind."""

    MODEL = "gemini-3.5-flash-lite"

    ALLOWED_FIELDS = {
        "intent": {"retrieve", "count", "aggregate"},
        "target_entity": {"customers", "products", "orders", "payments"},
        "action": {"purchase", "rank", None},
        "price_operator": {"<", ">", "<=", ">=", None},
        "sort_by": {"price", None},
        "sort_direction": {"ASC", "DESC", None},
        "aggregation": {"COUNT", "SUM", "AVG", None},
        "ranking_metric": {
            "total_spending",
            "number_of_orders",
            None,
        },
        "clarification_reason": {
            "undefined_ranking",
            "undefined_sales_metric",
            "missing_product",
            None,
        },
    }

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured.")

        self.client = genai.Client(api_key=api_key)

    def _build_prompt(self, question, schema, known_values):
        return f"""
You are the natural-language interpretation engine for QueryMind,
a conversational Text-to-SQL application.

Your task is to interpret the user's question and return JSON only.
Do not generate SQL.

DATABASE SCHEMA:
{json.dumps(schema, indent=2, default=str)}

KNOWN DATABASE VALUES:
{json.dumps(known_values, indent=2, default=str)}

CURRENTLY SUPPORTED OPERATIONS:
1. Retrieve customers, optionally filtered by city.
2. Find customers who purchased a specified product.
3. Count customers or orders.
4. Calculate average product price.
5. Rank products by total spending or number of orders.
6. List products, optionally filtered by price, sorted by price,
   or filtered by category when using product ranking.

IMPORTANT RULES:
- Never invent tables, columns, products, cities, or categories.
- Use exact product, city, and category names from KNOWN DATABASE VALUES.
- Use null when a value cannot be identified confidently.
- "Performing well", "best products", and "top products" are
  ambiguous ranking requests unless a metric is specified.
- For ambiguous product rankings, set clarification_reason to
  "undefined_ranking" and ranking_metric to null.
- Use "total_spending" for rankings explicitly based on money spent.
- Use "number_of_orders" for rankings explicitly based on order count.
- Do not assume that revenue, profit, popularity, and spending
  mean the same thing.
- Do not claim that an unsupported operation is supported.
- Product ranking MUST use intent "retrieve", never "rank".
  Put the ranking operation in ranking_metric.
- For "top N products by total spending", use:
  intent="retrieve", ranking_metric="total_spending".
- For "top N products by number of orders", use:
  intent="retrieve", ranking_metric="number_of_orders".
- For customers who purchased, bought, or buy a product,
  action MUST be "purchase".
- Never leave action null when the question explicitly describes
  customers purchasing or buying a product.
- Only set limit when the user explicitly specifies a number.
  Never invent a default limit.
- The limit must be an integer between 1 and 100, or null.
- price_value must be a number or null.
- Return exactly one JSON object, without Markdown fences.

REQUIRED JSON STRUCTURE:
{{
  "intent": "retrieve",
  "target_entity": "products",
  "action": null,
  "product": null,
  "city": null,
  "category": null,
  "price_operator": null,
  "price_value": null,
  "sort_by": null,
  "sort_direction": null,
  "limit": null,
  "aggregation": null,
  "ranking_metric": null,
  "clarification_reason": null
}}

USER QUESTION:
{question}
"""

    def _parse_response(self, response_text):
        cleaned = response_text.strip()

        # Handle accidental Markdown code fences.
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError as error:
            raise ValueError("Gemini returned invalid JSON.") from error

        if not isinstance(result, dict):
            raise ValueError("Gemini response must be a JSON object.")

        return result

    def _validate(self, result, known_values):
        # Normalize aggregation values returned by Gemini.
        # For example, "count" becomes "COUNT".
        if isinstance(result.get("aggregation"), str):
            result["aggregation"] = result["aggregation"].upper()

        # Normalize sort direction for consistent SQL generation.
        if isinstance(result.get("sort_direction"), str):
            result["sort_direction"] = result["sort_direction"].upper()

        # The SQL generator represents product ranking as retrieve
        # plus a separate ranking_metric field.
        if (
            result.get("intent") == "rank"
            and result.get("target_entity") == "products"
            and result.get("ranking_metric") in {
                "total_spending",
                "number_of_orders",
            }
        ):
            result["intent"] = "retrieve"

        validated = {}

        for field, allowed_values in self.ALLOWED_FIELDS.items():
            value = result.get(field)

            if value not in allowed_values:
                raise ValueError(
                    f"Gemini returned an unsupported value for {field}."
                )

            validated[field] = value

        for field in ("product", "city", "category"):
            value = result.get(field)

            if value is None:
                validated[field] = None
                continue

            value_keys = {
                "product": "products",
                "city": "cities",
                "category": "categories",
            }
            allowed = known_values.get(value_keys[field], [])

            match = next(
                (
                    item for item in allowed
                    if item.casefold() == str(value).casefold()
                ),
                None,
            )

            if match is None:
                raise ValueError(
                    f"Gemini returned an unknown {field}."
                )

            validated[field] = match

        price_value = result.get("price_value")

        if price_value is not None:
            if (
                isinstance(price_value, bool)
                or not isinstance(price_value, (int, float))
                or price_value < 0
            ):
                raise ValueError("Invalid price value returned by Gemini.")

        limit = result.get("limit")

        if limit is not None:
            if (
                isinstance(limit, bool)
                or not isinstance(limit, int)
                or not 1 <= limit <= 100
            ):
                raise ValueError("Invalid result limit returned by Gemini.")

        validated["price_value"] = price_value
        validated["limit"] = limit

        validated["original_question"] = None

        return validated

    def interpret(self, question, schema, known_values):
        """Return a validated structured interpretation."""

        prompt = self._build_prompt(
            question,
            schema,
            known_values,
        )

        response = self.client.interactions.create(
            model=self.MODEL,
            input=prompt,
        )

        if not response.output_text:
            raise ValueError("Gemini returned an empty response.")

        result = self._parse_response(response.output_text)
        validated = self._validate(result, known_values)

        normalized_question = question.strip().lower()

        # Preserve explicit purchase semantics even if the model
        # omits the action field.
        if (
            validated["target_entity"] == "customers"
            and re.search(
                r"\b(purchased|bought|purchase|buy)\b",
                normalized_question,
            )
        ):
            validated["action"] = "purchase"

        validated["original_question"] = normalized_question

        return validated
