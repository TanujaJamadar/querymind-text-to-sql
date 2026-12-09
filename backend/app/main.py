from uuid import uuid4
from pathlib import Path
import logging

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend.app.services.schema_service import SchemaService
from backend.app.services.gemini_service import GeminiService

from backend.app.engine.query_analyzer import QueryAnalyzer
from backend.app.engine.ambiguity_detector import AmbiguityDetector
from backend.app.engine.clarification_engine import ClarificationEngine
from backend.app.engine.conversation_manager import ConversationManager
from backend.app.engine.sql_generator import SQLGenerator
from backend.app.engine.sql_executor import SQLExecutor
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="QueryMind API",
    description="Intelligent Text-to-SQL with a Clarification Engine",
    version="0.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
schema_service = SchemaService()

query_analyzer = QueryAnalyzer()
ambiguity_detector = AmbiguityDetector()
clarification_engine = ClarificationEngine()
conversation_manager = ConversationManager(query_analyzer)

sql_generator = SQLGenerator(schema_service)
sql_executor = SQLExecutor()

# Initialize Gemini. The application can still run without an API key.
try:
    gemini_service = GeminiService()
    logger.info("Gemini service initialized successfully.")
except Exception as error:
    gemini_service = None
    logger.warning("Gemini unavailable at startup: %s", error)


def analyze_question(question):
    """Interpret a question with Gemini, falling back to the rule-based analyzer."""

    if gemini_service is not None:
        try:
            known_values = {
                "products": query_analyzer.products,
                "cities": query_analyzer.cities,
                "categories": query_analyzer.categories,
            }

            analysis = gemini_service.interpret(
                question,
                schema_service.get_schema(),
                known_values,
            )

            logger.info("Question interpreted using Gemini.")
            return analysis

        except Exception as error:
            logger.warning(
                "Gemini interpretation failed; using deterministic fallback: %s",
                error,
            )

    analysis = query_analyzer.analyze(question)
    analysis.setdefault("clarification_reason", None)

    logger.info("Question interpreted using deterministic analyzer.")
    return analysis


# Request models
class QueryRequest(BaseModel):
    question: str


class AnswerRequest(BaseModel):
    answer: str


# Helper: Generate, validate and execute SQL
def execute_analysis(analysis):

    try:
        generated_query = sql_generator.generate(analysis)
        result = sql_executor.execute(generated_query)

        return {
            "status": "success",
            "generated_sql": generated_query["sql"],
            "parameters": generated_query["parameters"],
            "validation": result["validation"],
            "results": result["rows"],
            "columns": result["columns"],
            "row_count": result["row_count"]
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# Home
@app.get("/")
def home():
    return {
        "message": "Welcome to QueryMind API",
        "status": "running"
    }


# Schema endpoints
@app.get("/schema")
def get_schema():
    return schema_service.get_schema()


@app.get("/schema/tables")
def get_tables():
    return {"tables": schema_service.get_tables()}


@app.get("/schema/tables/{table_name}")
def get_table_details(table_name: str):
    try:
        return schema_service.get_table_details(table_name)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/schema/join-path")
def get_join_path(start_table: str, end_table: str):

    try:
        schema_service.get_table_details(start_table)
        schema_service.get_table_details(end_table)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

    path = schema_service.get_join_path(start_table, end_table)

    if path is None:
        raise HTTPException(
            status_code=404,
            detail="No relationship path exists between these tables."
        )

    tables = [start_table]
    joins = []

    for step in path:
        tables.append(step["next_table"])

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

        joins.append({
            "from_table": step["current_table"],
            "to_table": step["next_table"],
            "conditions": conditions
        })

    return {
        "start_table": start_table,
        "end_table": end_table,
        "tables": tables,
        "joins": joins
    }


# Start a natural-language query
@app.post("/query")
def submit_query(request: QueryRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    session_id = str(uuid4())

    analysis = analyze_question(question)
    ambiguity = ambiguity_detector.detect(analysis)
    clarification = clarification_engine.generate_clarification(
        ambiguity
    )

    state = conversation_manager.start_conversation(
        session_id,
        question,
        analysis,
        clarification
    )

    execution = None
    if not clarification["needs_clarification"]:
        execution = execute_analysis(analysis)

    return {
        "session_id": session_id,
        "analysis": analysis,
        "clarification": clarification,
        "conversation": state,
        "execution": execution
    }


# Submit a clarification answer
@app.post("/conversation/{session_id}/answer")
def submit_answer(session_id: str, request: AnswerRequest):

    try:
        result = conversation_manager.submit_answer(
            session_id,
            request.answer
        )

        # If all clarification questions are answered,
        # generate and execute the SQL.
        if result["accepted"] and result["status"] == "ready":

            execution = execute_analysis(result["analysis"])

            result["execution"] = execution

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# Retrieve conversation state
@app.get("/conversation/{session_id}")
def get_conversation(session_id: str):

    try:
        return conversation_manager.get_state(session_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )




# Continue an existing conversation with a follow-up question
@app.post("/conversation/{session_id}/follow-up")
def follow_up_query(session_id: str, request: QueryRequest):

    import re

    question = request.question.strip().lower()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Follow-up question cannot be empty."
        )

    try:
        state = conversation_manager.get_state(session_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

    previous_analysis = state["analysis"]

    if (
        previous_analysis.get("target_entity") != "products"
        or previous_analysis.get("ranking_metric") not in
            ["total_spending", "number_of_orders"]
    ):
        raise HTTPException(
            status_code=400,
            detail="This conversation does not contain a supported product ranking context."
        )

    # Detect whether the user wants to change the ranking metric.
    spending_patterns = [
        r"total\s+spending",
        r"spending",
        r"amount\s+spent",
        r"money\s+spent"
    ]

    order_patterns = [
        r"number\s+of\s+orders",
        r"order\s+count",
        r"orders"
    ]

    wants_spending = any(
        re.search(pattern, question) for pattern in spending_patterns
    )

    wants_order_count = any(
        re.search(pattern, question) for pattern in order_patterns
    )

    if wants_spending and wants_order_count:
        raise HTTPException(
            status_code=400,
            detail="Please specify one ranking metric: total spending or number of orders."
        )

    new_ranking_metric = None

    if wants_spending:
        new_ranking_metric = "total_spending"
    elif wants_order_count:
        new_ranking_metric = "number_of_orders"

    # Extract requested changes from the follow-up question.
    new_analysis = query_analyzer.analyze(question)
    new_limit = new_analysis.get("limit")
    new_category = new_analysis.get("category")

    # Preserve previous context and update only requested fields.
    updated_analysis = previous_analysis.copy()
    updated_analysis["original_question"] = question

    if new_limit is not None:
        updated_analysis["limit"] = new_limit

    if new_ranking_metric is not None:
        updated_analysis["ranking_metric"] = new_ranking_metric

    if new_category is not None:
        updated_analysis["category"] = new_category

    # Require at least one supported change.
    if (
        new_limit is None
        and new_ranking_metric is None
        and new_category is None
    ):
        raise HTTPException(
            status_code=400,
            detail="Please specify a new ranking metric, result limit, or product category."
        )

    if new_limit is not None and (
        not isinstance(new_limit, int) or not 1 <= new_limit <= 100
    ):
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100."
        )

    try:
        execution = execute_analysis(updated_analysis)
    except HTTPException:
        raise

    conversation_manager.update_after_follow_up(
        session_id,
        question,
        updated_analysis
    )

    return {
        "status": "success",
        "session_id": session_id,
        "analysis": updated_analysis,
        "execution": execution,
        "conversation": conversation_manager.get_state(session_id)
    }


# Execute a query directly when no clarification is needed
@app.post("/query/execute")
def execute_query(request: QueryRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    analysis = analyze_question(question)
    ambiguity = ambiguity_detector.detect(analysis)

    if ambiguity["is_ambiguous"]:

        session_id = str(uuid4())

        clarification = clarification_engine.generate_clarification(
            ambiguity
        )

        state = conversation_manager.start_conversation(
            session_id,
            question,
            analysis,
            clarification
        )

        return {
            "status": "needs_clarification",
            "session_id": session_id,
            "analysis": analysis,
            "clarification": clarification,
            "conversation": state
        }

    execution = execute_analysis(analysis)

    return {
        "status": "success",
        "analysis": analysis,
        "execution": execution
    }
