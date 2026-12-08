from backend.app.database.schema_loader import load_database_schema
from backend.app.engine.schema_graph import (
    build_schema_graph,
    find_join_path
)


class SchemaService:

    def __init__(self):
        self.schema = load_database_schema()
        self.graph = build_schema_graph(self.schema)

    def get_schema(self):
        return self.schema

    def get_tables(self):
        return list(self.schema.keys())

    def get_table_details(self, table_name):
        if table_name not in self.schema:
            raise ValueError(f"Table '{table_name}' does not exist.")

        return self.schema[table_name]

    def get_join_path(self, start_table, end_table):
        return find_join_path(
            self.graph,
            start_table,
            end_table
        )
