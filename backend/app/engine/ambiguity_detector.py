import re


class AmbiguityDetector:

    def detect(self, analysis):

        ambiguities = []

        question = analysis["original_question"]
        intent = analysis["intent"]
        action = analysis["action"]
        product = analysis["product"]

        # Extract complete words from the question
        words = set(re.findall(r"\b[a-z]+\b", question))

        # Check whether a purchase query specifies a product
        if action == "purchase" and product is None:
            ambiguities.append({
                "type": "missing_product",
                "message": "Which product are you referring to?",
                "required": True
            })

        # Check vague ranking requests using complete words
        if "top" in words or "best" in words:
            ambiguities.append({
                "type": "undefined_ranking",
                "message": "Should ranking be based on total spending or number of orders?",
                "required": True
            })

        # Check vague sales requests
        if "sales" in words and intent != "count":
            ambiguities.append({
                "type": "undefined_sales_metric",
                "message": "Do you want total sales revenue or number of sales?",
                "required": True
            })

        return {
            "is_ambiguous": len(ambiguities) > 0,
            "ambiguities": ambiguities
        }
