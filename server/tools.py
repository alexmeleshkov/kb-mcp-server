"""
MCP tool definitions for the KB knowledge graph server.

Three tools:
  kb_schema    — graph schema (node labels, relationship types, properties)
  kb_query     — read-only Cypher query
  kb_snippet   — full content of a specific snippet by id
"""
from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from server.queries import get_schema, run_query, get_snippet


def register_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    def kb_schema() -> str:
        """Return the full schema of the knowledge graph.

        Call this first to understand what node labels, relationship types,
        and properties exist before writing Cypher queries.

        Returns node labels with their property keys, and all relationship
        types with source/target label pairs.
        """
        schema = get_schema()

        lines = ["## Node Labels\n"]
        for label, props in sorted(schema["labels"].items()):
            lines.append(f"  ({label})")
            for p in props:
                lines.append(f"    .{p}")

        lines.append("\n## Relationship Types\n")
        seen: set[str] = set()
        for rel in schema["relationships"]:
            key = f"  ({rel['from']})-[:{rel['type']}]->({rel['to']})"
            if key not in seen:
                lines.append(key)
                seen.add(key)

        return "\n".join(lines)

    @mcp.tool()
    def kb_query(cypher: str) -> str:
        """Execute a read-only Cypher query against the knowledge graph.

        Use kb_schema first to understand available labels and relationships.

        Relationship types: HAS, USES, KNOWS
          - Project  -[:HAS]->  Feature, Language, Person
          - Project  -[:USES]-> Technology
          - Feature  -[:USES]-> Technology
          - Technology -[:HAS]-> Snippet
          - Language   -[:HAS]-> Snippet
          - Person   -[:KNOWS]-> Technology, Language
          - BusinessGoal -[:HAS]-> Project, Feature

        Write operations (CREATE, MERGE, SET, DELETE) are blocked.

        Args:
            cypher: A read-only Cypher query string.
        """
        try:
            rows = run_query(cypher)
        except ValueError as e:
            return f"ERROR: {e}"
        except Exception as e:
            return f"Query failed: {e}"

        if not rows:
            return "No results."

        lines = []
        for row in rows:
            lines.append("  " + "  |  ".join(
                json.dumps(cell) if not isinstance(cell, str) else cell
                for cell in row
            ))
        return f"{len(rows)} row(s):\n" + "\n".join(lines)

    @mcp.tool()
    def kb_snippet(snippet_id: str) -> str:
        """Get the full markdown content of a code snippet by its id.

        Use kb_query to discover snippet ids first
        (e.g. MATCH (s:Snippet) RETURN s.id, s.title).

        Args:
            snippet_id: Snippet node id (e.g. 'fastapi-jwt-bcrypt-auth').
        """
        snippet = get_snippet(snippet_id)
        if snippet is None:
            return f"Snippet '{snippet_id}' not found."
        return f"# {snippet['title']}\n\n{snippet['content']}"
