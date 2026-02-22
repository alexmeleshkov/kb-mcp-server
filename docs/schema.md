# FalkorDB Graph Schema Design

**Source of truth**: `../ai-knowledge-db/docs/kb/`
**Target database**: FalkorDB (Cypher query language)
**Author**: dev-architect
**Date**: 2026-02-22

---

## 1. Data Inventory (Current KB)

Counts verified by `tests/test_parser.py` smoke test:

| Entity type | Count | Source path |
|-------------|-------|-------------|
| Project     | 1     | `projects/db-chat-nl-master/meta.yaml` |
| Feature     | 15    | `features/*.md` (10 backend) + `features/ui/*.md` (5 ui) |
| Technology  | 11    | `technologies/*.md` |
| Snippet     | 12    | `languages/python/snippets/*.md` (6) + `languages/typescript/snippets/*.md` (6) |
| Language    | 2     | `languages/python/` + `languages/typescript/` |
| Capability  | 10    | `projects/db-chat-nl-master/meta.yaml` -> capabilities |
| Insight     | 4     | `insights/db-chat-nl/*.md` |

---

## 2. Admin-Panel Duplicate Decision

### Problem

`admin-panel` exists in two locations:

- `features/admin-panel.md` - backend type: FastAPI routes, RBAC, admin API endpoints
- `features/ui/admin-panel.md` - ui type: React component layout, visual states

Same collision for `data-visualization` (backend vs ui).

### Decision: Separate nodes, ui variant gets composite id

| File | Node id | type |
|------|---------|------|
| `features/admin-panel.md` | `admin-panel` | `backend` |
| `features/ui/admin-panel.md` | `admin-panel-ui` | `ui` |
| `features/data-visualization.md` | `data-visualization` | `backend` |
| `features/ui/data-visualization.md` | `data-visualization-ui` | `ui` |

**Rule**: If ui stem collides with a backend stem, suffix the ui id with `-ui`.
The importer checks each ui file stem against the set of backend ids at parse time.

**Rationale**: The two files describe unrelated content and are linked from separate
project documentation files. Composite id only for conflicts. Deterministic, reversible.

---

## 3. Node Types

### 3.1 Project

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | `meta.yaml -> id` | yes |
| `name` | string | `meta.yaml -> name` | yes |
| `description` | string | `meta.yaml -> description` | yes |
| `status` | string | `meta.yaml -> status` | yes |
| `architecture_pattern` | string | `meta.yaml -> architecture_pattern` | yes |

**Current data** (1 node, source: `projects/db-chat-nl-master/meta.yaml:8-18`):

```
id:                   "db-chat-nl-master"
name:                 "Database Chat NL (Master)"
description:          "Chat interface for querying PostgreSQL databases using Claude API"
status:               "reference"
architecture_pattern: "layered"
```

---

### 3.2 Feature

Backend and UI features are both :Feature nodes, differentiated by the `type` property.

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem (composite rule for ui conflicts) | yes |
| `name` | string | first H1 heading | yes |
| `type` | string | "backend" or "ui" | yes |

**Uniqueness rule**: `id` globally unique across all Feature nodes.
If ui stem collides with backend stem, ui id becomes `<stem>-ui`.

**Current data** (15 nodes):

Backend (10): admin-panel, authentication, conversation-crud, data-streaming,
data-visualization, learning-store, natural-language-sql, query-validation,
real-time-chat, schema-introspection

UI (5): admin-panel-ui, authentication-page, chat-interface,
data-visualization-ui, sidebar-navigation

Source: `features/*.md` and `features/ui/*.md`

---

### 3.3 Technology

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `name` | string | first H1 heading | yes |
| `description` | string | first paragraph (max 500 chars) | no |

**Current data** (11 nodes, source: `technologies/*.md`):

| id | name |
|----|------|
| anthropic-claude | Anthropic Claude |
| bcrypt | Bcrypt |
| chartjs | Chart.js |
| docker | Docker |
| fastapi | FastAPI |
| heroku | Heroku |
| jwt | JWT |
| postgresql | PostgreSQL |
| react-hooks | React Hooks |
| sqlalchemy | SQLAlchemy |
| sse | SSE |

---

### 3.4 Language

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | subdirectory name | yes |
| `name` | string | title-cased from id | yes |

Current data (2 nodes): python (Python), typescript (TypeScript)

---

### 3.5 Snippet

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `title` | string | first H1 heading | yes |
| `language` | string | parent directory name | yes |
| `technology` | string | first dash-delimited token of stem | yes |
| `content` | string | full file content | yes |

Python snippets (6, source: `languages/python/snippets/`):

```
anthropic-claude-tool-use-streaming  technology: anthropic
fastapi-jwt-bcrypt-auth              technology: fastapi
fastapi-service-layer-pattern        technology: fastapi
fastapi-sse-streaming                technology: fastapi
postgresql-connection-pooling        technology: postgresql
sqlalchemy-orm-dataclass-models      technology: sqlalchemy
```

TypeScript snippets (6, source: `languages/typescript/snippets/`):

```
react-context-auth-provider-useAuth  technology: react
react-hooks-sse-streaming-useChat    technology: react
typescript-polling-task-status       technology: typescript
typescript-sse-client-streaming      technology: typescript
typescript-streaming-event-types     technology: typescript
typescript-typed-api-service         technology: typescript
```

---

### 3.6 Capability

Represents a named capability from a project's `meta.yaml`.
Bridges project declarations to Feature documentation via MAPS_TO edges.

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | capability string from capabilities list | yes |
| `name` | string | title-cased from id | yes |

**Current data** (10 nodes, source: `projects/db-chat-nl-master/meta.yaml:41-51`):
jwt-authentication, conversation-crud, natural-language-sql, schema-introspection,
data-streaming, admin-panel, query-validation, learning-store, real-time-chat,
data-visualization

---

### 3.7 Insight

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | parent-dir/filename-stem | yes |
| `title` | string | first H1 heading | yes |
| `content` | string | full file content | yes |
| `project_id` | string | parent directory name under insights/ | yes |

**Current data** (4 nodes, source: `insights/db-chat-nl/*.md`):

| id | title |
|----|-------|
| db-chat-nl/background-task-manager | Background Task Manager with ThreadPoolExecutor |
| db-chat-nl/conversation-service-wrapper | Conversation Service Wrapper |
| db-chat-nl/domain-specific-few-shot-examples | Domain-Specific Few-Shot Examples |
| db-chat-nl/query-validation-lru-cache | Query Validation with LRU Cache |

---

## 4. Relationship Types

All relationships are directed. Direction shown as (from)-[:TYPE]->(to).

| Relationship | Direction | Created from |
|-------------|-----------|------|
| USES | (Project)->(Technology) | meta.yaml technologies[i] resolved to Technology.id |
| IMPLEMENTS | (Project)->(Capability) | meta.yaml capabilities[i] creates node + edge |
| MAPS_TO | (Capability)->(Feature) | capability.id == feature.id (exact match) |
| IMPLEMENTED_WITH | (Feature)->(Technology) | Feature references a technology id |
| DEMONSTRATES | (Snippet)->(Technology) | Snippet.technology resolves to Technology.id |
| WRITTEN_IN | (Snippet)->(Language) | Snippet in languages/<lang>/snippets/ |
| HAS_INSIGHT | (Project)->(Insight) | Insight.project_id matches Project.id via prefix |

### Expected relationship counts (current KB)

| Relationship | Expected count | Evidence |
|-------------|----------------|----------|
| (Project)-[:USES]->(Technology) | 9 | `meta.yaml:26-34` - 9 entries |
| (Project)-[:IMPLEMENTS]->(Capability) | 10 | `meta.yaml:41-51` - 10 entries |
| (Snippet)-[:WRITTEN_IN]->(Language) | 12 | All 12 snippets resolve |
| (Project)-[:HAS_INSIGHT]->(Insight) | 4 | 4 files in insights/db-chat-nl/ |
| (Capability)-[:MAPS_TO]->(Feature) | 9 | See MAPS_TO rule below |
| (Snippet)-[:DEMONSTRATES]->(Technology) | 5 | See DEMONSTRATES rule below |

### MAPS_TO matching rule

Edge created when capability.id == feature.id (exact string match).

Matches (9 edges):
admin-panel, conversation-crud, data-streaming, data-visualization,
learning-store, natural-language-sql, query-validation, real-time-chat,
schema-introspection

Unresolved (0 edges): jwt-authentication (no Feature with that id; closest is
"authentication" but ids differ)

### DEMONSTRATES resolution rule

Snippet.technology = first dash-delimited token of filename stem.
Edge created only when token exactly matches an existing Technology.id:

| Snippet prefix | Inferred tech | Node exists? | Edge? |
|---|---|---|---|
| fastapi-* (3) | fastapi | yes | 3 edges |
| postgresql-* (1) | postgresql | yes | 1 edge |
| sqlalchemy-* (1) | sqlalchemy | yes | 1 edge |
| anthropic-* | anthropic | no (node: anthropic-claude) | no |
| react-* (2) | react | no (node: react-hooks) | no |
| typescript-* (4) | typescript | no (no Technology node) | no |

Result: 5 DEMONSTRATES edges total.

---

## 5. Import Mapping

### meta.yaml -> Graph

```
meta.yaml field           Graph element
-------------------------------------------
id                     -> Project.id
name                   -> Project.name
description            -> Project.description
status                 -> Project.status
architecture_pattern   -> Project.architecture_pattern
technologies[i]        -> (Project)-[:USES]->(Technology) where Technology.id == value
capabilities[i]        -> Capability node (id=value, name=title_case(value))
                       -> (Project)-[:IMPLEMENTS]->(Capability) edge
                       -> (Capability)-[:MAPS_TO]->(Feature) if Feature.id == value
```

### `features/*.md` -> Feature nodes

```
File location  -> Feature.type  ("backend" or "ui")
filename stem  -> Feature.id    (apply -ui suffix if stem in backend_ids)
first H1       -> Feature.name
```

### `technologies/*.md` -> Technology nodes

```
filename stem  -> Technology.id
first H1       -> Technology.name
first para     -> Technology.description  (max 500 chars)
```

### `languages/*/snippets/*.md` -> Snippet + Language + edges

```
parent dir     -> Language.id; Snippet.language
filename stem  -> Snippet.id
first H1       -> Snippet.title
full content   -> Snippet.content
first token    -> Snippet.technology  (before first "-")
```

Edges per snippet:
- (Snippet)-[:WRITTEN_IN]->(Language) - always
- (Snippet)-[:DEMONSTRATES]->(Technology) - only if tech id exists

### `insights/*/*.md` -> Insight + edges

```
parent dir name        -> Insight.project_id
<project_id>/<stem>    -> Insight.id
first H1               -> Insight.title
full content           -> Insight.content
```

Edge: (Project)-[:HAS_INSIGHT]->(Insight)
Condition: project.id.startswith(insight.project_id)

**Mismatch**: insight dir "db-chat-nl" vs project id "db-chat-nl-master".
Use prefix matching.

---

## 6. Cypher Validation Queries

Run these against FalkorDB after import to verify correctness.

### Q1 - Project count

```cypher
MATCH (p:Project)
RETURN count(p) AS project_count
```

Expected: project_count = 1

---

### Q2 - Technology count

```cypher
MATCH (t:Technology)
RETURN count(t) AS technology_count
```

Expected: technology_count = 11

---

### Q3 - Feature counts by type

```cypher
MATCH (f:Feature)
RETURN f.type AS type, count(f) AS cnt
ORDER BY type
```

Expected: backend=10, ui=5

---

### Q4 - Project USES Technology count

```cypher
MATCH (p:Project)-[:USES]->(t:Technology)
RETURN count(*) AS uses_count
```

Expected: uses_count = 9
Evidence: `projects/db-chat-nl-master/meta.yaml:26-34` lists 9 technology entries.

---

### Q5 - Project IMPLEMENTS Capability count

```cypher
MATCH (p:Project)-[:IMPLEMENTS]->(c:Capability)
RETURN count(*) AS implements_count
```

Expected: implements_count = 10
Evidence: `projects/db-chat-nl-master/meta.yaml:41-51` lists 10 capability entries.

---

### Q6 - Snippet language distribution

```cypher
MATCH (s:Snippet)-[:WRITTEN_IN]->(l:Language)
RETURN l.id AS language, count(s) AS snippet_count
ORDER BY language
```

Expected: python=6, typescript=6

---

### Q7 - Project HAS_INSIGHT count

```cypher
MATCH (p:Project)-[:HAS_INSIGHT]->(i:Insight)
RETURN p.id AS project, count(i) AS insight_count
```

Expected: project="db-chat-nl-master", insight_count=4
Evidence: 4 files in `insights/db-chat-nl/`

---

### Q8 - Capability MAPS_TO Feature count

```cypher
MATCH (c:Capability)-[:MAPS_TO]->(f:Feature)
RETURN count(*) AS maps_to_count
```

Expected: maps_to_count = 9
(9 capabilities have exact-match feature ids; jwt-authentication has no match)

---

### Q9 - Snippet DEMONSTRATES Technology

```cypher
MATCH (s:Snippet)-[:DEMONSTRATES]->(t:Technology)
RETURN t.id AS technology, count(s) AS snippet_count
ORDER BY technology
```

Expected: fastapi=3, postgresql=1, sqlalchemy=1 (total=5)

---

### Q10 - Feature id uniqueness check

```cypher
MATCH (f:Feature)
RETURN f.id AS id, count(f) AS cnt
ORDER BY cnt DESC
LIMIT 5
```

Expected: All cnt = 1. Any cnt > 1 means composite id rule was not applied.

---

## 7. Known Data Issues and Import Rules

| Issue | Decision | Import rule |
|-------|----------|-------------|
| admin-panel in features/ and features/ui/ | Separate nodes, ui gets composite id | If ui stem in backend_ids: stem + "-ui" |
| data-visualization same collision | Same rule | data-visualization-ui for ui variant |
| Insight dir db-chat-nl vs project id db-chat-nl-master | Prefix mismatch tolerated | project.id.startswith(insight.project_id) |
| Snippet tech react not in Technology nodes | Skip edge | Only create if tech id resolves |
| Snippet tech anthropic vs node anthropic-claude | Skip (ids differ) | Same skip rule |
| Capability jwt-authentication vs Feature authentication | No auto-mapping | No MAPS_TO edge |

---

## 8. Schema Diagram

```
(Project)
    |
    +--[:USES]----------------------------> (Technology)
    |                                             ^
    +--[:IMPLEMENTS]--> (Capability)              |
    |                       |                     |
    |                       +--[:MAPS_TO]--> (Feature)
    |                                          |
    |                                          +--[:IMPLEMENTED_WITH]--> (Technology)
    |
    +--[:HAS_INSIGHT]--> (Insight)


(Snippet)
    +--[:WRITTEN_IN]---> (Language)
    +--[:DEMONSTRATES]-> (Technology)
```

---

## 9. schema.py Reference

Python constants are in `import/schema.py`. Node label strings and dataclass property
names must stay in sync with this document.

Changes applied on 2026-02-22 (architect review):
- Added `description` property to TechnologyNode (was missing in draft)
- Confirmed all 7 RelType entries are correct and match import rules above
- Removed Draft header from schema.py
- Parser must implement composite id rule: check ui stems against backend ids set
- data-visualization collision identified and added to issue table (not in original draft)

