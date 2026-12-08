
from collections import deque


def build_schema_graph(schema):
    """
    Build an undirected graph from database foreign-key relationships.

    Each table is a node.
    Each foreign key is an edge.
    """

    graph = {table_name: [] for table_name in schema}

    for table_name, details in schema.items():

        for fk in details["foreign_keys"]:

            referenced_table = fk["referenced_table"]

            # Preserve the original foreign-key direction.
            relationship = {
                "from_table": table_name,
                "from_columns": fk["columns"],
                "to_table": referenced_table,
                "to_columns": fk["referenced_columns"]
            }

            # Add an edge in both directions so we can
            # traverse the graph regardless of FK direction.
            graph.setdefault(table_name, [])
            graph.setdefault(referenced_table, [])

            graph[table_name].append({
                "neighbor": referenced_table,
                "relationship": relationship
            })

            graph[referenced_table].append({
                "neighbor": table_name,
                "relationship": relationship
            })

    return graph


def find_join_path(graph, start_table, end_table):
    """
    Find the shortest relationship path between two tables
    using Breadth-First Search (BFS).

    Returns None if no path exists.
    """

    if start_table not in graph or end_table not in graph:
        raise ValueError("One or both tables do not exist in the schema.")

    if start_table == end_table:
        return []

    queue = deque([start_table])

    # Records how we reached each table.
    previous = {start_table: None}

    while queue:

        current_table = queue.popleft()

        for edge in graph[current_table]:

            neighbor = edge["neighbor"]

            if neighbor in previous:
                continue

            previous[neighbor] = (
                current_table,
                edge["relationship"]
            )

            if neighbor == end_table:
                queue.clear()
                break

            queue.append(neighbor)

    # No relationship path was found.
    if end_table not in previous:
        return None

    # Reconstruct the path from destination to source.
    path = []
    current_table = end_table

    while previous[current_table] is not None:

        parent_table, relationship = previous[current_table]

        path.append({
            "current_table": parent_table,
            "next_table": current_table,
            "relationship": relationship
        })

        current_table = parent_table

    path.reverse()

    return path
