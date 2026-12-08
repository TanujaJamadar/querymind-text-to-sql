class ClarificationEngine:

    def generate_clarification(self, ambiguity_result):
        """
        Convert detected ambiguities into questions
        that can be presented to the user.
        """

        if not ambiguity_result["is_ambiguous"]:
            return {
                "needs_clarification": False,
                "questions": []
            }

        questions = []

        for ambiguity in ambiguity_result["ambiguities"]:

            question = {
                "type": ambiguity["type"],
                "question": ambiguity["message"],
                "required": ambiguity["required"]
            }

            # Provide possible choices for ranking
            if ambiguity["type"] == "undefined_ranking":
                question["options"] = [
                    "Total spending",
                    "Number of orders"
                ]

            # Provide possible choices for sales metric
            elif ambiguity["type"] == "undefined_sales_metric":
                question["options"] = [
                    "Total sales revenue",
                    "Number of sales"
                ]

            questions.append(question)

        return {
            "needs_clarification": True,
            "questions": questions
        }
