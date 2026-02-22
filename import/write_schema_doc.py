bt = chr(96)
lines = []
lines.append("# FalkorDB Graph Schema Design
")
lines.append("
")
lines.append("**Source of truth**: " + bt + "../ai-knowledge-db/docs/kb/" + bt + "
")
lines.append("**Target database**: FalkorDB (Cypher query language)
")
lines.append("**Author**: dev-architect
")
lines.append("**Date**: 2026-02-22
")
lines.append("
")
lines.append("---
")
lines.append("
")
lines.append("## 1. Data Inventory (Current KB)
")
lines.append("
")
lines.append("Counts verified by " + bt + "tests/test_parser.py" + bt + " smoke test against the real KB:
")
lines.append("
")
lines.append("| Entity type | Count | Source path |
")
lines.append("|-------------|-------|-------------|
")
lines.append("| Project     | 1     | " + bt + "projects/db-chat-nl-master/meta.yaml" + bt + " |
")
lines.append("| Feature     | 15    | " + bt + "features/*.md" + bt + " (10 backend) + " + bt + "features/ui/*.md" + bt + " (5 ui) |
")
lines.append("| Technology  | 11    | " + bt + "technologies/*.md" + bt + " |
")
lines.append("| Snippet     | 12    | " + bt + "languages/python/snippets/*.md" + bt + " (6) + " + bt + "languages/typescript/snippets/*.md" + bt + " (6) |
")
lines.append("| Language    | 2     | " + bt + "languages/python/" + bt + " + " + bt + "languages/typescript/" + bt + " |
")
lines.append("| Capability  | 10    | " + bt + "projects/db-chat-nl-master/meta.yaml" + bt + " -> capabilities list |
")
lines.append("| Insight     | 4     | " + bt + "insights/db-chat-nl/*.md" + bt + " |
")
