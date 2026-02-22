# FalkorDB GraphRAG SDK Research

> Research date: 2026-02-22
> SDK version examined: v0.8.1 (latest release, Sept 2024)
> Raw client version: falkordb-py v1.6.0 (Feb 2026)

---

## Verdict: Use the SDK or Raw Client?

**Recommendation: Use the raw `falkordb` Python client with Cypher queries. Do NOT use `graphrag_sdk` for our use case.**

### Reasoning

1. **Our data is already structured.** The GraphRAG-SDK is designed to ingest *unstructured* documents (PDFs, web pages, text files) and use an LLM to extract entities/relationships. Our KB is a well-defined knowledge graph with known entity types (features, technologies, projects, languages, etc.) and explicit relationships. Feeding structured markdown through an LLM to "discover" an ontology we already know is wasteful, slow, and error-prone.

2. **SDK maturity is low.** Last release was Sept 2024 (v0.8.1). There are 19 open issues including bugs in edge insertion validation, JSONL loader failures, broken automatic ontology creation, and relationship property problems in Cypher queries. The release cadence is irregular.

3. **SDK adds unnecessary LLM dependency for ingestion.** Every `process_sources()` call requires an LLM API key and makes LLM calls to parse documents. We don't want ingestion to depend on OpenAI/Gemini availability or cost. With the raw client, we control exactly what goes into the graph.

4. **SDK's query path is valuable but we can replicate it.** The SDK's `chat_session()` converts natural language to Cypher via LLM -- this is useful, but we can implement this ourselves in our MCP server with better control over prompts and the ontology context we pass to the LLM.

5. **Vector search is a FalkorDB-native feature**, not an SDK feature. We can use it directly via Cypher regardless of which client we use.

### What we SHOULD use from the SDK ecosystem

| Component | Use? | Why |
|-----------|------|-----|
| `falkordb` (raw client) | YES | Direct Cypher queries, full control, stable (v1.6.0) |
| `graphrag_sdk` | NO | Over-engineered for structured data, immature |
| FalkorDB vector indexes | YES | Native Cypher feature, works with raw client |
| SDK's NL-to-Cypher pattern | STEAL THE IDEA | Implement ourselves in MCP server with our own ontology prompt |

---

## 1. How Does Ingestion Work?

### GraphRAG-SDK Ingestion (NOT recommended for us)

The SDK ingestion is a 3-step LLM-driven pipeline:

**Step 1: Ontology Detection** -- LLM reads source documents and proposes entity types, relationship types, and properties.

```python
from graphrag_sdk.ontology import Ontology
from graphrag_sdk.source import URL
from graphrag_sdk.models.litellm import LiteModel

sources = [URL("https://example.com/page1"), URL("https://example.com/page2")]
model = LiteModel(model_name="openai/gpt-4.1")

# LLM analyzes sources and proposes schema -- REQUIRES LLM API CALL
ontology = Ontology.from_sources(sources=sources, model=model)
```

**Step 2: Knowledge Graph Population** -- LLM re-reads sources and extracts entities/relationships matching the ontology.

```python
from graphrag_sdk import KnowledgeGraph
from graphrag_sdk.model_config import KnowledgeGraphModelConfig

kg = KnowledgeGraph(
    name="my_graph",
    model_config=KnowledgeGraphModelConfig.with_model(model),
    ontology=ontology,
    host="localhost",
    port=6379,
)

# LLM extracts entities from sources -- MORE LLM API CALLS
kg.process_sources(sources)
```

**Step 3: Query** -- NL question -> LLM generates Cypher -> execute -> LLM formats answer.

```python
chat = kg.chat_session()
response = chat.send_message("Who directed The Matrix?")
print(response["response"])
```

### Supported Source Types

- `URL(url_string)` -- web pages
- `Source(file_path)` -- local files: PDF, CSV, JSONL, HTML, TEXT
- Markdown files: NOT explicitly listed as supported. Likely treated as TEXT, but this is undocumented and may lose structure.

### Key Gotcha: No Structured Data Ingestion Path

The SDK has NO way to say "here is a node with these properties, create it." Everything goes through LLM extraction. There is an open issue (#74) requesting structured data KG creation, still unresolved.

---

## 2. Raw Client Ingestion (RECOMMENDED for us)

With `falkordb` (raw client), we write Cypher directly:

```python
from falkordb import FalkorDB

db = FalkorDB(host="localhost", port=6379)
graph = db.select_graph("knowledge_base")

# Create nodes with full control
graph.query("""
    CREATE (f:Feature {
        id: 'authentication',
        name: 'Authentication',
        description: 'User identity verification and session management',
        type: 'backend'
    })
""")

# Create relationships explicitly
graph.query("""
    MATCH (f:Feature {id: 'authentication'})
    MATCH (t:Technology {id: 'jwt'})
    CREATE (f)-[:IMPLEMENTED_BY]->(t)
""")

# Parameterized queries (safe from injection)
graph.query(
    "CREATE (t:Technology {id: $id, name: $name, category: $cat})",
    params={"id": "jwt", "name": "JWT", "cat": "auth"}
)
```

### Key Raw Client API

```python
from falkordb import FalkorDB

db = FalkorDB(host="localhost", port=6379)
graph = db.select_graph("graph_name")

# Write query
result = graph.query("CREATE (n:Node {name: 'test'}) RETURN n")

# Read-only query (can be routed to replicas)
result = graph.ro_query("MATCH (n) RETURN n LIMIT 10")

# Access results
for row in result.result_set:
    print(row[0])  # Access by column index

# Graph management
graph.copy("backup_name")  # Clone graph
graph.delete()              # Drop graph
```

### Async Support

```python
from falkordb.asyncio import FalkorDB as AsyncFalkorDB

db = await AsyncFalkorDB(host="localhost", port=6379)
graph = db.select_graph("knowledge_base")
result = await graph.query("MATCH (n:Feature) RETURN n.name")
```

---

## 3. Query Methods for Graph Traversal

### Direct Cypher Queries (Raw Client)

```python
# Multi-hop traversal: Feature -> Technology -> Code Snippet
result = graph.ro_query("""
    MATCH (f:Feature {id: 'authentication'})
          -[:IMPLEMENTED_BY]->(t:Technology)
          -[:HAS_SNIPPET]->(s:Snippet)
    WHERE s.language = 'python'
    RETURN f.name, t.name, s.title, s.code
""")

# Find all technologies used by a project
result = graph.ro_query("""
    MATCH (p:Project {id: 'db-chat-nl-master'})
          -[:USES_TECHNOLOGY]->(t:Technology)
    RETURN t.name, t.category
""")

# Reverse lookup: which projects use a technology?
result = graph.ro_query("""
    MATCH (t:Technology {id: 'fastapi'})<-[:USES_TECHNOLOGY]-(p:Project)
    RETURN p.name, p.description
""")

# Path finding between entities
result = graph.ro_query("""
    MATCH path = shortestPath(
        (a:Feature {id: 'authentication'})-[*]-(b:Feature {id: 'data-streaming'})
    )
    RETURN [n IN nodes(path) | labels(n)[0] + ': ' + n.name] AS path
""")
```

### GraphRAG-SDK Chat Query (for reference -- we'll implement our own)

```python
# SDK approach: NL -> Cypher -> Result -> NL answer
chat = kg.chat_session()
response = chat.send_message("What technologies are used for authentication?")
# Internally: LLM generates Cypher, executes, LLM formats response
# response["response"] = "Authentication uses JWT and bcrypt..."
```

---

## 4. Hybrid Graph + Vector Search

FalkorDB natively supports vector indexes. This is a **database feature**, not an SDK feature, so it works with the raw client.

### Creating Vector Indexes

```cypher
-- Create vector index on Feature descriptions
CREATE VECTOR INDEX FOR (f:Feature) ON (f.embedding)
OPTIONS {dimension: 1536, similarityFunction: 'cosine'}

-- Create vector index on Technology docs
CREATE VECTOR INDEX FOR (t:Technology) ON (t.embedding)
OPTIONS {dimension: 1536, similarityFunction: 'cosine'}
```

### Storing Embeddings

```python
import openai

# Generate embedding
text = "User identity verification and session management"
embedding = openai.embeddings.create(
    model="text-embedding-3-small",
    input=text
).data[0].embedding

# Store as node property using vecf32()
graph.query(
    """
    MATCH (f:Feature {id: 'authentication'})
    SET f.embedding = vecf32($emb)
    """,
    params={"emb": embedding}
)
```

### Querying by Vector Similarity

```python
# Find similar features by embedding
query_embedding = get_embedding("How do I verify user identity?")

result = graph.ro_query(
    """
    CALL db.idx.vector.queryNodes('Feature', 'embedding', 5, vecf32($qemb))
    YIELD node, score
    RETURN node.id, node.name, node.description, score
    ORDER BY score DESC
    """,
    params={"qemb": query_embedding}
)
```

### Hybrid: Vector Search + Graph Traversal

This is the real power -- find nodes by semantic similarity, then traverse the graph:

```python
# Step 1: Vector search to find relevant features
# Step 2: Graph traversal to find related technologies and code
result = graph.ro_query(
    """
    CALL db.idx.vector.queryNodes('Feature', 'embedding', 3, vecf32($qemb))
    YIELD node AS feature, score
    WHERE score > 0.7
    MATCH (feature)-[:IMPLEMENTED_BY]->(t:Technology)
    OPTIONAL MATCH (t)-[:HAS_SNIPPET]->(s:Snippet {language: 'python'})
    RETURN feature.name, score, collect(t.name) AS technologies,
           collect(s.title) AS snippets
    ORDER BY score DESC
    """,
    params={"qemb": query_embedding}
)
```

### Vector Search Limitations

- Similarity functions: only `cosine` and `euclidean` supported
- No combined property + vector filtering in a single index scan (filter after)
- Memory: 1M vectors at 768 dimensions requires ~3GB RAM
- Returns approximate nearest neighbors (HNSW algorithm)
- HNSW tuning params: `M` (connections, default 16), `efConstruction` (build quality, default 200), `efRuntime` (query quality, default 10)

---

## 5. Exact Python Imports and Method Signatures

### What We Will Actually Use

```python
# === Raw FalkorDB Client (our primary tool) ===
from falkordb import FalkorDB

# Connection
db = FalkorDB(
    host: str = "localhost",
    port: int = 6379,
    username: str | None = None,
    password: str | None = None,
)

# Graph selection
graph = db.select_graph(graph_name: str)

# Query execution
result = graph.query(q: str, params: dict = None)
result = graph.ro_query(q: str, params: dict = None)

# Result access
result.result_set  # List[List[Any]] -- rows of columns

# Graph management
graph.copy(new_name: str)
graph.delete()
```

### What We Will NOT Use (SDK -- for reference only)

```python
# === GraphRAG SDK (NOT recommended for our use case) ===
from graphrag_sdk import KnowledgeGraph
from graphrag_sdk.ontology import Ontology
from graphrag_sdk.models.litellm import LiteModel
from graphrag_sdk.model_config import KnowledgeGraphModelConfig
from graphrag_sdk.source import URL
from graphrag_sdk.classes.source import Source
from graphrag_sdk.agent import KGAgent
from graphrag_sdk.orchestrator import Orchestrator

# Ontology creation
Ontology.from_sources(sources: list, model: LiteModel) -> Ontology
Ontology.from_kg_graph(graph) -> Ontology
Ontology.from_json(data: dict) -> Ontology
ontology.to_json() -> dict

# Knowledge graph
kg = KnowledgeGraph(
    name: str,
    model_config: KnowledgeGraphModelConfig,
    ontology: Ontology,
    host: str = "localhost",
    port: int = 6379,
    username: str | None = None,
    password: str | None = None,
    cypher_system_instruction: str | None = None,   # must include {ontology}
    qa_system_instruction: str | None = None,
    cypher_gen_prompt: str | None = None,            # must include {question}
    cypher_gen_prompt_history: str | None = None,    # must include {question}, {last_answer}
    qa_prompt: str | None = None,                    # must include {question}, {context}, {cypher}
)

kg.process_sources(sources: list) -> None
chat = kg.chat_session() -> ChatSession
response = chat.send_message(message: str) -> dict  # {"response": str}
```

---

## 6. Maturity Assessment

### GraphRAG-SDK (`graphrag_sdk`)

| Metric | Assessment |
|--------|------------|
| Latest version | v0.8.1 (Sept 2024) -- 5 months without release |
| Open issues | 19, including data corruption bugs |
| PyPI downloads | Low (niche package) |
| Release cadence | Irregular: clustered Dec 2023 - Mar 2024, then sporadic |
| Documentation | Basic README + official docs page, few examples |
| Test coverage | No CI coverage metrics (open issue #168) |
| Production users | Unknown, likely few |
| Breaking changes | v2 exists as separate repo, suggesting major rewrites |

**Notable open bugs:**
- #56: Bug in edge insertion validation
- #51: Relationship properties broken in Cypher queries
- #124: JSONL loader fails on small files
- #57: Automatic ontology creation not working well
- #53: Unclear error definitions
- #78: Failed tasks during KG creation

### Raw FalkorDB Client (`falkordb`)

| Metric | Assessment |
|--------|------------|
| Latest version | v1.6.0 (Feb 2026) -- actively maintained |
| Stars | 51 on GitHub |
| Protocol | Redis-based, mature protocol |
| API surface | Small, stable: query(), ro_query(), select_graph() |
| Async support | Yes, via falkordb.asyncio |
| Production ready | Yes -- thin client over Redis protocol |

### FalkorDB Server

| Metric | Assessment |
|--------|------------|
| Performance | Sub-10ms queries, GraphBLAS sparse matrix engine |
| Vector search | Native support since v4.0 |
| Multi-tenancy | Native, zero overhead |
| Cypher support | OpenCypher compatible |
| Deployment | Docker, Cloud, or self-hosted |

---

## 7. Recommended Architecture for kb-mcp-server

```
Markdown KB files (docs/kb/)
        |
        v
  [Python import script]  -- parses YAML frontmatter + markdown structure
        |                  -- NO LLM needed for ingestion
        v
  [falkordb raw client]   -- Cypher CREATE/MERGE statements
        |
        v
  [FalkorDB Server]       -- stores graph + vector indexes
        |
        v
  [MCP Server]            -- receives NL questions
        |                  -- LLM generates Cypher from ontology prompt
        v                  -- executes via falkordb client
  [Response to client]     -- LLM formats graph results as answer
```

### Why This Is Better Than the SDK Path

1. **Zero LLM cost for ingestion** -- we parse markdown ourselves
2. **Deterministic imports** -- same input always produces same graph
3. **Full control over schema** -- we define the ontology, not an LLM
4. **Vector search when needed** -- embed descriptions for semantic search
5. **Simpler debugging** -- we see the exact Cypher being executed
6. **No SDK bugs** -- thin client is just a Redis protocol wrapper

---

## 8. Gotchas and Limitations

### FalkorDB Server
- **Memory**: Vector indexes are memory-hungry. 1M vectors at 768d = ~3GB
- **Multi-hop queries**: Can exceed 300ms, plan for caching
- **macOS**: Requires GCC for OpenMP (Clang lacks support)
- **Kubernetes**: Memory fragmentation can reach 10:1 ratio; allocate 48GB for production

### Raw Client
- **No ORM**: All queries are raw Cypher strings. Type safety is your responsibility.
- **No connection pooling built-in**: Use async client for concurrency.
- **Result format**: `result_set` is `List[List[Any]]`, not named tuples. Access by index.

### GraphRAG-SDK (if someone wants to use it anyway)
- Markdown is NOT an officially listed source type (may work as TEXT, may lose structure)
- Ollama models only work for the QA step, not for ontology detection or ingestion
- No structured data ingestion path -- everything goes through LLM extraction
- Ontology auto-detection quality varies significantly (open issue #57)
- Requires LLM API key and incurs costs for every ingestion run
- v2 exists as a separate repo, suggesting the v1 API may be deprecated

### Cypher Query Considerations
- FalkorDB uses OpenCypher, not Neo4j's full Cypher. Some advanced features may differ.
- `MERGE` is supported but verify behavior for complex patterns.
- Vector index queries use procedures (`CALL db.idx.vector.queryNodes`), not `WHERE` clauses.
