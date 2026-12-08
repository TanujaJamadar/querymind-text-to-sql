import sqlglot
from sqlglot import exp


class SQLValidator:

    def validate(self, sql):
        """
        Validate that SQL contains exactly one SELECT statement.
        Only PostgreSQL SQL syntax is accepted.
        """

        try:
            statements = sqlglot.parse(sql, read="postgres")

            if len(statements) != 1 or statements[0] is None:
                return {
                    "valid": False,
                    "message": "Only one SQL statement is allowed."
                }

            statement = statements[0]

            # Allow SELECT statements only
            if not isinstance(statement, exp.Select):
                return {
                    "valid": False,
                    "message": "Only SELECT queries are allowed."
                }

            # Reject SELECT INTO, which can create a table
            if statement.args.get("into") is not None:
                return {
                    "valid": False,
                    "message": "SELECT INTO is not allowed."
                }

            return {
                "valid": True,
                "message": "SQL validation successful."
            }

        except Exception as error:
            return {
                "valid": False,
                "message": f"Invalid SQL syntax: {str(error)}"
            }
