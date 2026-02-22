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

