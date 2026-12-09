class ConversationManager:

    def __init__(self, analyzer):
        self.analyzer = analyzer
        self.sessions = {}

    def start_conversation(self, session_id, question, analysis, clarification):

        self.sessions[session_id] = {
            "original_question": question,
            "analysis": analysis,
            "pending_questions": clarification["questions"],
            "answers": {},
            "history": [{"role": "user", "text": question}],
            "status": "awaiting_clarification"
            if clarification["needs_clarification"]
            else "ready"
        }

        return self.get_state(session_id)

    def get_state(self, session_id):

        if session_id not in self.sessions:
            raise ValueError("Conversation not found.")

        state = self.sessions[session_id]

        return {
            "original_question": state["original_question"],
            "status": state["status"],
            "pending_questions": state["pending_questions"],
            "answers": state["answers"],
            "analysis": state["analysis"],
            "history": state.get("history", [])
        }


    def update_after_follow_up(self, session_id, question, analysis):
        if session_id not in self.sessions:
            raise ValueError("Conversation not found.")

        state = self.sessions[session_id]
        state["analysis"] = analysis
        state["history"].append({
            "role": "user",
            "text": question
        })
        state["history"].append({
            "role": "assistant",
            "text": "Follow-up understood and query executed."
        })
        state["status"] = "ready"

        return self.get_state(session_id)

    def submit_answer(self, session_id, answer):

        if session_id not in self.sessions:
            raise ValueError("Conversation not found.")

        state = self.sessions[session_id]

        if state["status"] != "awaiting_clarification":
            raise ValueError("No clarification is currently pending.")

        question = state["pending_questions"][0]
        question_type = question["type"]

        if question_type == "missing_product":

            matched_product = None

            normalized_answer = self.analyzer.normalize(answer)

            for product in self.analyzer.products:
                if self.analyzer.normalize(product) == normalized_answer:
                    matched_product = product
                    break

            if matched_product is None:
                return {
                    "accepted": False,
                    "message": "Please provide a valid product from the database."
                }

            state["analysis"]["product"] = matched_product

        elif question_type == "undefined_ranking":

            value = answer.strip().lower()

            if value in ["total spending", "spending", "amount spent"]:
                state["analysis"]["ranking_metric"] = "total_spending"

            elif value in ["number of orders", "orders", "order count"]:
                state["analysis"]["ranking_metric"] = "number_of_orders"

            else:
                return {
                    "accepted": False,
                    "message": "Please choose total spending or number of orders."
                }

        elif question_type == "undefined_sales_metric":

            value = answer.strip().lower()

            if value in ["total sales revenue", "revenue", "sales revenue"]:
                state["analysis"]["sales_metric"] = "total_sales_revenue"

            elif value in ["number of sales", "sales count", "count"]:
                state["analysis"]["sales_metric"] = "number_of_sales"

            else:
                return {
                    "accepted": False,
                    "message": "Please choose total sales revenue or number of sales."
                }

        state["answers"][question_type] = answer
        state["pending_questions"].pop(0)

        if not state["pending_questions"]:
            state["status"] = "ready"
            state["analysis"]["clarification_reason"] = None

        return {
            "accepted": True,
            "status": state["status"],
            "original_question": state["original_question"],
            "analysis": state["analysis"],
            "pending_questions": state["pending_questions"]
        }
