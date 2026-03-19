"""
KB MCP Server — serves knowledge graph data to Claude agents via MCP.

Exposes 7 tools for querying projects, features, technologies, and code
snippets stored in FalkorDB.

Usage:
    python -m server.main                     # HTTP on port 8000 (default)
    MCP_TRANSPORT=stdio python -m server.main # stdio (Claude Desktop)
    MCP_PORT=9000 python -m server.main       # custom port

Connect with Claude Code:
    claude mcp add --transport http kb-graph http://localhost:8000/mcp
"""
import importlib.util
import logging
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Register import/ directory under the alias 'import_'.
# The directory name 'import' is a reserved Python keyword and cannot be
# imported directly. This must run before any server.* imports that call
# get_graph() from import_.connection.
# ---------------------------------------------------------------------------
_IMPORT_DIR = Path(__file__).parent.parent / "import"
_pkg_spec = importlib.util.spec_from_file_location(
    "import_",
    _IMPORT_DIR / "__init__.py",
    submodule_search_locations=[str(_IMPORT_DIR)],
)
_pkg = importlib.util.module_from_spec(_pkg_spec)
sys.modules["import_"] = _pkg

for _stem in ("config", "connection", "schema", "parser", "importer"):
    _mod_name = f"import_.{_stem}"
    _spec = importlib.util.spec_from_file_location(_mod_name, _IMPORT_DIR / f"{_stem}.py")
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[_mod_name] = _mod
    _spec.loader.exec_module(_mod)
    setattr(_pkg, _stem, _mod)

# ---------------------------------------------------------------------------
# MCP server setup
# host and port are FastMCP constructor params (not run() params) in mcp 1.26+
# ---------------------------------------------------------------------------
transport = os.getenv("MCP_TRANSPORT", "streamable-http")
host = os.getenv("MCP_HOST", "0.0.0.0")
port = int(os.getenv("MCP_PORT", "8000"))

from mcp.server.fastmcp import FastMCP
from server.tools import register_tools

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="kb-graph",
    instructions=(
        "Knowledge graph server for the AI Knowledge Base. "
        "Query projects, features, technologies, and code snippets stored in FalkorDB. "
        "Use kb_search for semantic discovery, kb_query for Cypher traversals, "
        "kb_read_entity to get detailed content for a Technology/Feature/Project "
        "(optionally scoped to a specific project), and kb_snippet for code examples."
    ),
    host=host,
    port=port,
)

register_tools(mcp)

if __name__ == "__main__":
    if transport == "stdio":
        logger.info("Starting MCP server (stdio transport)")
        mcp.run(transport="stdio")
    else:
        logger.info("Starting MCP server at http://%s:%d/mcp", host, port)
        mcp.run(transport="streamable-http")
