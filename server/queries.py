"""
FalkorDB query functions for the MCP server.

Five functions:
  get_schema()              — node labels, relationship types, property keys
  run_query(cypher)         — read-only Cypher execution
  get_snippet(id)           — full markdown content of a snippet node
  vector_search(query, k)   — semantic similarity search across embeddable node labels
  read_entity(type, id, project_id) — entity content (generic or project-specific)
"""
from __future__ import annotations

import logging
import sys
import os

logger = logging.getLogger(__name__)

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


_VECTOR_LABELS = ["Technology", "Feature", "Project", "Snippet"]

# Per-label fields to return: (name_field, description_field)
_LABEL_FIELDS: dict[str, tuple[str, str]] = {
    "Technology": ("name", "description"),
    "Feature":    ("name", "description"),
    "Project":    ("name", "description"),
    "Snippet":    ("title", "feature_pattern"),
}


def vector_search(query: str, top_k: int = 5) -> list[dict]:
    """Semantic similarity search across Project, Technology, Feature, Snippet nodes.

    Embeds the query via OpenAI, queries each label's vector index,
    and returns the top_k most similar nodes sorted by score (lowest distance first).

    Raises RuntimeError if OpenAI API key is not set.
    """
    from embeddings import is_embedding_available, embed_text

    if not is_embedding_available():
        raise RuntimeError(
            "OPENAI_API_KEY not set — semantic search disabled."
        )

    vec = embed_text(f"search_query: {query}")
    graph = get_graph()
    results: list[dict] = []

    for label in _VECTOR_LABELS:
        name_field, desc_field = _LABEL_FIELDS[label]
        try:
            result = graph.query(
                f"CALL db.idx.vector.queryNodes('{label}', 'embedding', $k, vecf32($vec)) "
                f"YIELD node, score "
                f"RETURN node.id, node.{name_field}, node.{desc_field}, score",
                {"k": top_k, "vec": vec},
            )
            for row in result.result_set:
                results.append({
                    "label": label,
                    "id": row[0],
                    "name": row[1],
                    "description": row[2] or "",
                    "score": row[3],
                })
        except Exception as e:
            logger.warning("Vector search failed for label %s: %s", label, e)

    results.sort(key=lambda r: r["score"])  # ascending: lower distance = closer match
    return results[:top_k]


_READABLE_LABELS = {"Technology", "Feature", "Project"}


def read_entity(entity_type: str, entity_id: str, project_id: str | None = None) -> dict | None:
    """Read entity content from the graph.

    Without project_id: returns generic Technology/Feature/Project content.
    With project_id: returns project-specific Detail content.
    """
    if entity_type not in _READABLE_LABELS:
        return None

    graph = get_graph()

    if project_id:
        result = graph.query(
            "MATCH (d:Detail {entity_id: $entity_id, project_id: $project_id}) "
            "RETURN d.content",
            {"entity_id": entity_id, "project_id": project_id},
        )
        if not result.result_set:
            return None
        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "project_id": project_id,
            "content": result.result_set[0][0],
        }
    else:
        result = graph.query(
            f"MATCH (n:{entity_type} {{id: $id}}) RETURN n.name, n.content",
            {"id": entity_id},
        )
        if not result.result_set:
            return None
        row = result.result_set[0]
        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "name": row[0],
            "content": row[1],
        }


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
