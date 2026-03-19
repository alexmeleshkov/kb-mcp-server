# kb-mcp-server

Knowledge base backend: FalkorDB graph database + MCP server for Claude agents.

**What it does:**
- Scans project repositories and populates a knowledge base (kb/ directory)
- Imports KB into FalkorDB (graph database)
- Exposes 5 MCP tools so Claude agents can query the graph: `kb_schema`, `kb_query`, `kb_search`, `kb_snippet`, `kb_read_entity`

## Quick Start

### Prerequisites
- Docker + Docker Compose
- Python 3.11+
- OpenAI API key (for semantic search embeddings)

### Local Development

```bash
# 1. Set up environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Start FalkorDB
./kb.sh start
# Runs: FalkorDB (port 6379) + FalkorDB Browser (http://localhost:3000)

# 4. Import KB into graph
./kb.sh import
# Reads from ./kb/ and populates FalkorDB

# 5. Start MCP server
python -m server.main
# HTTP server on http://localhost:8000/mcp
# Or use MCP_TRANSPORT=stdio for Claude Desktop
```

### kb.sh Commands

```bash
./kb.sh start              # Start all services (FalkorDB + MCP server)
./kb.sh stop               # Stop all services
./kb.sh status             # Show service status
./kb.sh setup              # Install Python dependencies
./kb.sh import             # Import KB into FalkorDB (incremental)
./kb.sh import --drop      # Re-import from scratch (clears graph)
./kb.sh logs [service]     # Tail logs (falkordb | mcp | all)
```

## Usage

### Scan a Project

```bash
/scan my-project-path
```

Generates KB files in `./kb/`:
- `projects/<id>/` — project metadata + architecture
- `technologies/*.md` — technology docs
- `features/*.md` — feature docs
- `languages/*/snippets/*.md` — code examples

Uses 5 agents + checklist contract (see `.claude/agents/kb-*.md`).

### Query the Graph

Via MCP tools (in Claude or programmatically):

```cypher
# What technologies does a project use?
MATCH (p:Project {id: 'my-project'})-[:USES]->(t:Technology)
RETURN t.id, t.name

# What code snippets exist for a technology?
MATCH (t:Technology {id: 'fastapi'})-[:HAS]->(s:Snippet)
RETURN s.id, s.title

# Multi-hop: snippets for techs used by a project?
MATCH (p:Project {id: 'my-project'})-[:USES]->(t:Technology)-[:HAS]->(s:Snippet)
RETURN t.name, s.title
```

### Semantic Search

```
"user authentication patterns"
```

Returns semantically similar Projects, Technologies, Features, Snippets (via OpenAI embeddings).

## Architecture

```
Project source code
        ↓
   /scan skill (5 agents)
        ↓
    ./kb/ files
        ↓
  import pipeline
        ↓
FalkorDB graph ← MCP server ← Claude agents
```

**Graph schema** (see `import/schema.py`):
- **Nodes**: Project, Feature, Technology, Language, Snippet, Detail, Person, BusinessGoal
- **Edges**: HAS, USES, KNOWS, ABOUT

## Testing

```bash
# Parse KB files
pytest tests/test_parser.py -v

# Test import pipeline + graph queries
pytest tests/test_importer.py -v
```

Requires FalkorDB running (`./kb.sh start`).

## Development

Key files:
- `CLAUDE.md` — project guidelines, schema definition
- `import/schema.py` — graph schema (source of truth)
- `import/parser.py` — reads KB files → dataclasses
- `import/importer.py` — writes nodes/edges to FalkorDB
- `server/tools.py` — 5 MCP tools
- `server/queries.py` — Cypher query functions

Before modifying schema or tools, read `CLAUDE.md` and `import/schema.py`.

## Deployment

Target: Hetzner CPX21 ($8.50/month)

```bash
docker-compose up -d
# Runs FalkorDB + MCP server on a VPS
```

(Detailed setup guide TBD)

## Cost

- **FalkorDB**: ~$8.50/month on Hetzner CPX21 (self-hosted)
- **OpenAI embeddings**: ~$0.02 per 1M tokens (optional, for semantic search)
- **MCP server**: free (just Python on the same VPS)

## References

- FalkorDB: https://docs.falkordb.com
- MCP: https://spec.modelcontextprotocol.io
- Cypher: https://neo4j.com/docs/cypher-manual/current/
