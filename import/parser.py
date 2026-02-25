"""
Parser for the ai-knowledge-db KB files.

Reads markdown/yaml files from the KB source directory and returns
structured Python dataclasses. Does not write to FalkorDB.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class Edge:
    src_id: str
    rel_type: str  # "HAS", "USES", "KNOWS"
    dst_id: str


@dataclass
class Project:
    id: str
    name: str
    description: str
    status: str
    architecture_pattern: str


@dataclass
class Feature:
    id: str          # derived from filename stem, e.g. "authentication"
    name: str        # title-cased from first heading or stem
    type: str        # "backend" or "ui"
    content: str


@dataclass
class Technology:
    id: str          # filename stem, e.g. "fastapi"
    name: str        # first heading or title-cased stem
    content: str


@dataclass
class Snippet:
    id: str          # filename stem
    title: str       # first heading
    content: str
    language: str    # from path, e.g. "python"
    technology: str  # inferred from filename prefix, e.g. "fastapi"


@dataclass
class BusinessGoal:
    id: str
    name: str
    description: str
    status: str
    priority: str


@dataclass
class Person:
    id: str
    name: str
    role: str
    team: str


@dataclass
class KBData:
    projects: list[Project] = field(default_factory=list)
    features: list[Feature] = field(default_factory=list)
    technologies: list[Technology] = field(default_factory=list)
    snippets: list[Snippet] = field(default_factory=list)
    business_goals: list[BusinessGoal] = field(default_factory=list)
    people: list[Person] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Rel-type constants
# ---------------------------------------------------------------------------

REL_TYPES = {"uses", "has", "knows"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _first_heading(text: str, fallback: str) -> str:
    """Return text of the first markdown H1 heading, or fallback."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def _stem_to_name(stem: str) -> str:
    """Convert a filename stem to a human-readable name, e.g. 'jwt-bcrypt' -> 'Jwt Bcrypt'."""
    return stem.replace("-", " ").replace("_", " ").title()


def _infer_technology_from_snippet_stem(stem: str) -> str:
    """
    Infer a technology id from a snippet filename stem.
    Snippets follow the convention '<technology>-<description>.md'.
    Returns the first dash-delimited token as the technology id.
    """
    return stem.split("-")[0]


def _is_template_path(path: Path) -> bool:
    """Return True if any part of the path contains '_template'."""
    return any("_template" in part for part in path.parts)


def _extract_bold_field(text: str, field_name: str) -> str:
    """Extract value from bold-field line: **FieldName**: value"""
    pattern = rf"\*\*{re.escape(field_name)}\*\*:\s*(.+)"
    m = re.search(pattern, text)
    return m.group(1).strip() if m else ""


def _first_paragraph(text: str) -> str:
    """Return the first non-empty, non-heading paragraph from text."""
    paragraph_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if paragraph_lines:
                break
            continue
        if not stripped:
            if paragraph_lines:
                break
            continue
        if stripped.startswith(("-", "*", "`", ">")):
            if paragraph_lines:
                break
            continue
        paragraph_lines.append(stripped)
    return " ".join(paragraph_lines)


def _unwrap_wiki_link(token: str) -> str:
    """Strip [[...]] brackets from a wiki-link token if present."""
    token = token.strip()
    m = re.match(r"^\[\[([^\]]+)\]\]$", token)
    return m.group(1).strip() if m else token


def _scan_yaml_edges(src_id: str, data_dict: dict) -> list[Edge]:
    """
    Iterate top-level dict keys; if key.lower() in REL_TYPES,
    create Edge(src_id, key.upper(), dst_id) for each value item.
    Values can be plain strings or [[wiki-link]] wrapped.
    """
    edges: list[Edge] = []
    for key, value in data_dict.items():
        if key.lower() not in REL_TYPES:
            continue
        rel_type = key.upper()
        items: list = value if isinstance(value, list) else [value]
        for item in items:
            dst_id = _unwrap_wiki_link(str(item)).lower()
            if dst_id:
                edges.append(Edge(src_id=src_id, rel_type=rel_type, dst_id=dst_id))
    return edges


def _scan_markdown_edges(src_id: str, content: str, header_lines: int = 25) -> list[Edge]:
    """
    Scan only the first header_lines lines for **fieldname**: val1, val2 patterns.
    If fieldname.lower() in REL_TYPES, create edges.
    Handles both plain IDs and [[wiki-link]] syntax. Splits on commas and spaces.
    """
    edges: list[Edge] = []
    lines = content.splitlines()[:header_lines]
    bold_field_pattern = re.compile(r"^\*\*([^*]+)\*\*:\s*(.+)", re.IGNORECASE)
    for line in lines:
        m = bold_field_pattern.match(line.strip())
        if not m:
            continue
        field_name = m.group(1).strip().lower()
        if field_name not in REL_TYPES:
            continue
        rel_type = field_name.upper()
        raw_values = m.group(2).strip()
        # Split on commas and spaces, then unwrap wiki links
        tokens = re.split(r"[,\s]+", raw_values)
        for token in tokens:
            dst_id = _unwrap_wiki_link(token).lower()
            if dst_id:
                edges.append(Edge(src_id=src_id, rel_type=rel_type, dst_id=dst_id))
    return edges


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def _parse_projects(kb_root: Path) -> tuple[list[Project], list[Edge]]:
    projects: list[Project] = []
    edges: list[Edge] = []
    projects_dir = kb_root / "projects"
    if not projects_dir.is_dir():
        return projects, edges

    for project_dir in sorted(projects_dir.iterdir()):
        if not project_dir.is_dir():
            continue
        if "_template" in project_dir.name:
            continue

        meta_file = project_dir / "meta.yaml"
        if not meta_file.exists():
            continue

        raw = meta_file.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            continue

        proj_id = str(data.get("id", project_dir.name))
        projects.append(Project(
            id=proj_id,
            name=str(data.get("name", project_dir.name)),
            description=str(data.get("description", "")),
            status=str(data.get("status", "")),
            architecture_pattern=str(data.get("architecture_pattern", "")),
        ))
        edges.extend(_scan_yaml_edges(proj_id, data))

    return projects, edges


def _parse_features(kb_root: Path) -> tuple[list[Feature], list[Edge]]:
    features: list[Feature] = []
    edges: list[Edge] = []
    features_dir = kb_root / "features"
    if not features_dir.is_dir():
        return features, edges

    def _collect(directory: Path, feature_type: str) -> None:
        for md_file in sorted(directory.glob("*.md")):
            if _is_template_path(md_file):
                continue
            content = md_file.read_text(encoding="utf-8")
            stem = md_file.stem
            features.append(Feature(
                id=stem,
                name=_first_heading(content, _stem_to_name(stem)),
                type=feature_type,
                content=content,
            ))
            edges.extend(_scan_markdown_edges(stem, content))

    _collect(features_dir, "backend")

    ui_dir = features_dir / "ui"
    if ui_dir.is_dir():
        _collect(ui_dir, "ui")

    return features, edges


def _parse_technologies(kb_root: Path) -> list[Technology]:
    technologies: list[Technology] = []
    tech_dir = kb_root / "technologies"
    if not tech_dir.is_dir():
        return technologies

    for md_file in sorted(tech_dir.glob("*.md")):
        if _is_template_path(md_file):
            continue
        content = md_file.read_text(encoding="utf-8")
        stem = md_file.stem
        technologies.append(Technology(
            id=stem,
            name=_first_heading(content, _stem_to_name(stem)),
            content=content,
        ))

    return technologies


def _parse_snippets(kb_root: Path) -> tuple[list[Snippet], list[Edge]]:
    snippets: list[Snippet] = []
    edges: list[Edge] = []
    languages_dir = kb_root / "languages"
    if not languages_dir.is_dir():
        return snippets, edges

    for lang_dir in sorted(languages_dir.iterdir()):
        if not lang_dir.is_dir():
            continue
        if _is_template_path(lang_dir):
            continue

        snippets_dir = lang_dir / "snippets"
        if not snippets_dir.is_dir():
            continue

        language = lang_dir.name

        for md_file in sorted(snippets_dir.glob("*.md")):
            if _is_template_path(md_file):
                continue
            content = md_file.read_text(encoding="utf-8")
            stem = md_file.stem
            title = _first_heading(content, _stem_to_name(stem))
            # Skip placeholder snippets whose title uses bracket syntax
            if "[" in title:
                continue

            tech_raw = _extract_bold_field(content, "Technology")
            technology = tech_raw.strip().lower().replace(" ", "-") if tech_raw else _infer_technology_from_snippet_stem(stem)

            snippet = Snippet(
                id=stem,
                title=title,
                content=content,
                language=language,
                technology=technology,
            )
            snippets.append(snippet)

            # Language HAS Snippet edge (from directory structure)
            edges.append(Edge(src_id=language, rel_type="HAS", dst_id=stem))
            # Technology HAS Snippet edge (Technology→Snippet direction)
            if technology:
                edges.append(Edge(src_id=technology, rel_type="HAS", dst_id=stem))

    return snippets, edges


def _parse_business_goals(kb_root: Path) -> tuple[list[BusinessGoal], list[Edge]]:
    goals: list[BusinessGoal] = []
    edges: list[Edge] = []
    goals_dir = kb_root / "business-goals"
    if not goals_dir.is_dir():
        return goals, edges

    for md_file in sorted(goals_dir.glob("*.md")):
        if _is_template_path(md_file):
            continue
        content = md_file.read_text(encoding="utf-8")
        stem = md_file.stem
        name = _first_heading(content, _stem_to_name(stem))
        description = _first_paragraph(content)
        status = _extract_bold_field(content, "Status")
        priority = _extract_bold_field(content, "Priority")
        goals.append(BusinessGoal(
            id=stem,
            name=name,
            description=description,
            status=status,
            priority=priority,
        ))
        edges.extend(_scan_markdown_edges(stem, content))

    return goals, edges


def _parse_people(kb_root: Path) -> tuple[list[Person], list[Edge]]:
    people: list[Person] = []
    edges: list[Edge] = []
    people_dir = kb_root / "people"
    if not people_dir.is_dir():
        return people, edges

    for yaml_file in sorted(people_dir.glob("*.yaml")):
        if _is_template_path(yaml_file):
            continue
        raw = yaml_file.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            continue
        stem = yaml_file.stem
        people.append(Person(
            id=stem,
            name=str(data.get("name", stem)),
            role=str(data.get("role", "")),
            team=str(data.get("team", "")),
        ))
        edges.extend(_scan_yaml_edges(stem, data))

    return people, edges


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_kb(source_path: str) -> KBData:
    """
    Read all KB files from source_path and return a KBData instance.

    Args:
        source_path: Path to the docs/kb directory of ai-knowledge-db.

    Returns:
        KBData with projects, features, technologies, snippets,
        business_goals, people, and edges populated.
    """
    kb_root = Path(source_path).resolve()

    projects, project_edges = _parse_projects(kb_root)
    features, feature_edges = _parse_features(kb_root)
    technologies = _parse_technologies(kb_root)
    snippets, snippet_edges = _parse_snippets(kb_root)
    business_goals, goal_edges = _parse_business_goals(kb_root)
    people, people_edges = _parse_people(kb_root)

    all_edges = project_edges + feature_edges + snippet_edges + goal_edges + people_edges

    return KBData(
        projects=projects,
        features=features,
        technologies=technologies,
        snippets=snippets,
        business_goals=business_goals,
        people=people,
        edges=all_edges,
    )
