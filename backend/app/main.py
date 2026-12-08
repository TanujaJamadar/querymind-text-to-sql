from fastapi import FastAPI, HTTPException

from backend.app.services.schema_service import SchemaService


app = FastAPI(
    title="QueryMind API",
    description="Intelligent Text-to-SQL with a Clarification Engine",
    version="0.1.0"
)

schema_service = SchemaService()


@app.get("/")
def home():
    return {
        "message": "Welcome to QueryMind API",
        "status": "running"
    }


@app.get("/schema")
def get_schema():
    return schema_service.get_schema()


@app.get("/schema/tables")
def get_tables():
    return {
        "tables": schema_service.get_tables()
    }


@app.get("/schema/tables/{table_name}")
def get_table_details(table_name: str):
    try:
        return schema_service.get_table_details(table_name)
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@app.get("/schema/join-path")
def get_join_path(start_table: str, end_table: str):

    # Validate both table names
    try:
        schema_service.get_table_details(start_table)
        schema_service.get_table_details(end_table)
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    # Discover the relationship path
    path = schema_service.get_join_path(
        start_table,
        end_table
    )

    if path is None:
        raise HTTPException(
            status_code=404,
            detail="No relationship path exists between these tables."
        )

    # Construct the sequence of tables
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
