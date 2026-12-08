from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend.app.services.schema_service import SchemaService

from backend.app.engine.query_analyzer import QueryAnalyzer
from backend.app.engine.ambiguity_detector import AmbiguityDetector
from backend.app.engine.clarification_engine import ClarificationEngine
from backend.app.engine.conversation_manager import ConversationManager
from backend.app.engine.sql_generator import SQLGenerator
from backend.app.engine.sql_executor import SQLExecutor


app = FastAPI(
    title="QueryMind API",
    description="Intelligent Text-to-SQL with a Clarification Engine",
    version="0.3.0"
)


# Initialize services
schema_service = SchemaService()

query_analyzer = QueryAnalyzer()
ambiguity_detector = AmbiguityDetector()
clarification_engine = ClarificationEngine()
conversation_manager = ConversationManager(query_analyzer)

sql_generator = SQLGenerator(schema_service)
sql_executor = SQLExecutor()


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

    analysis = query_analyzer.analyze(question)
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

    return {
        "session_id": session_id,
        "analysis": analysis,
        "clarification": clarification,
        "conversation": state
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


# Execute a query directly when no clarification is needed
@app.post("/query/execute")
def execute_query(request: QueryRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    analysis = query_analyzer.analyze(question)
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
