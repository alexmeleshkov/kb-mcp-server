"""
FalkorDB query functions for the MCP server.

Three functions only:
  get_schema()         — node labels, relationship types, property keys
  run_query(cypher)    — read-only Cypher execution
  get_snippet(id)      — full markdown content of a snippet node
"""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from import_.connection import get_graph


def get_schema() -> dict:
    """
    Return the graph schema: node labels with properties, and relationship types
    with their source/target label pairs.
    """
    graph = get_graph()

    # Node labels and their property keys
    labels_result = graph.query(
        "MATCH (n) "
        "RETURN DISTINCT labels(n)[0] AS label, keys(n) AS props "
        "ORDER BY label"
    )
    labels: dict[str, list[str]] = {}
    for row in labels_result.result_set:
        label = row[0]
        props = row[1] or []
        if label not in labels:
            labels[label] = sorted(set(props))
        else:
            labels[label] = sorted(set(labels[label]) | set(props))

    # Relationship types with source/target labels
    rels_result = graph.query(
        "MATCH (a)-[r]->(b) "
        "RETURN DISTINCT type(r) AS rel, labels(a)[0] AS src, labels(b)[0] AS dst "
        "ORDER BY rel, src, dst"
    )
    relationships: list[dict] = []
    for row in rels_result.result_set:
        relationships.append({"type": row[0], "from": row[1], "to": row[2]})

    return {"labels": labels, "relationships": relationships}


def run_query(cypher: str) -> list[list]:
    """
    Execute a read-only Cypher query and return raw result rows.
    Raises ValueError if the query contains write keywords.
    """
    forbidden = ("CREATE", "MERGE", "SET", "DELETE", "REMOVE", "DROP")
    upper = cypher.upper()
    for kw in forbidden:
        if kw in upper:
            raise ValueError(f"Write operation not allowed: '{kw}' found in query.")

    graph = get_graph()
    result = graph.query(cypher)
    return result.result_set


def get_snippet(snippet_id: str) -> dict | None:
    """
    Return the full content of a snippet node by id.
    Returns None if not found.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (s:Snippet {id: $id}) RETURN s.id, s.title, s.content",
        {"id": snippet_id},
    )
    if not result.result_set:
        return None
    row = result.result_set[0]
    return {"id": row[0], "title": row[1], "content": row[2]}
