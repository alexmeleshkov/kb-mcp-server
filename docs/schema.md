# FalkorDB Graph Schema Design

**Source of truth**: `../ai-knowledge-db/docs/kb/`
**Target database**: FalkorDB (Cypher query language)
**Date**: 2026-02-23

---

## 1. Data Inventory (Current KB)

| Entity type   | Source path |
|---------------|-------------|
| Project       | `projects/*/meta.yaml` |
| Feature       | `features/*.md` (backend) + `features/ui/*.md` (ui) |
| Technology    | `technologies/*.md` |
| Language      | `languages/*/` |
| Snippet       | `languages/*/snippets/*.md` |
| BusinessGoal  | `business-goals/*.md` |
| Person        | `people/*.yaml` |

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
| `content` | string | concatenated architecture.md + features.md + tech.md | no |

---

### 3.2 Feature

Backend and UI features are both :Feature nodes, differentiated by the `type` property.

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem (composite rule for ui conflicts) | yes |
| `name` | string | first H1 heading | yes |
| `type` | string | "backend" or "ui" | yes |
| `description` | string | first paragraph after ## Overview | no |
| `category` | string | from **Category**: field | no |
| `content` | string | full file content | no |

**Uniqueness rule**: `id` globally unique across all Feature nodes.
If ui stem collides with backend stem, ui id becomes `<stem>-ui`.

---

### 3.3 Technology

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `name` | string | first H1 heading | yes |
| `description` | string | first paragraph after ## Overview | no |
| `category` | string | from **Category**: field | no |
| `website` | string | from **Website**: field | no |
| `content` | string | full file content | no |

---

### 3.4 Language

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | subdirectory name | yes |
| `name` | string | first H1 heading or title-cased from id | yes |
| `version` | string | from **Version**: field | no |

---

### 3.5 Snippet

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `title` | string | first H1 heading | yes |
| `language_id` | string | parent language directory name | yes |
| `technology_id` | string | from **Technology**: field or first dash token | yes |
| `feature_pattern` | string | from **Feature/Pattern**: field | no |
| `difficulty` | string | from **Difficulty**: field | no |
| `content` | string | full file content | yes |

---

### 3.6 BusinessGoal

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `name` | string | first H1 heading | yes |
| `description` | string | first paragraph | no |
| `status` | string | from **Status**: field | no |
| `priority` | string | from **Priority**: field | no |

---

### 3.7 Person

| Property | Type | Source | Required |
|----------|------|--------|----------|
| `id` | string | filename stem | yes |
| `name` | string | from YAML `name` | yes |
| `role` | string | from YAML `role` | no |
| `team` | string | from YAML `team` | no |

---

## 4. Relationship Type

All relationships use a single edge type: **HAS**.

| Direction | Meaning |
|-----------|---------|
| (BusinessGoal)-[:HAS]->(Project) | Goal is implemented by project |
| (BusinessGoal)-[:HAS]->(Feature) | Goal requires feature |
| (Project)-[:HAS]->(Feature) | Project provides feature |
| (Project)-[:HAS]->(Technology) | Project uses technology |
| (Project)-[:HAS]->(Language) | Project is written in language |
| (Project)-[:HAS]->(Person) | Project is owned by person |
| (Feature)-[:HAS]->(Technology) | Feature is implemented with technology |
| (Technology)-[:HAS]->(Snippet) | Technology is demonstrated by snippet |
| (Language)-[:HAS]->(Snippet) | Language contains snippet |
| (Person)-[:HAS]->(Technology) | Person knows technology |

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
technologies[i]        -> (Project)-[:HAS]->(Technology)
features[i]            -> (Project)-[:HAS]->(Feature)
languages[i]           -> (Project)-[:HAS]->(Language)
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
first para     -> Technology.description
```

### `languages/*/snippets/*.md` -> Snippet + edges

```
parent dir     -> Language.id; Snippet.language_id
filename stem  -> Snippet.id
first H1       -> Snippet.title
full content   -> Snippet.content
first token    -> Snippet.technology_id  (before first "-")
```

Edges per snippet:
- (Language)-[:HAS]->(Snippet)
- (Technology)-[:HAS]->(Snippet)

---

## 6. Schema Diagram

```
(BusinessGoal)
    +--[:HAS]--> (Project)
    +--[:HAS]--> (Feature)

(Project)
    +--[:HAS]--> (Feature)
    +--[:HAS]--> (Technology)
    +--[:HAS]--> (Language)
    +--[:HAS]--> (Person)

(Feature)
    +--[:HAS]--> (Technology)

(Technology)
    +--[:HAS]--> (Snippet)

(Language)
    +--[:HAS]--> (Snippet)

(Person)
    +--[:HAS]--> (Technology)
```

---

## 7. Known Data Issues and Import Rules

| Issue | Decision | Import rule |
|-------|----------|-------------|
| admin-panel in features/ and features/ui/ | Separate nodes, ui gets composite id | If ui stem in backend_ids: stem + "-ui" |
| data-visualization same collision | Same rule | data-visualization-ui for ui variant |
| Compound technology slugs in meta.yaml | Split and resolve | Split on commas, then on dashes, match known ids |

---

## 8. schema.py Reference

Python constants are in `import/schema.py`. Node label strings and dataclass property
names must stay in sync with this document.

- 7 node types: Project, Feature, Technology, Language, Snippet, BusinessGoal, Person
- 1 relationship type: HAS
- All edges are directed, using the HAS relationship type
