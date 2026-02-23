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
class Project:
    id: str
    name: str
    description: str
    status: str
    architecture_pattern: str
    technologies: list[str]
    capabilities: list[str]
    language_ids: list[str] = field(default_factory=list)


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
    feature_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)


@dataclass
class Person:
    id: str
    name: str
    role: str
    team: str
    technology_ids: list[str] = field(default_factory=list)
    language_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)


@dataclass
class KBData:
    projects: list[Project] = field(default_factory=list)
    features: list[Feature] = field(default_factory=list)
    technologies: list[Technology] = field(default_factory=list)
    snippets: list[Snippet] = field(default_factory=list)
    business_goals: list[BusinessGoal] = field(default_factory=list)
    people: list[Person] = field(default_factory=list)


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


def _extract_wiki_links_from_section(text: str, heading: str) -> list[str]:
    """Extract [[slug]] wiki-link ids from a specific ## section."""
    lines = text.splitlines()
    in_section = False
    section_lines: list[str] = []
    for line in lines:
        if re.match(rf"^##\s+{re.escape(heading)}", line):
            in_section = True
            continue
        if in_section:
            if line.startswith("## "):
                break
            section_lines.append(line)
    section_text = "\n".join(section_lines)
    return [m.lower() for m in re.findall(r"\[\[([^\]]+)\]\]", section_text)]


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


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def _parse_projects(kb_root: Path) -> list[Project]:
    projects: list[Project] = []
    projects_dir = kb_root / "projects"
    if not projects_dir.is_dir():
        return projects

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

        projects.append(Project(
            id=str(data.get("id", project_dir.name)),
            name=str(data.get("name", project_dir.name)),
            description=str(data.get("description", "")),
            status=str(data.get("status", "")),
            architecture_pattern=str(data.get("architecture_pattern", "")),
            technologies=[str(t) for t in data.get("technologies", [])],
            capabilities=[str(c) for c in data.get("capabilities", [])],
            language_ids=[str(l) for l in data.get("languages", [])],
        ))

    return projects


def _parse_features(kb_root: Path) -> list[Feature]:
    features: list[Feature] = []
    features_dir = kb_root / "features"
    if not features_dir.is_dir():
        return features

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

    _collect(features_dir, "backend")

    ui_dir = features_dir / "ui"
    if ui_dir.is_dir():
        _collect(ui_dir, "ui")

    return features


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


def _parse_snippets(kb_root: Path) -> list[Snippet]:
    snippets: list[Snippet] = []
    languages_dir = kb_root / "languages"
    if not languages_dir.is_dir():
        return snippets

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
            snippets.append(Snippet(
                id=stem,
                title=title,
                content=content,
                language=language,
                technology=_infer_technology_from_snippet_stem(stem),
            ))

    return snippets


def _parse_business_goals(kb_root: Path) -> list[BusinessGoal]:
    goals: list[BusinessGoal] = []
    goals_dir = kb_root / "business-goals"
    if not goals_dir.is_dir():
        return goals

    for md_file in sorted(goals_dir.glob("*.md")):
        if _is_template_path(md_file):
            continue
        content = md_file.read_text(encoding="utf-8")
        stem = md_file.stem
        name = _first_heading(content, _stem_to_name(stem))
        description = _first_paragraph(content)
        status = _extract_bold_field(content, "Status")
        priority = _extract_bold_field(content, "Priority")
        feature_ids = _extract_wiki_links_from_section(content, "Required Features")
        project_ids = _extract_wiki_links_from_section(content, "Implementation")
        goals.append(BusinessGoal(
            id=stem,
            name=name,
            description=description,
            status=status,
            priority=priority,
            feature_ids=feature_ids,
            project_ids=project_ids,
        ))

    return goals


def _parse_people(kb_root: Path) -> list[Person]:
    people: list[Person] = []
    people_dir = kb_root / "people"
    if not people_dir.is_dir():
        return people

    for yaml_file in sorted(people_dir.glob("*.yaml")):
        if _is_template_path(yaml_file):
            continue
        raw = yaml_file.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            continue
        stem = yaml_file.stem
        expertise = data.get("expertise", {}) or {}
        technology_ids = [str(t) for t in (expertise.get("technologies") or [])]
        language_ids = [str(l) for l in (expertise.get("languages") or [])]
        project_ids = [str(p) for p in (data.get("owns") or [])]
        people.append(Person(
            id=stem,
            name=str(data.get("name", stem)),
            role=str(data.get("role", "")),
            team=str(data.get("team", "")),
            technology_ids=technology_ids,
            language_ids=language_ids,
            project_ids=project_ids,
        ))

    return people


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
        business_goals, and people populated.
    """
    kb_root = Path(source_path).resolve()

    return KBData(
        projects=_parse_projects(kb_root),
        features=_parse_features(kb_root),
        technologies=_parse_technologies(kb_root),
        snippets=_parse_snippets(kb_root),
        business_goals=_parse_business_goals(kb_root),
        people=_parse_people(kb_root),
    )
