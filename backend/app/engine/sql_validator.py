import sqlglot
from sqlglot import exp


class SQLValidator:

    FORBIDDEN_OPERATIONS = {
        "Insert",
        "Update",
        "Delete",
        "Create",
        "Drop",
        "Alter",
        "Merge",
        "TruncateTable",
        "Command",
        "Copy",
        "Grant",
        "Revoke",
        "Set",
        "Transaction",
        "Use",
        "Pragma",
    }

    def validate(self, sql):
        """
        Validate that SQL contains exactly one read-only SELECT statement.
        PostgreSQL syntax is used for parsing.
        """

        try:
            if not isinstance(sql, str) or not sql.strip():
                return {
                    "valid": False,
                    "message": "SQL query cannot be empty."
                }

            statements = sqlglot.parse(sql, read="postgres")

            if len(statements) != 1 or statements[0] is None:
                return {
                    "valid": False,
                    "message": "Only one SQL statement is allowed."
                }

            statement = statements[0]

            if not isinstance(statement, exp.Select):
                return {
                    "valid": False,
                    "message": "Only SELECT queries are allowed."
                }

            if statement.args.get("into") is not None:
                return {
                    "valid": False,
                    "message": "SELECT INTO is not allowed."
                }

            # Check every node, including nested CTEs and subqueries.
            for node in statement.walk():
                if type(node).__name__ in self.FORBIDDEN_OPERATIONS:
                    return {
                        "valid": False,
                        "message": (
                            "Query contains a forbidden operation: "
                            f"{type(node).__name__}."
                        )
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
