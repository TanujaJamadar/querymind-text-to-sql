import re


class AmbiguityDetector:

    def detect(self, analysis):

        ambiguities = []

        question = analysis["original_question"]
        intent = analysis["intent"]
        action = analysis["action"]
        product = analysis["product"]

        def add_ambiguity(kind, message):
            # Avoid duplicate questions when both Gemini and
            # deterministic rules detect the same ambiguity.
            if not any(item["type"] == kind for item in ambiguities):
                ambiguities.append({
                    "type": kind,
                    "message": message,
                    "required": True
                })

        # Check whether a purchase query specifies a product.
        if action == "purchase" and product is None:
            add_ambiguity(
                "missing_product",
                "Which product are you referring to?"
            )

        # Check vague ranking requests.
        words = set(re.findall(r"\\b[a-z]+\\b", question))

        if "top" in words or "best" in words:
            add_ambiguity(
                "undefined_ranking",
                "Should ranking be based on total spending or number of orders?"
            )

        # Check vague sales requests.
        if "sales" in words and intent != "count":
            add_ambiguity(
                "undefined_sales_metric",
                "Do you want total sales revenue or number of sales?"
            )

        # Also consume Gemini's semantic clarification decision.
        gemini_reason = analysis.get("clarification_reason")

        clarification_messages = {
            "undefined_ranking": (
                "Should ranking be based on total spending or number of orders?"
            ),
            "undefined_sales_metric": (
                "Do you want total sales revenue or number of sales?"
            ),
            "missing_product": (
                "Which product are you referring to?"
            ),
        }

        if gemini_reason in clarification_messages:
            add_ambiguity(
                gemini_reason,
                clarification_messages[gemini_reason]
            )

        return {
            "is_ambiguous": len(ambiguities) > 0,
            "ambiguities": ambiguities
        }
