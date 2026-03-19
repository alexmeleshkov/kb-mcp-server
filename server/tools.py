"""
MCP tool definitions for the KB knowledge graph server.

Five tools:
  kb_schema      — graph schema (node labels, relationship types, properties)
  kb_query       — read-only Cypher query
  kb_search      — semantic similarity search
  kb_snippet     — full content of a specific snippet by id
  kb_read_entity — detailed content for a Technology, Feature, or Project
"""
from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from server.queries import get_schema, run_query, get_snippet, vector_search, read_entity


def register_tools(mcp: FastMCP) -> None:

    @mcp.tool(structured_output=False)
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

    @mcp.tool(structured_output=False)
    def kb_query(cypher: str) -> str:
        """Execute a read-only Cypher query against the knowledge graph.

        Use kb_schema first to understand available labels and relationships.

        Relationship types: HAS, USES, KNOWS, ABOUT
          - Project  -[:HAS]->   Feature, Language, Snippet, Detail
          - Project  -[:USES]->  Technology
          - Feature  -[:USES]->  Technology
          - Technology -[:HAS]-> Snippet
          - Language   -[:HAS]-> Snippet
          - Person   -[:KNOWS]-> Technology, Language
          - Detail   -[:ABOUT]-> Technology, Feature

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

    @mcp.tool(structured_output=False)
    def kb_search(query: str) -> str:
        """Search the knowledge graph by meaning, not keywords.

        Use this for conceptual or exploratory queries:
          - "something for user authentication"
          - "real-time data streaming"
          - "chat interface patterns"

        Returns the most semantically similar nodes across Projects,
        Technologies, Features, and Snippets.

        Prefer this over kb_query when the user's intent is conceptual.
        Use kb_query for structural lookups (specific IDs, relationships, counts).

        Args:
            query: Natural language description of what you are looking for.
        """
        try:
            results = vector_search(query)
        except RuntimeError as e:
            return f"Semantic search unavailable: {e}"
        except Exception as e:
            return f"Search failed: {e}"

        if not results:
            return "No results found."

        lines = []
        for r in results:
            score_pct = round((1 - r["score"]) * 100, 1)  # convert distance → similarity %
            desc = r["description"]
            desc_short = desc[:120] + "..." if len(desc) > 120 else desc
            lines.append(
                f"[{r['label']}] {r['name']} (id: {r['id']}) — {score_pct}% match\n"
                f"  {desc_short}"
            )

        return f"{len(results)} result(s):\n\n" + "\n\n".join(lines)

    @mcp.tool(structured_output=False)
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

    @mcp.tool(structured_output=False)
    def kb_read_entity(entity_type: str, entity_id: str, project_id: str = "") -> str:
        """Read detailed documentation for a Technology, Feature, or Project.

        Without project_id: returns generic knowledge (overview, patterns, best practices).
        With project_id: returns how that specific project implements it.

        Args:
            entity_type: 'Technology', 'Feature', or 'Project'
            entity_id: Entity id (e.g. 'react', 'natural-language-sql')
            project_id: Optional project id for project-specific details
        """
        result = read_entity(entity_type, entity_id, project_id or None)
        if result is None:
            if project_id:
                return f"No {entity_type} '{entity_id}' detail found for project '{project_id}'."
            return f"{entity_type} '{entity_id}' not found."
        content = result.get("content", "")
        name = result.get("name", entity_id)
        if project_id:
            return f"# {name} — {project_id} Implementation\n\n{content}"
        return f"# {name}\n\n{content}"
