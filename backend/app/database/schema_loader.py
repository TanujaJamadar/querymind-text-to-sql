
from sqlalchemy import inspect

from backend.app.database.connection import engine


def load_database_schema():
    """
    Automatically inspect the connected PostgreSQL database
    and return its tables, columns, primary keys and foreign keys.
    """

    inspector = inspect(engine)

    schema = {}

    # Discover all tables
    table_names = inspector.get_table_names()

    for table_name in table_names:

        # Extract column information
        columns = inspector.get_columns(table_name)

        column_details = []

        for column in columns:
            column_details.append({
                "name": column["name"],
                "type": str(column["type"]),
                "nullable": column["nullable"],
                "default": str(column["default"])
                if column["default"] is not None else None
            })

        # Extract primary key information
        primary_key = inspector.get_pk_constraint(table_name)

        # Extract foreign key information
        foreign_keys = inspector.get_foreign_keys(table_name)

        foreign_key_details = []

        for fk in foreign_keys:
            foreign_key_details.append({
                "columns": fk["constrained_columns"],
                "referenced_table": fk["referred_table"],
                "referenced_columns": fk["referred_columns"]
            })

        # Store everything for this table
        schema[table_name] = {
            "columns": column_details,
            "primary_key": primary_key["constrained_columns"],
            "foreign_keys": foreign_key_details
        }

    return schema
