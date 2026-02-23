"""
FalkorDB importer.

Reads enriched KB data and writes nodes + relationships to FalkorDB.
Uses MERGE (not CREATE) so re-running is idempotent.

Import order follows docs/schema.md Section 8.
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
    SnippetNode, CapabilityNode, InsightNode,
    BusinessGoalNode, PersonNode,
)

logger = logging.getLogger(__name__)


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


def _extract_wiki_links(text: str) -> list[str]:
    """Extract all [[slug]] wiki-link ids from text."""
    return [m.lower() for m in re.findall(r"\[\[([^\]]+)\]\]", text)]


def _normalize_tech_id(raw: str) -> str:
    """Normalize a technology name to an id slug: 'FastAPI' -> 'fastapi'."""
    return raw.strip().lower().replace(" ", "-")


def _normalize_slug(raw: str) -> str:
    """
    Normalize a raw token to a slug: lowercase, replace spaces and '/' with '-',
    strip non-alphanumeric/hyphen characters.
    e.g. 'async/await' -> 'async-await', 'fetch-api' -> 'fetch-api'
    """
    slug = raw.strip().lower()
    slug = slug.replace("/", "-").replace(" ", "-")
    slug = re.sub(r"[^a-z0-9\-]", "", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug


def _split_compound_tech(tech_id: str, known_ids: set[str]) -> list[str]:
    """
    Resolve compound technology slugs like 'jwt-bcrypt' or 'fetch-api, async/await'.

    First splits on commas (for comma-separated values), normalizes each slug,
    then for any slug not directly known, splits on '-' and returns parts that
    exist as known technology ids.
    Falls back to the full normalized slug if no parts match.
    """
    # Split on commas first to handle comma-separated compound values
    comma_parts = [p.strip() for p in tech_id.split(",") if p.strip()]

    results: list[str] = []
    for part in comma_parts:
        normalized = _normalize_slug(part)
        if normalized in known_ids:
            results.append(normalized)
            continue
        # Try splitting on '-' to find individual known ids
        sub_parts = normalized.split("-")
        matched = [sp for sp in sub_parts if sp in known_ids]
        if matched:
            results.extend(matched)
        else:
            # Neither the full id nor any part matches — return normalized (stub created)
            results.append(normalized)

    return results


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


def _load_technologies(kb_root: Path) -> list[TechnologyNode]:
    nodes: list[TechnologyNode] = []
    tech_dir = kb_root / "technologies"
    for md_file in sorted(tech_dir.glob("*.md")):
        if md_file.stem.startswith("_"):
            continue
        content = md_file.read_text(encoding="utf-8")
        first_line = content.splitlines()[0].strip()
        name = first_line.lstrip("# ").strip()
        nodes.append(TechnologyNode(
            id=md_file.stem,
            name=name,
            description=_extract_overview_paragraph(content),
            category=_extract_field(content, "Category"),
            website=_extract_field(content, "Website"),
            content=content,
        ))
    return nodes


def _load_features(kb_root: Path) -> list[FeatureNode]:
    nodes: list[FeatureNode] = []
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
        backend_ids.add(md_file.stem)
        nodes.append(FeatureNode(
            id=md_file.stem,
            name=name,
            type="backend",
            description=_extract_overview_paragraph(content),
            category=_extract_field(content, "Category"),
            technology_ids=tech_ids,
            content=content,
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
            nodes.append(FeatureNode(
                id=feature_id,
                name=name,
                type="ui",
                description=_extract_overview_paragraph(content),
                category=_extract_field(content, "Category"),
                technology_ids=tech_ids,
                content=content,
            ))

    return nodes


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


def _load_insights(kb_root: Path) -> list[InsightNode]:
    nodes: list[InsightNode] = []
    insights_dir = kb_root / "insights"
    if not insights_dir.is_dir():
        return nodes
    for project_dir in sorted(insights_dir.iterdir()):
        if not project_dir.is_dir() or project_dir.name.startswith("_"):
            continue
        project_id = project_dir.name
        for md_file in sorted(project_dir.glob("*.md")):
            if md_file.stem.startswith("_"):
                continue
            content = md_file.read_text(encoding="utf-8")
            first_line = content.splitlines()[0].strip()
            title = first_line.lstrip("# ").strip()
            nodes.append(InsightNode(
                id=f"{project_id}/{md_file.stem}",
                title=title,
                project_id=project_id,
                category=_extract_field(content, "Category"),
                author=_extract_field(content, "Author").strip("[]").replace("[[", "").replace("]]", ""),
                date=_extract_field(content, "Date"),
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


def _merge_edge(graph, src_label: str, src_id: str,
                rel: str, dst_label: str, dst_id: str) -> None:
    """MERGE an edge between two nodes identified by id."""
    query = (
        f"MATCH (a:{src_label} {{id: $src_id}}), (b:{dst_label} {{id: $dst_id}}) "
        f"MERGE (a)-[:{rel}]->(b)"
    )
    graph.query(query, {"src_id": src_id, "dst_id": dst_id})


def _ensure_stub_technology(graph, tech_id: str, known_ids: set[str]) -> None:
    """Create a minimal stub Technology node if it doesn't exist in known_ids."""
    if tech_id not in known_ids:
        name = tech_id.replace("-", " ").title()
        _merge_node(graph, NodeLabel.TECHNOLOGY, {
            "id": tech_id, "name": name,
            "description": "", "category": "", "website": "",
        })
        known_ids.add(tech_id)


# ---------------------------------------------------------------------------
# New loaders for BusinessGoal and Person
# ---------------------------------------------------------------------------

def _load_business_goals(graph, kb_data: KBData) -> int:
    """MERGE BusinessGoal nodes, then edges to projects (IMPLEMENTED_BY) and features (REQUIRES)."""
    project_ids = {p.id for p in kb_data.projects}
    feature_ids_set: set[str] = set()
    # We don't have direct access to feature ids here, so we'll attempt edges and let MATCH handle misses
    count = 0
    for goal in kb_data.business_goals:
        _merge_node(graph, NodeLabel.BUSINESS_GOAL, {
            "id": goal.id,
            "name": goal.name,
            "description": goal.description,
            "status": goal.status,
            "priority": goal.priority,
        })
        count += 1
        for proj_id in goal.project_ids:
            _merge_edge(graph, NodeLabel.BUSINESS_GOAL, goal.id,
                        RelType.IMPLEMENTED_BY, NodeLabel.PROJECT, proj_id)
        for feat_id in goal.feature_ids:
            _merge_edge(graph, NodeLabel.BUSINESS_GOAL, goal.id,
                        RelType.REQUIRES, NodeLabel.FEATURE, feat_id)
    return count


def _load_people(graph, kb_data: KBData) -> int:
    """MERGE Person nodes, then KNOWS edges to technologies and OWNS edges to projects."""
    count = 0
    for person in kb_data.people:
        _merge_node(graph, NodeLabel.PERSON, {
            "id": person.id,
            "name": person.name,
            "role": person.role,
            "team": person.team,
        })
        count += 1
        for tech_id in person.technology_ids:
            _merge_edge(graph, NodeLabel.PERSON, person.id,
                        RelType.KNOWS, NodeLabel.TECHNOLOGY, tech_id)
        for lang_id in person.language_ids:
            _merge_edge(graph, NodeLabel.PERSON, person.id,
                        RelType.KNOWS, NodeLabel.LANGUAGE, lang_id)
        for proj_id in person.project_ids:
            _merge_edge(graph, NodeLabel.PERSON, person.id,
                        RelType.OWNS, NodeLabel.PROJECT, proj_id)
    return count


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
    technologies = _load_technologies(kb_root)
    tech_ids: set[str] = {t.id for t in technologies}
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
    features = _load_features(kb_root)
    for feat in features:
        _merge_node(graph, NodeLabel.FEATURE, {
            "id": feat.id, "name": feat.name,
            "type": feat.type, "description": feat.description,
            "category": feat.category,
            "content": feat.content,
        })
    counts["Feature"] = len(features)
    logger.info("Imported %d Feature nodes", len(features))

    # Step 5: Project nodes
    kb_data: KBData = parse_kb(source_path)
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

    # Step 6: Capability nodes (extracted from project meta.yaml)
    all_capabilities: set[str] = set()
    for proj in kb_data.projects:
        all_capabilities.update(proj.capabilities)
    for cap_id in sorted(all_capabilities):
        cap_name = cap_id.replace("-", " ").title()
        _merge_node(graph, NodeLabel.CAPABILITY, {"id": cap_id, "name": cap_name})
    counts["Capability"] = len(all_capabilities)
    logger.info("Imported %d Capability nodes", len(all_capabilities))

    # Step 7: Snippet nodes
    snippets = _load_snippets(kb_root)
    for snip in snippets:
        _ensure_stub_technology(graph, snip.technology_id, tech_ids)
        _merge_node(graph, NodeLabel.SNIPPET, {
            "id": snip.id, "name": snip.title, "title": snip.title,
            "language_id": snip.language_id, "technology_id": snip.technology_id,
            "feature_pattern": snip.feature_pattern, "difficulty": snip.difficulty,
            "content": snip.content,
        })
    counts["Snippet"] = len(snippets)
    logger.info("Imported %d Snippet nodes", len(snippets))

    # Step 8: Insight nodes
    insights = _load_insights(kb_root)
    for ins in insights:
        _merge_node(graph, NodeLabel.INSIGHT, {
            "id": ins.id, "name": ins.title, "title": ins.title,
            "project_id": ins.project_id, "category": ins.category,
            "author": ins.author, "date": ins.date, "content": ins.content,
        })
    counts["Insight"] = len(insights)
    logger.info("Imported %d Insight nodes", len(insights))

    # Step 9a: (Project)-[:USES]->(Technology)
    uses_count = 0
    for proj in kb_data.projects:
        for raw_tech in proj.technologies:
            resolved = _split_compound_tech(raw_tech, tech_ids)
            for tech_id in resolved:
                _ensure_stub_technology(graph, tech_id, tech_ids)
                _merge_edge(graph, NodeLabel.PROJECT, proj.id,
                            RelType.USES, NodeLabel.TECHNOLOGY, tech_id)
                uses_count += 1
    counts["USES"] = uses_count

    # Step 9b: (Project)-[:IMPLEMENTS]->(Capability)
    implements_count = 0
    for proj in kb_data.projects:
        for cap_id in proj.capabilities:
            _merge_edge(graph, NodeLabel.PROJECT, proj.id,
                        RelType.IMPLEMENTS, NodeLabel.CAPABILITY, cap_id)
            implements_count += 1
    counts["IMPLEMENTS"] = implements_count

    # Step 9c: (Feature)-[:IMPLEMENTED_WITH]->(Technology)
    impl_with_count = 0
    for feat in features:
        for tech_id in feat.technology_ids:
            _ensure_stub_technology(graph, tech_id, tech_ids)
            _merge_edge(graph, NodeLabel.FEATURE, feat.id,
                        RelType.IMPLEMENTED_WITH, NodeLabel.TECHNOLOGY, tech_id)
            impl_with_count += 1
    counts["IMPLEMENTED_WITH"] = impl_with_count

    # Step 9d: (Snippet)-[:DEMONSTRATES]->(Technology)
    demonstrates_count = 0
    for snip in snippets:
        _merge_edge(graph, NodeLabel.SNIPPET, snip.id,
                    RelType.DEMONSTRATES, NodeLabel.TECHNOLOGY, snip.technology_id)
        demonstrates_count += 1
    counts["DEMONSTRATES"] = demonstrates_count

    # Step 9e: (Snippet)-[:WRITTEN_IN]->(Language)
    written_in_count = 0
    for snip in snippets:
        _merge_edge(graph, NodeLabel.SNIPPET, snip.id,
                    RelType.WRITTEN_IN, NodeLabel.LANGUAGE, snip.language_id)
        written_in_count += 1
    counts["WRITTEN_IN"] = written_in_count

    # Step 9f: (Project)-[:HAS_INSIGHT]->(Insight)
    has_insight_count = 0
    project_ids = [p.id for p in kb_data.projects]
    for ins in insights:
        for proj_id in project_ids:
            if ins.project_id in proj_id:
                _merge_edge(graph, NodeLabel.PROJECT, proj_id,
                            RelType.HAS_INSIGHT, NodeLabel.INSIGHT, ins.id)
                has_insight_count += 1
                break
    counts["HAS_INSIGHT"] = has_insight_count

    # Step 9g: (Capability)-[:MAPS_TO]->(Feature) — exact match, then suffix fallback
    # e.g. "jwt-authentication" -> try "jwt-authentication", then "authentication"
    feature_ids = {f.id for f in features}

    def _resolve_feature(cap_id: str) -> str | None:
        if cap_id in feature_ids:
            return cap_id
        parts = cap_id.split("-")
        for i in range(1, len(parts)):
            candidate = "-".join(parts[i:])
            if candidate in feature_ids:
                return candidate
        return None

    cap_to_feature: dict[str, str] = {}
    maps_to_count = 0
    for cap_id in all_capabilities:
        feat_id = _resolve_feature(cap_id)
        if feat_id:
            cap_to_feature[cap_id] = feat_id
            _merge_edge(graph, NodeLabel.CAPABILITY, cap_id,
                        RelType.MAPS_TO, NodeLabel.FEATURE, feat_id)
            maps_to_count += 1
    counts["MAPS_TO"] = maps_to_count

    # Step 9g2: (Project)-[:PROVIDES]->(Feature) — direct edge resolved via capabilities
    provides_count = 0
    for proj in kb_data.projects:
        seen_features: set[str] = set()
        for cap_id in proj.capabilities:
            feat_id = cap_to_feature.get(cap_id)
            if feat_id and feat_id not in seen_features:
                seen_features.add(feat_id)
                _merge_edge(graph, NodeLabel.PROJECT, proj.id,
                            RelType.PROVIDES, NodeLabel.FEATURE, feat_id)
                provides_count += 1
    counts["PROVIDES"] = provides_count

    # Step 9h: (Project)-[:WRITTEN_IN]->(Language)
    project_written_in_count = 0
    language_ids: set[str] = {lang.id for lang in languages}
    for proj in kb_data.projects:
        for lang_id in proj.language_ids:
            if lang_id in language_ids:
                _merge_edge(graph, NodeLabel.PROJECT, proj.id,
                            RelType.WRITTEN_IN, NodeLabel.LANGUAGE, lang_id)
                project_written_in_count += 1
    counts["PROJECT_WRITTEN_IN"] = project_written_in_count

    # Step 10: BusinessGoal nodes + edges
    bg_count = _load_business_goals(graph, kb_data)
    counts["BusinessGoal"] = bg_count
    logger.info("Imported %d BusinessGoal nodes", bg_count)

    # Step 11: Person nodes + edges
    person_count = _load_people(graph, kb_data)
    counts["Person"] = person_count
    logger.info("Imported %d Person nodes", person_count)

    return counts
