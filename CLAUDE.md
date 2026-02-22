# CLAUDE.md

This file provides guidance to Claude Code and all agents working in this repository.

---

## What This Project Is

**`kb-mcp-server`** is the network service layer for the AI Knowledge Base.

It has two jobs:
1. **Import** — reads the KB files from `ai-knowledge-db` and loads them into FalkorDB as a graph
2. **Serve** — exposes an MCP server so Claude agents can query the knowledge graph

This is a **backend Python service**. It is not a UI. It has no frontend.

---

## Why This Exists (The Business Goal)

The `ai-knowledge-db` repository stores knowledge about projects, features, technologies, and code patterns as markdown/yaml files. That works for a human reading files, but it does not work for agents at scale.

**The actual requirement:**
- Dozens of agents running concurrently, from different locations
- All agents need to query the same KB
- Agents need graph traversal ("what technologies implement this feature?"), not just file reads

**The decision (from 3-phase research, Feb 2026):**
- Local file-based solutions (Obsidian, Basic Memory) scored 0/100 on "centralized deployment" (25% weight) → eliminated
- **FalkorDB + GraphRAG on Hetzner = winner** (score 4.69/5)
- Cost: $8.50/month for a Hetzner CPX21 VPS = $0.09/agent at 100 agents
- 47-176x cheaper than managed cloud graph DB services

**The file-based KB in `ai-knowledge-db` is scaffolding. FalkorDB is the real KB.**

---

## Tech Stack

### FalkorDB
- Graph database built on Redis (uses Redis protocol, port 6379)
- Supports Cypher query language (similar to SQL but for graphs)
- **Why not Neo4j:** FalkorDB is 6-10x faster, Redis-compatible, and $8.50/month self-hosted vs Neo4j's $65+/month
- Docker image: `falkordb/falkordb:latest`

### FalkorDB Python Client (raw)
- Thin Redis protocol wrapper, stable API: `query()`, `ro_query()`, `select_graph()`
- Version: v1.6.0 (Feb 2026), async support
- **We use the raw client, NOT the GraphRAG-SDK**
- Reason: our KB is already structured data — the GraphRAG SDK is designed for unstructured documents and requires LLM API calls for ingestion (wasteful, costly, non-deterministic). Raw Cypher gives us full control.
- FalkorDB natively supports vector indexes for hybrid graph+semantic search — this is a DB feature, no SDK needed

### MCP (Model Context Protocol)
- Protocol by Anthropic for connecting tools to Claude agents
- The MCP server exposes "tools" (functions) that Claude can call
- Python SDK: `mcp` package
- Our MCP server will expose tools like: `search_kb`, `find_projects_by_technology`, `get_feature_details`, etc.

### Python
- Primary language for everything in this repo
- Version: 3.11+
- Package manager: `pip` with `requirements.txt`

### Hetzner CPX21 (Deployment Target)
- 3 vCPU, 4GB RAM, 80GB SSD
- Location: choose closest to your region
- Cost: ~$8.50/month
- OS: Ubuntu 22.04 LTS
- FalkorDB runs in Docker on this VPS

---

## Architecture

```
ai-knowledge-db/          ← Source of truth for KB content (separate repo)
  docs/kb/
    projects/*/meta.yaml  ← Project metadata (technologies, capabilities)
    features/*.md         ← Abstract feature documentation
    technologies/*.md     ← Technology implementation guides
    languages/*/snippets/ ← Code examples

          ↓  (import pipeline reads these files)

kb-mcp-server/            ← This repo
  import/                 ← Reads KB files → populates FalkorDB
  server/                 ← MCP server → agents query FalkorDB

          ↓  (FalkorDB deployed on Hetzner)

FalkorDB (Hetzner VPS)    ← The live knowledge graph
  Graph nodes: Project, Feature, Technology, Language, Snippet
  Graph edges: USES, IMPLEMENTS, HAS_SNIPPET, etc.

          ↓  (MCP protocol over network)

Claude Agents             ← Query the graph via MCP tools
  user-guide agent
  gen-coordinator agent
  future agents...
```

---

## Knowledge Graph Schema

The KB entities map to graph nodes. This is the **target schema** — implement it exactly.

### Nodes

```
Project     { id, name, description, status, architecture_pattern }
Feature     { id, name, type }          # type: 'backend' | 'ui'
Technology  { id, name, description }
Language    { id, name }                # python, typescript, css
Snippet     { id, title, content }
Capability  { id, name }               # what a project "does" (e.g. jwt-authentication)
Insight     { id, title, content, project_id }
```

### Relationships

```
(Project)    -[:USES]->          (Technology)
(Project)    -[:IMPLEMENTS]->    (Capability)
(Capability) -[:MAPS_TO]->       (Feature)
(Feature)    -[:IMPLEMENTED_WITH]-> (Technology)
(Snippet)    -[:DEMONSTRATES]->  (Technology)
(Snippet)    -[:WRITTEN_IN]->    (Language)
(Project)    -[:HAS_INSIGHT]->   (Insight)
```

### Example Multi-Hop Query

"What code snippets exist for technologies used by the db-chat-nl-master project?"

```cypher
MATCH (p:Project {id: 'db-chat-nl-master'})-[:USES]->(t:Technology)<-[:DEMONSTRATES]-(s:Snippet)
RETURN t.name, s.title, s.content
```

This is impossible with flat files. This is the value of the graph.

---

## Repository Structure

```
kb-mcp-server/
├── CLAUDE.md                  ← You are here
├── README.md
├── requirements.txt
├── .env.example               ← Environment variable template
│
├── import/                    ← KB import pipeline
│   ├── __init__.py
│   ├── parser.py              ← Reads ai-knowledge-db markdown/yaml files
│   ├── importer.py            ← Writes nodes/relationships to FalkorDB
│   ├── schema.py              ← Graph schema definitions (node/edge types)
│   └── run_import.py          ← CLI entry point: python -m import.run_import
│
├── server/                    ← MCP server
│   ├── __init__.py
│   ├── main.py                ← Server entry point
│   ├── tools.py               ← MCP tool definitions (what agents can call)
│   └── queries.py             ← FalkorDB query logic (called by tools)
│
├── deploy/                    ← Deployment configuration
│   ├── docker-compose.yml     ← FalkorDB + MCP server together
│   ├── Dockerfile             ← For the MCP server itself
│   └── setup-hetzner.md       ← Step-by-step Hetzner VPS setup guide
│
└── tests/
    ├── test_import.py         ← Verify import pipeline works
    ├── test_queries.py        ← Verify graph queries return correct results
    └── test_mcp_tools.py      ← Verify MCP tools work end-to-end
```

---

## Source KB Location

The KB files to import live in the sibling repository:

```
../ai-knowledge-db/docs/kb/
```

When running locally, the import pipeline reads from this relative path.
When running in production (Hetzner), the import pipeline either:
- Clones `ai-knowledge-db` as part of a deployment step, or
- Is triggered manually when the KB is updated

**For now: local path `../ai-knowledge-db/docs/kb/` is the source.**

---

## Environment Variables

```bash
# FalkorDB connection
FALKORDB_HOST=localhost          # or Hetzner VPS IP in production
FALKORDB_PORT=6379
FALKORDB_PASSWORD=               # set in production

# Import config
KB_SOURCE_PATH=../ai-knowledge-db/docs/kb
GRAPH_NAME=knowledge_base

# MCP server
MCP_SERVER_HOST=0.0.0.0
MCP_SERVER_PORT=8000
```

---

## Build Order (What to Build First)

This is the correct sequence. Do not skip steps.

```
Step 1: Local FalkorDB running (Docker)
         ↓ can connect and run queries
Step 2: Graph schema created in FalkorDB
         ↓ nodes and relationships exist
Step 3: Import pipeline reads KB files and populates graph
         ↓ real data is in the graph
Step 4: Verify data with test queries
         ↓ multi-hop queries return correct results
Step 5: MCP server exposes query tools
         ↓ agents can call tools and get KB answers
Step 6: Deploy to Hetzner
         ↓ live, accessible from anywhere
Step 7: Update ai-knowledge-db agents to use MCP server
```

---

## Agent Team

This project uses specialized agents for different parts of the work.

### Available Agents (use via Task tool)

| Agent | Type | Use For |
|-------|------|---------|
| `dev-architect` | dev-architect | Schema design, acceptance criteria, reviewing work |
| `gen-backend` | gen-backend | Writing Python code (import pipeline, MCP server) |
| `gen-validator` | gen-validator | Running tests, validating correctness |
| `Bash` | Bash | Docker commands, git, infrastructure setup |

### Custom Agents (defined in `.claude/agents/`)

To be created as the project evolves:
- `kb-importer` — specializes in the import pipeline logic
- `falkordb-query` — specializes in writing FalkorDB Cypher queries

### Workflow

```
dev-architect designs → gen-backend implements → gen-validator tests → Bash deploys
```

---

## Key Rules for All Agents

1. **Never modify files in `../ai-knowledge-db/`** — that is a read-only source
2. **Never overwrite a file you didn't create** — always read it first and check git status before writing. If a file already exists and was written by another agent, append or edit only what you need to change, do not replace the whole file.
2. **Write Python 3.11+** — use type hints, no legacy code
3. **All code comments and docs in English**
4. **Use GraphRAG SDK for ingestion** — don't write raw ingestion code if the SDK handles it
5. **Keep import/ and server/ separate** — they are independent concerns
6. **No hardcoded paths** — use environment variables from `.env`

---

## Reference Links

- FalkorDB docs: https://docs.falkordb.com
- FalkorDB GraphRAG SDK: https://github.com/FalkorDB/GraphRAG-SDK
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Hetzner Cloud: https://www.hetzner.com/cloud
- Cypher query language: https://neo4j.com/docs/cypher-manual/current/
