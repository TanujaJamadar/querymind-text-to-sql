from sqlalchemy import text

from backend.app.database.connection import engine
from backend.app.engine.sql_validator import SQLValidator


class SQLExecutor:

    def __init__(self):
        self.validator = SQLValidator()

    def execute(self, generated_query):
        """
        Validate and execute a parameterized, read-only SQL query.
        """

        sql = generated_query["sql"]
        parameters = generated_query["parameters"]

        # Step 1: Validate SQL before database execution
        validation = self.validator.validate(sql)

        if not validation["valid"]:
            raise ValueError(
                f"SQL execution rejected: {validation['message']}"
            )

        # Step 2: Execute inside a read-only transaction
        with engine.connect() as connection:

            with connection.begin():

                connection.exec_driver_sql(
                    "SET TRANSACTION READ ONLY"
                )

                result = connection.execute(
                    text(sql),
                    parameters
                )

                columns = list(result.keys())

                rows = [
                    dict(row._mapping)
                    for row in result.fetchall()
                ]

                return {
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "validation": validation
                }
