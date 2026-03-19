"""
FalkorDB importer.

Reads enriched KB data and writes nodes + relationships to FalkorDB.
Uses MERGE (not CREATE) so re-running is idempotent.

Schema defined in import/schema.py.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from .parser import parse_kb, KBData
from .connection import get_graph
from .schema import (
    NodeLabel, RelType, INDEXES,
    ProjectNode, FeatureNode, TechnologyNode, LanguageNode,
    SnippetNode, BusinessGoalNode, PersonNode, DetailNode,
)

logger = logging.getLogger(__name__)

# Labels that get vector embeddings
_VECTOR_LABELS = [
    NodeLabel.TECHNOLOGY,
    NodeLabel.FEATURE,
    NodeLabel.PROJECT,
    NodeLabel.SNIPPET,
]


# ---------------------------------------------------------------------------
# Markdown extraction helpers
# ---------------------------------------------------------------------------

def _extract_field(text: str, field_name: str) -> str:
    """Extract value from bold-field line: **FieldName**: value"""
    pattern = rf"\*\*{re.escape(field_name)}\*\*:\s*(.+)"
    m = re.search(pattern, text)
    return m.group(1).strip() if m else ""


def _extract_overview_paragraph(text: str) -> str:
    """
    Extract first prose paragraph after ## Overview heading.
    Stops at blank line, sub-heading, bullet, or code block.
    """
    lines = text.splitlines()
    in_overview = False
    paragraph_lines: list[str] = []

    for line in lines:
        if re.match(r"^##\s+Overview", line):
            in_overview = True
            continue
        if not in_overview:
            continue
        # Stop at next heading
        if line.startswith("#"):
            break
        stripped = line.strip()
        if not stripped:
            if paragraph_lines:
                break
            continue
        # Stop at bullet lists or code blocks
        if stripped.startswith(("-", "*", "`", ">")):
            if paragraph_lines:
                break
            continue
        paragraph_lines.append(stripped)

    return " ".join(paragraph_lines)


def _normalize_tech_id(raw: str) -> str:
    """Normalize a technology name to an id slug: 'FastAPI' -> 'fastapi'."""
    return raw.strip().lower().replace(" ", "-")


def _split_entity_content(content: str) -> tuple[str, list[tuple[str, str]]]:
    """Split markdown into generic content and per-project sections.

    Returns (generic_content, [(project_id, section_content), ...])
    Splits on '### <project-id> Implementation' headers.
    """
    lines = content.splitlines(keepends=True)
    generic_parts: list[str] = []
    project_sections: list[tuple[str, str]] = []

    current_project: str | None = None
    current_section: list[str] = []

    pattern = re.compile(r"^###\s+(\S+)\s+Implementation\s*$")

    for line in lines:
        m = pattern.match(line)
        if m:
            # Flush previous project section if any
            if current_project is not None:
                project_sections.append((current_project, "".join(current_section).strip()))
            current_project = m.group(1)
            current_section = []
        elif current_project is not None:
            # Check if we hit a heading of equal or higher level → end project section
            if re.match(r"^#{1,3}\s", line) and not pattern.match(line):
                project_sections.append((current_project, "".join(current_section).strip()))
                current_project = None
                current_section = []
                generic_parts.append(line)
            else:
                current_section.append(line)
        else:
            generic_parts.append(line)

    # Flush last project section
    if current_project is not None:
        project_sections.append((current_project, "".join(current_section).strip()))

    return "".join(generic_parts).strip(), project_sections


# ---------------------------------------------------------------------------
# KB enrichment: parse fields the basic parser doesn't extract
# ---------------------------------------------------------------------------

def _load_languages(kb_root: Path) -> list[LanguageNode]:
    nodes: list[LanguageNode] = []
    lang_dir = kb_root / "languages"
    for md_file in sorted(lang_dir.glob("*.md")):
        if md_file.stem.startswith("_"):
            continue
        content = md_file.read_text(encoding="utf-8")
        first_line = content.splitlines()[0].strip() if content.strip() else ""
        name = first_line.lstrip("# ").strip() if first_line.startswith("#") else md_file.stem
        version = _extract_field(content, "Version")
        nodes.append(LanguageNode(id=md_file.stem, name=name, version=version))
    return nodes


def _load_technologies(kb_root: Path) -> tuple[list[TechnologyNode], list[DetailNode]]:
    nodes: list[TechnologyNode] = []
    details: list[DetailNode] = []
    tech_dir = kb_root / "technologies"
    for md_file in sorted(tech_dir.glob("*.md")):
        if md_file.stem.startswith("_"):
            continue
        content = md_file.read_text(encoding="utf-8")
        first_line = content.splitlines()[0].strip()
        name = first_line.lstrip("# ").strip()
        tech_id = md_file.stem
        generic_content, project_sections = _split_entity_content(content)
        nodes.append(TechnologyNode(
            id=tech_id,
            name=name,
            description=_extract_overview_paragraph(content),
            category=_extract_field(content, "Category"),
            website=_extract_field(content, "Website"),
            content=generic_content,
        ))
        for proj_id, section in project_sections:
            if section:
                details.append(DetailNode(
                    id=f"{tech_id}--{proj_id}",
                    entity_type="Technology",
                    entity_id=tech_id,
                    project_id=proj_id,
                    content=section,
                ))
    return nodes, details


def _load_features(kb_root: Path) -> tuple[list[FeatureNode], list[DetailNode]]:
    nodes: list[FeatureNode] = []
    details: list[DetailNode] = []
    backend_ids: set[str] = set()

    # Backend features first so we know which ids exist before processing UI
    features_dir = kb_root / "features"
    for md_file in sorted(features_dir.glob("*.md")):
        if md_file.stem.startswith("_"):
            continue
        content = md_file.read_text(encoding="utf-8")
        first_line = content.splitlines()[0].strip()
        name = first_line.lstrip("# ").strip()
        raw_techs = _extract_field(content, "Technologies")
        tech_ids = [t.strip().strip("[]").lower() for t in raw_techs.split(",") if t.strip().strip("[]")] if raw_techs else []
        feature_id = md_file.stem
        backend_ids.add(feature_id)
        generic_content, project_sections = _split_entity_content(content)
        nodes.append(FeatureNode(
            id=feature_id,
            name=name,
            type="backend",
            description=_extract_overview_paragraph(content),
            category=_extract_field(content, "Category"),
            technology_ids=tech_ids,
            content=generic_content,
        ))
        for proj_id, section in project_sections:
            if section:
                details.append(DetailNode(
                    id=f"{feature_id}--{proj_id}",
                    entity_type="Feature",
                    entity_id=feature_id,
                    project_id=proj_id,
                    content=section,
                ))

    # UI features — apply -ui suffix on collision
    ui_dir = features_dir / "ui"
    if ui_dir.is_dir():
        for md_file in sorted(ui_dir.glob("*.md")):
            if md_file.stem.startswith("_"):
                continue
            content = md_file.read_text(encoding="utf-8")
            first_line = content.splitlines()[0].strip()
            name = first_line.lstrip("# ").strip()
            feature_id = md_file.stem
            if feature_id in backend_ids:
                logger.warning(
                    "Feature id collision: '%s' exists in both features/ and features/ui/. "
                    "Renaming UI feature to '%s-ui'.",
                    feature_id, feature_id
                )
                feature_id = f"{feature_id}-ui"
            raw_techs = _extract_field(content, "Technologies")
            tech_ids = [t.strip().strip("[]").lower() for t in raw_techs.split(",") if t.strip().strip("[]")] if raw_techs else []
            generic_content, project_sections = _split_entity_content(content)
            nodes.append(FeatureNode(
                id=feature_id,
                name=name,
                type="ui",
                description=_extract_overview_paragraph(content),
                category=_extract_field(content, "Category"),
                technology_ids=tech_ids,
                content=generic_content,
            ))
            for proj_id, section in project_sections:
                if section:
                    details.append(DetailNode(
                        id=f"{feature_id}--{proj_id}",
                        entity_type="Feature",
                        entity_id=feature_id,
                        project_id=proj_id,
                        content=section,
                    ))

    return nodes, details


def _get_section(text: str, heading: str) -> str:
    """Return the text content of a ## heading section."""
    lines = text.splitlines()
    in_section = False
    result: list[str] = []
    for line in lines:
        if re.match(rf"^##\s+{re.escape(heading)}", line):
            in_section = True
            continue
        if in_section:
            if line.startswith("## "):
                break
            result.append(line)
    return "\n".join(result)


def _load_snippets(kb_root: Path) -> list[SnippetNode]:
    nodes: list[SnippetNode] = []
    lang_dir = kb_root / "languages"
    for lang_subdir in sorted(lang_dir.iterdir()):
        if not lang_subdir.is_dir() or lang_subdir.name.startswith("_"):
            continue
        snippets_dir = lang_subdir / "snippets"
        if not snippets_dir.is_dir():
            continue
        language_id = lang_subdir.name
        for md_file in sorted(snippets_dir.glob("*.md")):
            if md_file.stem.startswith("_") or md_file.stem == "snippet-template":
                continue
            content = md_file.read_text(encoding="utf-8")
            first_line = content.splitlines()[0].strip()
            title = first_line.lstrip("# ").strip()
            # Skip placeholder snippets whose title uses bracket syntax
            if "[" in title:
                continue
            tech_raw = _extract_field(content, "Technology")
            technology_id = _normalize_tech_id(tech_raw) if tech_raw else md_file.stem.split("-")[0]
            nodes.append(SnippetNode(
                id=md_file.stem,
                title=title,
                language_id=language_id,
                technology_id=technology_id,
                feature_pattern=_extract_field(content, "Feature/Pattern"),
                difficulty=_extract_field(content, "Difficulty"),
                content=content,
            ))
    return nodes


def _read_project_content(proj_dir: Path) -> str:
    """Read and concatenate architecture.md, features.md, and tech.md from a project directory."""
    parts: list[str] = []
    for filename in ("architecture.md", "features.md", "tech.md"):
        md_file = proj_dir / filename
        if md_file.is_file():
            parts.append(md_file.read_text(encoding="utf-8"))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# FalkorDB write helpers
# ---------------------------------------------------------------------------

def _merge_node(graph, label: str, props: dict) -> None:
    """MERGE a node by id, then SET all properties."""
    node_id = props["id"]
    set_clauses = ", ".join(f"n.{k} = ${k}" for k in props)
    query = (
        f"MERGE (n:{label} {{id: $id}}) "
        f"SET {set_clauses}"
    )
    graph.query(query, props)


def _create_vector_indexes(graph, dim: int) -> None:
    """Create vector indexes on embeddable node labels. Safe to re-run (ignores duplicates)."""
    for label in _VECTOR_LABELS:
        try:
            graph.query(
                f"CREATE VECTOR INDEX FOR (n:{label}) ON (n.embedding) "
                f"OPTIONS {{dimension: {dim}, similarityFunction: 'cosine'}}"
            )
        except Exception:
            pass  # Index already exists


def _set_embeddings(
    graph,
    technologies: list,
    features: list,
    projects: list,
    snippets: list,
) -> int:
    """Generate and store embeddings on all embeddable nodes. Returns count of nodes embedded."""
    from embeddings import embed_text

    pairs: list[tuple[str, str, str]] = []
    for t in technologies:
        pairs.append((NodeLabel.TECHNOLOGY, t.id, f"search_document: {t.name}: {t.description}"))
    for f in features:
        pairs.append((NodeLabel.FEATURE, f.id, f"search_document: {f.name}: {f.description}"))
    for p in projects:
        pairs.append((NodeLabel.PROJECT, p.id, f"search_document: {p.name}: {p.description}"))
    for s in snippets:
        pairs.append((NodeLabel.SNIPPET, s.id, f"search_document: {s.title}: {s.feature_pattern}"))

    count = 0
    for label, node_id, text in pairs:
        try:
            vec = embed_text(text)
            graph.query(
                f"MATCH (n:{label} {{id: $id}}) SET n.embedding = vecf32($vec)",
                {"id": node_id, "vec": vec},
            )
            count += 1
        except Exception as e:
            logger.warning("Failed to embed %s %s: %s", label, node_id, e)

    logger.info("Set embeddings on %d/%d nodes", count, len(pairs))
    return count


def _merge_edge_by_id(graph, src_id: str, rel: str, dst_id: str) -> None:
    """MERGE an edge between two nodes matched by id only (no label needed)."""
    query = (
        f"MATCH (a {{id: $src_id}}), (b {{id: $dst_id}}) "
        f"MERGE (a)-[:{rel}]->(b)"
    )
    graph.query(query, {"src_id": src_id, "dst_id": dst_id})


# ---------------------------------------------------------------------------
# Main import function
# ---------------------------------------------------------------------------

def import_kb(source_path: str) -> dict[str, int]:
    """
    Import all KB data from source_path into FalkorDB.

    Returns a dict of counts: nodes created/merged per type + edge counts.
    """
    kb_root = Path(source_path).resolve()
    graph = get_graph()

    counts: dict[str, int] = {}

    # Step 1: Create indexes
    for label, prop in INDEXES:
        try:
            graph.query(f"CREATE INDEX FOR (n:{label}) ON (n.{prop})")
        except Exception:
            pass  # Index already exists — FalkorDB raises on duplicate

    # Step 2: Language nodes
    languages = _load_languages(kb_root)
    for lang in languages:
        _merge_node(graph, NodeLabel.LANGUAGE, {
            "id": lang.id, "name": lang.name, "version": lang.version,
        })
    counts["Language"] = len(languages)
    logger.info("Imported %d Language nodes", len(languages))

    # Step 3: Technology nodes
    technologies, tech_details = _load_technologies(kb_root)
    for tech in technologies:
        _merge_node(graph, NodeLabel.TECHNOLOGY, {
            "id": tech.id, "name": tech.name,
            "description": tech.description,
            "category": tech.category, "website": tech.website,
            "content": tech.content,
        })
    counts["Technology"] = len(technologies)
    logger.info("Imported %d Technology nodes", len(technologies))

    # Step 4: Feature nodes
    features, feat_details = _load_features(kb_root)
    for feat in features:
        _merge_node(graph, NodeLabel.FEATURE, {
            "id": feat.id, "name": feat.name,
            "type": feat.type, "description": feat.description,
            "category": feat.category,
            "content": feat.content,
        })
    counts["Feature"] = len(features)
    logger.info("Imported %d Feature nodes", len(features))

    # Step 4b: Detail nodes (per-project implementation details)
    all_details = tech_details + feat_details
    for detail in all_details:
        _merge_node(graph, NodeLabel.DETAIL, {
            "id": detail.id,
            "entity_type": detail.entity_type,
            "entity_id": detail.entity_id,
            "project_id": detail.project_id,
            "content": detail.content,
        })
        _merge_edge_by_id(graph, detail.project_id, RelType.HAS, detail.id)
        _merge_edge_by_id(graph, detail.id, RelType.ABOUT, detail.entity_id)
    counts["Detail"] = len(all_details)
    logger.info("Imported %d Detail nodes", len(all_details))

    # Step 5: Parse KB for all data including edges
    kb_data: KBData = parse_kb(source_path)

    # Step 6: Project nodes
    projects_dir = kb_root / "projects"
    for proj in kb_data.projects:
        proj_dir = projects_dir / proj.id
        content = _read_project_content(proj_dir) if proj_dir.is_dir() else ""
        _merge_node(graph, NodeLabel.PROJECT, {
            "id": proj.id, "name": proj.name,
            "description": proj.description, "status": proj.status,
            "architecture_pattern": proj.architecture_pattern,
            "content": content,
        })
    counts["Project"] = len(kb_data.projects)
    logger.info("Imported %d Project nodes", len(kb_data.projects))

    # Step 7: Snippet nodes
    snippets = _load_snippets(kb_root)
    for snip in snippets:
        _merge_node(graph, NodeLabel.SNIPPET, {
            "id": snip.id, "name": snip.title, "title": snip.title,
            "language_id": snip.language_id, "technology_id": snip.technology_id,
            "feature_pattern": snip.feature_pattern, "difficulty": snip.difficulty,
            "content": snip.content,
        })
    counts["Snippet"] = len(snippets)
    logger.info("Imported %d Snippet nodes", len(snippets))

    # Step 8: BusinessGoal nodes
    for goal in kb_data.business_goals:
        _merge_node(graph, NodeLabel.BUSINESS_GOAL, {
            "id": goal.id,
            "name": goal.name,
            "description": goal.description,
            "status": goal.status,
            "priority": goal.priority,
        })
    counts["BusinessGoal"] = len(kb_data.business_goals)
    logger.info("Imported %d BusinessGoal nodes", len(kb_data.business_goals))

    # Step 9: Person nodes
    for person in kb_data.people:
        _merge_node(graph, NodeLabel.PERSON, {
            "id": person.id,
            "name": person.name,
            "role": person.role,
            "team": person.team,
        })
    counts["Person"] = len(kb_data.people)
    logger.info("Imported %d Person nodes", len(kb_data.people))

    # ------------------------------------------------------------------
    # Edges — single generic loop over all edges from the parser
    # ------------------------------------------------------------------
    edge_counts: dict[str, int] = {}
    for edge in kb_data.edges:
        _merge_edge_by_id(graph, edge.src_id, edge.rel_type, edge.dst_id)
        edge_counts[edge.rel_type] = edge_counts.get(edge.rel_type, 0) + 1

    # Add Detail edges (created in Step 4b, not from parser)
    detail_edge_count = len(all_details)
    counts["HAS"]   = edge_counts.get("HAS", 0) + detail_edge_count
    counts["USES"]  = edge_counts.get("USES", 0)
    counts["KNOWS"] = edge_counts.get("KNOWS", 0)
    counts["ABOUT"] = detail_edge_count
    logger.info(
        "Wrote edges: HAS=%d USES=%d KNOWS=%d ABOUT=%d",
        counts["HAS"], counts["USES"], counts["KNOWS"], counts["ABOUT"],
    )

    # Step 10: Embeddings (optional — requires OpenAI API key)
    from embeddings import is_embedding_available, EMBEDDING_DIM
    if is_embedding_available():
        _create_vector_indexes(graph, EMBEDDING_DIM)
        counts["embeddings"] = _set_embeddings(graph, technologies, features, kb_data.projects, snippets)
    else:
        logger.warning(
            "OPENAI_API_KEY not set — skipping embeddings (semantic search disabled). "
            "Set OPENAI_API_KEY and re-run import to enable semantic search.",
        )
        counts["embeddings"] = 0

    return counts
