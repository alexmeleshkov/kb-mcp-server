---
name: scan
description: Scan a project repository and populate KB with documentation and patterns
argument-hint: <project-path>
---

# /scan - Automated KB Population

Scans a project at `$ARGUMENTS` and generates all KB files: project docs, entity files, snippets, and patterns.

You are the **coordinator**. You launch agents and report results. All complexity lives in the agents.

## Phases

```
Phase 1: kb-scanner-writer       → project files + scan.json + entity-checklist.json
Phase 2: kb-entity-writer x3     → entity files (parallel)
         kb-snippet-writer       → code snippets (parallel)
         kb-pattern-miner (bg)   → pattern candidates
Phase 3: kb-validator            → checks all output, reports issues
Phase 3.5: Conditional re-run    → fix shallow/minimal entities (if flagged)
Phase 4: Report results
```

## Setup

Create the progress directory before launching any agents:

```bash
mkdir -p .claude/tmp/progress
```

## Pre-Scan: Capture Existing KB Snapshot

Before Phase 1, capture what already exists in the KB so writing agents can avoid losing previously-documented patterns.

1. **Previous snippets**: Glob `kb/languages/*/snippets/*.md`. For each match, read lines 1-8 (to capture title, metadata including `**Key files**:`). Write a summary to `.claude/tmp/previous-snippets.md` with format:
   ```
   path: kb/languages/python/snippets/fastapi-jwt-bcrypt-auth.md
   title: FastAPI JWT + Bcrypt Authentication
   key_files: app/auth.py, app/models/user.py
   ---
   path: kb/languages/typescript/snippets/react-hooks-sse-streaming-useChat.md
   title: React Hooks SSE Streaming useChat
   key_files: src/hooks/useChat.ts
   ---
   ```
   If no snippets exist, write an empty file.

2. **Previous entities**: Glob `kb/technologies/*.md`, `kb/features/*.md`, `kb/features/ui/*.md`, `kb/languages/*.md`. For each match, read lines 1-5 and grep for `^##` headings. Write a summary to `.claude/tmp/previous-entities.md` with format:
   ```
   path: kb/technologies/fastapi.md
   headings: Overview, Key Features, Implementation Examples, Common Patterns, Best Practices, Related
   ---
   path: kb/features/authentication.md
   headings: File Structure, Implementation Patterns, JWT Flow, Error Handling, Related
   ---
   ```
   If no entities exist, write an empty file.

These files are optional inputs — first-time scans produce empty files, and all agents handle missing params gracefully.

## Phase 1: Project Analysis

Launch **kb-scanner-writer** (foreground) with:
- `project_path`: resolve from `$ARGUMENTS` — look in `docs/to scan/<name>/` if not a direct path. Verify it exists before launching.

The agent handles everything: file discovery, entity registry, reading ALL source files, building entity-checklist.json, meta.yaml, architecture.md, scan.json, validation, and link file generation.

Wait for completion. Read the generated `meta.yaml` to get the `project_id` (the `id:` field).

## Phase 2: Entity & Snippet Writing

Launch **up to 5 agents in one message** (all parallel):

1. **kb-entity-writer** (technologies) with:
   - `project_id`, `project_path`
   - `entity_types`: `["technology"]`
   - `checklist_path`: `.claude/tmp/entity-checklist.json`
   - `previous_entities_path`: `.claude/tmp/previous-entities.md`

2. **kb-entity-writer** (features) with:
   - `project_id`, `project_path`
   - `entity_types`: `["feature", "ui-feature"]`
   - `checklist_path`: `.claude/tmp/entity-checklist.json`
   - `previous_entities_path`: `.claude/tmp/previous-entities.md`

3. **kb-entity-writer** (languages) with:
   - `project_id`, `project_path`
   - `entity_types`: `["language"]`
   - `checklist_path`: `.claude/tmp/entity-checklist.json`
   - `previous_entities_path`: `.claude/tmp/previous-entities.md`

4. **kb-snippet-writer** with:
   - `project_id`, `project_path`
   - `meta_yaml_path`: `kb/projects/<project-id>/meta.yaml`
   - `checklist_path`: `.claude/tmp/entity-checklist.json`
   - `previous_snippets_path`: `.claude/tmp/previous-snippets.md`

5. **kb-pattern-miner** (background) with:
   - `project_id`
   - `scan_json_path`: `.claude/tmp/kb-scan.json`
   - `checklist_path`: `.claude/tmp/entity-checklist.json`

Wait for entity-writers and snippet-writer to complete. Pattern-miner runs in background.

## Phase 3: Validation

Launch **kb-validator** (foreground) with:
- `project_id`
- `meta_yaml_path`: `kb/projects/<project-id>/meta.yaml`
- `manifest_path`: `.claude/tmp/file-manifest.json`
- `checklist_path`: `.claude/tmp/entity-checklist.json`

The validator checks all output against templates, verifies input coverage from the checklist, audits entity depth, and writes a structured report. It does NOT fix anything — it only reports.

## Phase 3.5: Conditional Re-Run

Read `.claude/tmp/progress/validation-report.json`.

**If `flagged_for_rerun` is non-empty:**
1. Launch ONE **kb-entity-writer** (foreground) with:
   - `project_id`, `project_path`
   - `entity_types`: determine from the flagged entity IDs (check which type each belongs to in scan.json)
   - `checklist_path`: `.claude/tmp/entity-checklist.json`
   - `previous_entities_path`: `.claude/tmp/previous-entities.md`
   - `rerun_entities`: the list of flagged entity IDs
2. Launch **kb-validator** again (foreground) with same params as Phase 3
3. Maximum ONE re-run cycle — do not loop further

**If `flagged_for_rerun` is empty:** skip directly to Phase 4.

## Phase 4: Report Results

Glob to summarize what was produced:
- `kb/projects/<id>/*` — project files
- `kb/technologies/*.md` — technology count
- `kb/features/*.md` + `kb/features/ui/*.md` — feature count
- `kb/languages/*.md` — language count
- `kb/languages/*/snippets/*.md` — snippet count
- `kb/patterns/_inbox/<id>.md` — patterns (background)

Print a summary of created/updated files, the validator result, and whether Phase 3.5 ran (and if so, what was re-processed).

## Usage

```
/scan ac-module
/scan docs/to scan/ac-module
/scan path/to/my-project
```
