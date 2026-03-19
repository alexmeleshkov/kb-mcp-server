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
- Our MCP server exposes 5 tools: `kb_schema`, `kb_query`, `kb_search`, `kb_snippet`, `kb_read_entity`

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
Project source code        ← Any project to document
  (e.g. docs/to scan/my-project/)

          ↓  (/scan skill — 5 agents generate KB files)

kb-mcp-server/kb/         ← KB content files (this repo)
  projects/*/meta.yaml    ← Project metadata (uses, has)
  features/*.md           ← Feature documentation
  technologies/*.md       ← Technology documentation
  languages/*/snippets/   ← Code snippets

          ↓  (import pipeline reads KB files)

kb-mcp-server/import/     ← Parses KB files → populates FalkorDB

          ↓  (FalkorDB deployed on Hetzner)

FalkorDB (Hetzner VPS)    ← The live knowledge graph
  Nodes: Project, Feature, Technology, Language, Snippet, Detail
  Edges: HAS, USES, KNOWS, ABOUT

          ↓  (MCP protocol over network)

Claude Agents             ← Query the graph via MCP tools
  kb_schema, kb_query, kb_search, kb_snippet, kb_read_entity
```

---

## Knowledge Graph Schema

Source of truth: `import/schema.py`. All nodes, edges, and properties are defined there.

### Nodes

```
Project      { id, name, description, status, architecture_pattern, content }
Feature      { id, name, type, description, category, content }  # type: 'backend' | 'ui'
Technology   { id, name, description, category, website, content }
Language     { id, name, version }
Snippet      { id, title, language_id, technology_id, feature_pattern, difficulty, content }
Detail       { id, entity_type, entity_id, project_id, content }  # per-project implementation details
BusinessGoal { id, name, description, status, priority }
Person       { id, name, role, team }
```

### Relationships

```
(Project)    -[:USES]->   (Technology)         # from meta.yaml uses:
(Project)    -[:HAS]->    (Feature|Language|Detail)  # from meta.yaml has:
(Feature)    -[:USES]->   (Technology)         # from **uses**: in feature .md
(Technology) -[:HAS]->    (Snippet)            # from snippet technology field
(Language)   -[:HAS]->    (Snippet)            # from snippet directory structure
(Person)     -[:KNOWS]->  (Technology|Language) # from person YAML
(Detail)     -[:ABOUT]->  (Technology|Feature) # links detail to its entity
```

### Example Multi-Hop Query

"What code snippets exist for technologies used by a project?"

```cypher
MATCH (p:Project {id: 'my-project'})-[:USES]->(t:Technology)-[:HAS]->(s:Snippet)
RETURN t.name, s.title, s.content
```

This is impossible with flat files. This is the value of the graph.

---

## Repository Structure

```
kb-mcp-server/
├── CLAUDE.md                  ← You are here
├── requirements.txt
├── .env.example               ← Environment variable template
├── kb.sh                      ← Local stack manager (start/stop/import)
├── embeddings.py              ← Shared OpenAI embedding utility
│
├── import/                    ← KB import pipeline
│   ├── __init__.py
│   ├── config.py              ← Environment-based configuration
│   ├── connection.py          ← FalkorDB connection factory
│   ├── parser.py              ← Reads KB markdown/yaml files into dataclasses
│   ├── importer.py            ← Writes nodes/relationships to FalkorDB
│   ├── schema.py              ← Graph schema definitions (SOURCE OF TRUTH)
│   └── run_import.py          ← CLI entry point: python -m import.run_import
│
├── server/                    ← MCP server
│   ├── __init__.py
│   ├── main.py                ← Server entry point (HTTP or stdio transport)
│   ├── tools.py               ← MCP tool definitions (5 tools)
│   └── queries.py             ← FalkorDB query logic (called by tools)
│
├── deploy/                    ← Deployment configuration
│   └── docker-compose.yml     ← FalkorDB + browser
│
├── kb/                        ← KB content files (populated by /scan)
│
├── kb-templates/              ← Templates for KB files (read-only)
│
├── scripts/kb/                ← Utilities for KB scanning
│   ├── file_discovery.py      ← Language-agnostic file classifier
│   ├── validate_scan.py       ← Validates meta.yaml entity IDs
│   └── generate_link_files.py ← Generates tech.md, features.md, etc.
│
└── tests/
    ├── test_parser.py         ← Verify parser reads KB files correctly
    └── test_importer.py       ← Verify import pipeline + graph queries
```

---

## Source KB Location

The KB files live in `./kb/` within this repository, populated by the `/scan` skill.
The import pipeline reads from `KB_SOURCE_PATH` (default: `./kb`).

The config.py fallback path `../ai-knowledge-db/docs/kb/` exists for the case when
KB files live in a sibling repository instead.

---

## Environment Variables

```bash
# FalkorDB connection
FALKORDB_HOST=localhost          # or Hetzner VPS IP in production
FALKORDB_PORT=6379
FALKORDB_PASSWORD=               # set in production

# Import config
KB_SOURCE_PATH=./kb
GRAPH_NAME=knowledge_base

# MCP server
MCP_HOST=0.0.0.0
MCP_PORT=8000

# OpenAI (semantic search embeddings)
OPENAI_API_KEY=sk-proj-...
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

## KB Scanning Agents

Defined in `.claude/agents/` and orchestrated by `.claude/skills/scan/SKILL.md`:

| Agent | Role |
|-------|------|
| `kb-scanner-writer` | Phase 1: reads ALL source files, builds entity-checklist.json, writes project docs |
| `kb-entity-writer` | Phase 2: creates/updates technology, feature, language files (3 parallel instances) |
| `kb-snippet-writer` | Phase 2: extracts code snippets |
| `kb-pattern-miner` | Phase 2: discovers reusable patterns (background) |
| `kb-validator` | Phase 3: validates all output, flags issues for re-run |

---

## Key Rules for All Agents

1. **Never overwrite a file you didn't create** — always read it first and check git status before writing. If a file already exists and was written by another agent, append or edit only what you need to change, do not replace the whole file.
2. **Write Python 3.11+** — use type hints, no legacy code
3. **All code comments and docs in English**
4. **Keep import/ and server/ separate** — they are independent concerns
5. **No hardcoded paths** — use environment variables from `.env`
6. **Schema source of truth is `import/schema.py`** — all other references must match

---

## Reference Links

- FalkorDB docs: https://docs.falkordb.com
- FalkorDB Python client: https://github.com/FalkorDB/falkordb-py
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Hetzner Cloud: https://www.hetzner.com/cloud
- Cypher query language: https://neo4j.com/docs/cypher-manual/current/
