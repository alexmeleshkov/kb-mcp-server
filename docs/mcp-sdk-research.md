# MCP Python SDK Research

Research date: 2026-02-22

## 1. Package Information

- **PyPI package**: `mcp`
- **Current stable version**: 1.26.0 (released 2026-01-24)
- **Python requirement**: >= 3.10
- **Install command**: `pip install "mcp[cli]"` (the `[cli]` extra adds the `mcp` CLI tool)
- **Author**: Anthropic, PBC
- **Repository**: https://github.com/modelcontextprotocol/python-sdk
- **Note**: v1.x is the current stable release. v2 is in pre-alpha on the main branch.

## 2. Defining Tools

Tools are defined using the `@mcp.tool()` decorator on the `FastMCP` server instance. The SDK uses Python type hints and docstrings to automatically generate the JSON schema that MCP clients see.

### Basic pattern

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("kb-graph")

@mcp.tool()
def search_nodes(query: str, node_type: str = "Feature") -> str:
    """Search the knowledge graph for nodes matching a query.

    Args:
        query: The search term to look for in node names and descriptions.
        node_type: The type of node to search for (Feature, Technology, Project, etc.)
    """
    # implementation here
    return "results..."
```

### Async tools

```python
@mcp.tool()
async def search_nodes(query: str, node_type: str = "Feature") -> str:
    """Search the knowledge graph for nodes matching a query."""
    result = await db.query(f"MATCH (n:{node_type}) WHERE n.name CONTAINS $query RETURN n", {"query": query})
    return format_results(result)
```

### Key rules for tool definitions

1. The **function name** becomes the tool name that agents see.
2. The **docstring** becomes the tool description.
3. **Type hints** on parameters are converted to JSON Schema types automatically.
4. **Default values** make parameters optional.
5. The **return value** is sent back to the agent as text content.
6. Tools can be either sync or async -- the SDK handles both.
7. A special `Context` parameter can be injected for progress reporting and logging.

### Context parameter for progress/logging

```python
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.session import ServerSession

mcp = FastMCP("kb-graph")

@mcp.tool()
async def long_query(query: str, ctx: Context[ServerSession, None]) -> str:
    """Run a long-running graph query with progress updates."""
    await ctx.info(f"Starting query: {query}")
    await ctx.report_progress(progress=0.5, total=1.0, message="Querying graph...")
    result = await run_query(query)
    return result
```

## 3. Transport: Streamable HTTP (for remote network access)

For a server that remote agents connect to over the network, use **Streamable HTTP** transport. This is the recommended transport for production deployments, replacing the older SSE transport.

### How to run with HTTP transport

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("kb-graph")

# ... define tools ...

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
```

### Transport comparison

| Transport | Use case | How to run |
|-----------|----------|------------|
| **stdio** (default) | Local-only, Claude Desktop spawns the process | `mcp.run()` or `mcp.run(transport="stdio")` |
| **streamable-http** | Remote/network access, multiple concurrent clients | `mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)` |
| **sse** (deprecated) | Legacy remote access | `mcp.run(transport="sse", host="0.0.0.0", port=8000)` |

### Endpoint

When running with HTTP transport, the server exposes a single endpoint at:
```
http://<host>:<port>/mcp
```

All MCP JSON-RPC communication goes through this `/mcp` endpoint. It supports both immediate JSON responses and Server-Sent Events for long-running operations.

### Async alternative

For applications already in an async context:

```python
async def main():
    await mcp.run_async(transport="streamable-http", host="0.0.0.0", port=8000)
```

## 4. Minimal Working MCP Server

Here is a complete, runnable example:

```python
"""Minimal MCP server example."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("demo-server")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@mcp.tool()
def greet(name: str) -> str:
    """Greet someone by name."""
    return f"Hello, {name}!"

if __name__ == "__main__":
    # For local testing via stdio:
    # mcp.run(transport="stdio")

    # For network access:
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
```

Run it:
```bash
pip install "mcp[cli]"
python server.py
```

The server is now reachable at `http://localhost:8000/mcp`.

## 5. How Agents Connect to a Remote MCP Server

### Claude Code

```bash
# Add an HTTP MCP server to Claude Code
claude mcp add --transport http kb-graph http://localhost:8000/mcp

# Or for a remote host:
claude mcp add --transport http kb-graph http://your-server:8000/mcp
```

This stores the config in `~/.claude.json`. You can also use `--scope project` to create a `.mcp.json` file in the project root that the whole team shares:

```bash
claude mcp add --transport http kb-graph --scope project http://localhost:8000/mcp
```

### .mcp.json format (for project-scoped sharing)

```json
{
  "mcpServers": {
    "kb-graph": {
      "type": "http",
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

### Claude Desktop (claude_desktop_config.json)

For stdio servers (Claude Desktop spawns the process):
```json
{
  "mcpServers": {
    "kb-graph": {
      "command": "python",
      "args": ["C:/work/kb-mcp-server/server/main.py"]
    }
  }
}
```

For remote HTTP servers, Claude Desktop uses `mcp-remote` as a bridge:
```json
{
  "mcpServers": {
    "kb-graph": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://your-server:8000/mcp"]
    }
  }
}
```

### URL format summary

| Client | Transport | URL / Config |
|--------|-----------|-------------|
| Claude Code | HTTP | `http://host:8000/mcp` |
| Claude Desktop | stdio | `command` + `args` (spawns process) |
| Claude Desktop | HTTP (via bridge) | `npx mcp-remote http://host:8000/mcp` |

## 6. Async and FalkorDB Integration

### Do tool handlers need to be async?

**No, but async is recommended.** The MCP SDK supports both sync and async tool handlers. However, since FalkorDB's Python client (`falkordb` package) supports async via `falkordb.asyncio`, using async handlers avoids blocking the event loop during database queries.

### FalkorDB async pattern

```python
import asyncio
from falkordb.asyncio import FalkorDB
from redis.asyncio import BlockingConnectionPool

# Create a connection pool (do this once at startup)
pool = BlockingConnectionPool(
    host="localhost",
    port=6379,
    max_connections=16,
    timeout=None,
    decode_responses=True
)
db = FalkorDB(connection_pool=pool)
graph = db.select_graph("knowledge")

# In a tool handler:
@mcp.tool()
async def search_features(query: str) -> str:
    """Search for features in the knowledge graph."""
    result = await graph.query(
        "MATCH (f:Feature) WHERE f.name CONTAINS $query RETURN f.name, f.description",
        {"query": query}
    )
    return format_results(result)
```

### Important: FalkorDB sync vs async

If you use the **synchronous** FalkorDB client (`from falkordb import FalkorDB`), you should either:
- Use sync tool handlers (the SDK runs them in a thread pool automatically), or
- Wrap sync calls with `asyncio.to_thread()` in async handlers

```python
# Option A: sync handler with sync FalkorDB (SDK handles threading)
@mcp.tool()
def search_features(query: str) -> str:
    result = graph.query("MATCH (f:Feature) RETURN f.name")
    return str(result.result_set)

# Option B: async handler wrapping sync FalkorDB
@mcp.tool()
async def search_features(query: str) -> str:
    result = await asyncio.to_thread(
        graph.query, "MATCH (f:Feature) RETURN f.name"
    )
    return str(result.result_set)
```

**Recommendation for our project**: Use the async FalkorDB client (`falkordb.asyncio`) with async tool handlers. This is the cleanest approach and avoids thread-pool overhead.

## 7. Proposed Project Structure

Based on this research, here is how `server/main.py` and `server/tools.py` should be structured:

### server/main.py

```python
"""KB MCP Server - serves knowledge graph data to Claude agents via MCP."""
import asyncio
import logging
import os

from mcp.server.fastmcp import FastMCP
from falkordb.asyncio import FalkorDB
from redis.asyncio import BlockingConnectionPool

# Import tool definitions (they register themselves on the mcp instance)
from server.tools import register_tools

logger = logging.getLogger(__name__)

def create_server() -> FastMCP:
    """Create and configure the MCP server."""
    mcp = FastMCP(
        name="kb-graph",
        # Optional: instructions help agents understand when to use this server
        instructions="Knowledge graph server for querying project documentation, features, technologies, and code patterns."
    )
    return mcp

async def create_db_connection() -> FalkorDB:
    """Create async FalkorDB connection."""
    host = os.getenv("FALKORDB_HOST", "localhost")
    port = int(os.getenv("FALKORDB_PORT", "6379"))
    pool = BlockingConnectionPool(
        host=host,
        port=port,
        max_connections=16,
        timeout=None,
        decode_responses=True
    )
    return FalkorDB(connection_pool=pool)

# Create server instance
mcp = create_server()

# Global reference to the database (initialized on first use)
_db: FalkorDB | None = None
_graph = None

async def get_graph():
    """Lazy-initialize and return the graph connection."""
    global _db, _graph
    if _graph is None:
        _db = await create_db_connection()
        graph_name = os.getenv("FALKORDB_GRAPH", "knowledge")
        _graph = _db.select_graph(graph_name)
    return _graph

# Register all tools
register_tools(mcp, get_graph)

if __name__ == "__main__":
    transport = os.getenv("MCP_TRANSPORT", "streamable-http")
    host = os.getenv("MCP_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_PORT", "8000"))

    if transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="streamable-http", host=host, port=port)
```

### server/tools.py

```python
"""MCP tool definitions for the KB knowledge graph server."""
from typing import Callable, Awaitable
from mcp.server.fastmcp import FastMCP


def register_tools(mcp: FastMCP, get_graph: Callable[[], Awaitable]) -> None:
    """Register all MCP tools on the server instance."""

    @mcp.tool()
    async def search_nodes(query: str, node_type: str = "") -> str:
        """Search the knowledge graph for nodes by name or description.

        Args:
            query: Search term to match against node names and descriptions.
            node_type: Optional filter by node type (Feature, Technology, Project, Language, etc.)
        """
        graph = await get_graph()
        if node_type:
            cypher = (
                f"MATCH (n:{node_type}) "
                "WHERE toLower(n.name) CONTAINS toLower($query) "
                "RETURN n.name, n.description, labels(n) AS types "
                "LIMIT 20"
            )
        else:
            cypher = (
                "MATCH (n) "
                "WHERE toLower(n.name) CONTAINS toLower($query) "
                "RETURN n.name, n.description, labels(n) AS types "
                "LIMIT 20"
            )
        result = await graph.query(cypher, {"query": query})
        if not result.result_set:
            return f"No nodes found matching '{query}'."
        lines = []
        for row in result.result_set:
            name, desc, types = row[0], row[1], row[2]
            lines.append(f"- [{', '.join(types)}] {name}: {desc or '(no description)'}")
        return "\n".join(lines)

    @mcp.tool()
    async def get_node_details(name: str) -> str:
        """Get full details about a specific node in the knowledge graph.

        Args:
            name: The exact name of the node to look up.
        """
        graph = await get_graph()
        cypher = (
            "MATCH (n {name: $name}) "
            "OPTIONAL MATCH (n)-[r]->(related) "
            "RETURN n, labels(n) AS types, collect({rel: type(r), target: related.name, target_type: labels(related)}) AS relationships"
        )
        result = await graph.query(cypher, {"name": name})
        if not result.result_set:
            return f"Node '{name}' not found."
        row = result.result_set[0]
        node, types, rels = row[0], row[1], row[2]
        lines = [f"# {name}", f"Type: {', '.join(types)}"]
        if hasattr(node, 'properties'):
            for k, v in node.properties.items():
                if k != 'name':
                    lines.append(f"{k}: {v}")
        if rels and rels[0].get("target"):
            lines.append("\n## Relationships")
            for r in rels:
                if r.get("target"):
                    lines.append(f"- --[{r['rel']}]--> {r['target']} ({', '.join(r.get('target_type', []))})")
        return "\n".join(lines)

    @mcp.tool()
    async def find_path(from_node: str, to_node: str) -> str:
        """Find the shortest path between two nodes in the knowledge graph.

        Args:
            from_node: Name of the starting node.
            to_node: Name of the destination node.
        """
        graph = await get_graph()
        cypher = (
            "MATCH (a {name: $from_name}), (b {name: $to_name}), "
            "p = shortestPath((a)-[*..6]-(b)) "
            "RETURN [n IN nodes(p) | n.name] AS path, "
            "[r IN relationships(p) | type(r)] AS rels"
        )
        result = await graph.query(cypher, {"from_name": from_node, "to_name": to_node})
        if not result.result_set:
            return f"No path found between '{from_node}' and '{to_node}'."
        path_nodes = result.result_set[0][0]
        path_rels = result.result_set[0][1]
        parts = []
        for i, node_name in enumerate(path_nodes):
            parts.append(node_name)
            if i < len(path_rels):
                parts.append(f"--[{path_rels[i]}]-->")
        return " ".join(parts)

    @mcp.tool()
    async def list_node_types() -> str:
        """List all node types (labels) in the knowledge graph and their counts."""
        graph = await get_graph()
        cypher = (
            "MATCH (n) "
            "RETURN labels(n) AS types, count(n) AS count "
            "ORDER BY count DESC"
        )
        result = await graph.query(cypher)
        if not result.result_set:
            return "No nodes found in the graph."
        lines = ["# Node Types in Knowledge Graph", ""]
        for row in result.result_set:
            types, count = row[0], row[1]
            lines.append(f"- {', '.join(types)}: {count} nodes")
        return "\n".join(lines)

    @mcp.tool()
    async def query_technologies_for_feature(feature_name: str) -> str:
        """Find which technologies implement a given feature.

        Args:
            feature_name: Name of the feature to look up (e.g., 'authentication', 'data-streaming').
        """
        graph = await get_graph()
        cypher = (
            "MATCH (f:Feature {name: $name})<-[:IMPLEMENTS]-(t:Technology) "
            "RETURN t.name, t.description"
        )
        result = await graph.query(cypher, {"name": feature_name})
        if not result.result_set:
            return f"No technologies found for feature '{feature_name}'."
        lines = [f"# Technologies implementing '{feature_name}'", ""]
        for row in result.result_set:
            lines.append(f"- **{row[0]}**: {row[1] or '(no description)'}")
        return "\n".join(lines)

    @mcp.tool()
    async def get_project_overview(project_name: str) -> str:
        """Get a full overview of a project: its features, technologies, and code snippets.

        Args:
            project_name: Name of the project to look up.
        """
        graph = await get_graph()
        cypher = (
            "MATCH (p:Project {name: $name}) "
            "OPTIONAL MATCH (p)-[:HAS_FEATURE]->(f:Feature) "
            "OPTIONAL MATCH (p)-[:USES_TECHNOLOGY]->(t:Technology) "
            "RETURN p.name, p.description, "
            "collect(DISTINCT f.name) AS features, "
            "collect(DISTINCT t.name) AS technologies"
        )
        result = await graph.query(cypher, {"name": project_name})
        if not result.result_set:
            return f"Project '{project_name}' not found."
        row = result.result_set[0]
        name, desc, features, techs = row[0], row[1], row[2], row[3]
        lines = [f"# {name}", desc or "(no description)", ""]
        if features:
            lines.append("## Features")
            for f in features:
                lines.append(f"- {f}")
            lines.append("")
        if techs:
            lines.append("## Technologies")
            for t in techs:
                lines.append(f"- {t}")
        return "\n".join(lines)
```

## 8. Running and Connecting

### Development (stdio, local testing)

```bash
# Run with stdio transport for local testing with Claude Desktop
MCP_TRANSPORT=stdio python -m server.main
```

### Production (HTTP, remote access)

```bash
# Run with HTTP transport on port 8000
python -m server.main
# Server starts at http://0.0.0.0:8000/mcp

# Or with custom settings:
MCP_HOST=0.0.0.0 MCP_PORT=9000 python -m server.main
```

### Connecting Claude Code

```bash
# Add the server (local development)
claude mcp add --transport http kb-graph http://localhost:8000/mcp

# For team sharing, use project scope to create .mcp.json:
claude mcp add --transport http kb-graph --scope project http://localhost:8000/mcp
```

### Connecting Claude Desktop

Add to `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "kb-graph": {
      "command": "python",
      "args": ["-m", "server.main"],
      "env": {
        "MCP_TRANSPORT": "stdio",
        "FALKORDB_HOST": "localhost",
        "FALKORDB_PORT": "6379",
        "FALKORDB_GRAPH": "knowledge"
      }
    }
  }
}
```

## 9. Dependencies for pyproject.toml

```toml
[project]
dependencies = [
    "mcp[cli]>=1.26.0",
    "falkordb>=1.0.0",
    "redis>=5.0.0",  # needed for redis.asyncio used by falkordb async
]
```

## 10. Key Gotchas

1. **STDIO logging**: When using stdio transport, NEVER use `print()` -- it corrupts JSON-RPC. Use `logging` (writes to stderr) or `print(..., file=sys.stderr)`.
2. **SSE is deprecated**: Use `streamable-http` for all new remote servers. SSE is kept only for legacy compatibility.
3. **The endpoint is /mcp**: The streamable HTTP transport serves at `http://host:port/mcp`, not the root `/`.
4. **Tool names come from function names**: Choose descriptive snake_case function names since agents see them directly.
5. **Docstrings matter**: The tool description shown to agents comes from the function's docstring. Write clear, actionable descriptions.
6. **Type hints matter**: They become the JSON Schema that validates agent inputs. Use precise types.
7. **FalkorDB async requires redis.asyncio**: The `falkordb.asyncio` module depends on `redis.asyncio.BlockingConnectionPool` for connection pooling.

## Sources

- https://github.com/modelcontextprotocol/python-sdk - Official Python SDK repository
- https://pypi.org/project/mcp/ - PyPI package page (v1.26.0)
- https://modelcontextprotocol.io/docs/develop/build-server - Official build-a-server tutorial
- https://gofastmcp.com/deployment/running-server - FastMCP deployment/transport docs
- https://code.claude.com/docs/en/mcp - Claude Code MCP integration docs
- https://github.com/FalkorDB/falkordb-py - FalkorDB Python client (async support)
