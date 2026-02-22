"""Tests for import/parser.py using the real KB at ../ai-knowledge-db/docs/kb/."""
import pytest
from pathlib import Path

from import_.parser import parse_kb, KBData, Project, Feature, Technology, Snippet

KB_PATH = str(Path(__file__).parent.parent.parent / "ai-knowledge-db" / "docs" / "kb")


@pytest.fixture(scope="module")
def kb() -> KBData:
    return parse_kb(KB_PATH)


# ---------------------------------------------------------------------------
# Entity counts
# ---------------------------------------------------------------------------

def test_project_count(kb: KBData) -> None:
    assert len(kb.projects) == 1


def test_feature_count(kb: KBData) -> None:
    assert len(kb.features) == 15


def test_feature_backend_count(kb: KBData) -> None:
    assert sum(1 for f in kb.features if f.type == "backend") == 10


def test_feature_ui_count(kb: KBData) -> None:
    assert sum(1 for f in kb.features if f.type == "ui") == 5


def test_technology_count(kb: KBData) -> None:
    assert len(kb.technologies) == 11


def test_snippet_count(kb: KBData) -> None:
    assert len(kb.snippets) == 12


# ---------------------------------------------------------------------------
# Project fields
# ---------------------------------------------------------------------------

def test_project_id(kb: KBData) -> None:
    project = kb.projects[0]
    assert project.id == "db-chat-nl-master"


def test_project_name(kb: KBData) -> None:
    project = kb.projects[0]
    assert project.name == "Database Chat NL (Master)"


def test_project_technologies_count(kb: KBData) -> None:
    project = kb.projects[0]
    assert len(project.technologies) == 9


def test_project_capabilities_count(kb: KBData) -> None:
    project = kb.projects[0]
    assert len(project.capabilities) == 10


def test_project_known_technologies(kb: KBData) -> None:
    project = kb.projects[0]
    assert "fastapi" in project.technologies
    assert "postgresql" in project.technologies
    assert "jwt-bcrypt" in project.technologies


def test_project_known_capabilities(kb: KBData) -> None:
    project = kb.projects[0]
    assert "jwt-authentication" in project.capabilities
    assert "data-streaming" in project.capabilities
    assert "natural-language-sql" in project.capabilities


# ---------------------------------------------------------------------------
# Feature types
# ---------------------------------------------------------------------------

def test_ui_only_features_have_ui_type(kb: KBData) -> None:
    # These ids exist only in features/ui/, not in features/ root
    ui_only_ids = {"authentication-page", "chat-interface", "sidebar-navigation"}
    features_by_id_type = {(f.id, f.type) for f in kb.features}
    for uid in ui_only_ids:
        assert (uid, "ui") in features_by_id_type, f"{uid} should have type='ui'"
        assert (uid, "backend") not in features_by_id_type, (
            f"{uid} should not have type='backend'"
        )


def test_all_feature_types_are_valid(kb: KBData) -> None:
    for feature in kb.features:
        assert feature.type in ("backend", "ui"), (
            f"{feature.id} has unexpected type {feature.type!r}"
        )


def test_feature_has_content(kb: KBData) -> None:
    for feature in kb.features:
        assert feature.content.strip(), f"{feature.id} has empty content"


def test_feature_has_name(kb: KBData) -> None:
    for feature in kb.features:
        assert feature.name.strip(), f"{feature.id} has empty name"


# ---------------------------------------------------------------------------
# Snippets
# ---------------------------------------------------------------------------

def test_snippet_languages(kb: KBData) -> None:
    languages = {s.language for s in kb.snippets}
    assert "python" in languages
    assert "typescript" in languages


def test_python_snippet_count(kb: KBData) -> None:
    assert sum(1 for s in kb.snippets if s.language == "python") == 6


def test_typescript_snippet_count(kb: KBData) -> None:
    assert sum(1 for s in kb.snippets if s.language == "typescript") == 6


def test_snippet_technology_inferred_from_prefix(kb: KBData) -> None:
    by_id = {s.id: s for s in kb.snippets}
    assert by_id["fastapi-jwt-bcrypt-auth"].technology == "fastapi"
    assert by_id["postgresql-connection-pooling"].technology == "postgresql"
    assert by_id["sqlalchemy-orm-dataclass-models"].technology == "sqlalchemy"
    assert by_id["typescript-sse-client-streaming"].technology == "typescript"
    assert by_id["react-context-auth-provider-useAuth"].technology == "react"


def test_snippet_has_title(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert snippet.title.strip(), f"{snippet.id} has empty title"


def test_snippet_has_content(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert snippet.content.strip(), f"{snippet.id} has empty content"


# ---------------------------------------------------------------------------
# Template exclusion
# ---------------------------------------------------------------------------

def test_no_template_projects(kb: KBData) -> None:
    for project in kb.projects:
        assert not project.id.startswith("_"), f"Template project leaked: {project.id}"


def test_no_template_features(kb: KBData) -> None:
    for feature in kb.features:
        assert not feature.id.startswith("_"), f"Template feature leaked: {feature.id}"


def test_no_template_technologies(kb: KBData) -> None:
    for tech in kb.technologies:
        assert not tech.id.startswith("_"), f"Template technology leaked: {tech.id}"


def test_no_template_snippets(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert not snippet.id.startswith("_"), f"Template snippet leaked: {snippet.id}"
