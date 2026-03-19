"""Tests for import/parser.py using the KB at ./kb (KB_SOURCE_PATH).

These tests verify that the parser correctly reads KB files and produces
structured dataclasses + edges. Counts and IDs depend on what's in the KB,
so we test structural invariants rather than hardcoded values.
"""
import pytest
from pathlib import Path

from import_.parser import parse_kb, KBData
from import_.config import config

KB_PATH = config.KB_SOURCE_PATH


@pytest.fixture(scope="module")
def kb() -> KBData:
    return parse_kb(KB_PATH)


# ---------------------------------------------------------------------------
# Structural invariants (work regardless of KB content)
# ---------------------------------------------------------------------------

def test_parse_returns_kbdata(kb: KBData) -> None:
    assert isinstance(kb, KBData)


def test_projects_have_required_fields(kb: KBData) -> None:
    for project in kb.projects:
        assert project.id
        assert project.name


def test_features_have_valid_type(kb: KBData) -> None:
    for feature in kb.features:
        assert feature.type in ("backend", "ui"), (
            f"{feature.id} has unexpected type {feature.type!r}"
        )


def test_features_have_content(kb: KBData) -> None:
    for feature in kb.features:
        assert feature.content.strip(), f"{feature.id} has empty content"


def test_snippets_have_language(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert snippet.language, f"{snippet.id} has empty language"


def test_snippets_have_technology(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert snippet.technology, f"{snippet.id} has empty technology"


def test_snippets_have_content(kb: KBData) -> None:
    for snippet in kb.snippets:
        assert snippet.content.strip(), f"{snippet.id} has empty content"


def test_no_template_entities(kb: KBData) -> None:
    for project in kb.projects:
        assert "_template" not in project.id, f"Template leaked: {project.id}"
    for feature in kb.features:
        assert "_template" not in feature.id, f"Template leaked: {feature.id}"
    for tech in kb.technologies:
        assert "_template" not in tech.id, f"Template leaked: {tech.id}"
    for snippet in kb.snippets:
        assert "_template" not in snippet.id, f"Template leaked: {snippet.id}"


# ---------------------------------------------------------------------------
# Edge invariants
# ---------------------------------------------------------------------------

def test_edges_have_valid_rel_types(kb: KBData) -> None:
    valid = {"HAS", "USES", "KNOWS"}
    for edge in kb.edges:
        assert edge.rel_type in valid, f"Unknown rel_type: {edge.rel_type}"


def test_edges_have_non_empty_ids(kb: KBData) -> None:
    for edge in kb.edges:
        assert edge.src_id, f"Edge has empty src_id: {edge}"
        assert edge.dst_id, f"Edge has empty dst_id: {edge}"


def test_projects_produce_uses_edges(kb: KBData) -> None:
    """Projects with uses: in meta.yaml should produce USES edges."""
    if not kb.projects:
        pytest.skip("No projects in KB")
    project_ids = {p.id for p in kb.projects}
    uses_edges = [e for e in kb.edges if e.rel_type == "USES" and e.src_id in project_ids]
    assert len(uses_edges) > 0, "Expected at least one Project-[:USES]->Technology edge"


def test_projects_produce_has_edges(kb: KBData) -> None:
    """Projects with has: in meta.yaml should produce HAS edges."""
    if not kb.projects:
        pytest.skip("No projects in KB")
    project_ids = {p.id for p in kb.projects}
    has_edges = [e for e in kb.edges if e.rel_type == "HAS" and e.src_id in project_ids]
    assert len(has_edges) > 0, "Expected at least one Project-[:HAS]->Feature/Language edge"


def test_snippet_edges_exist(kb: KBData) -> None:
    """Each snippet should produce Language-[:HAS]->Snippet and Technology-[:HAS]->Snippet edges."""
    if not kb.snippets:
        pytest.skip("No snippets in KB")
    snippet_ids = {s.id for s in kb.snippets}
    snippet_edges = [e for e in kb.edges if e.dst_id in snippet_ids]
    assert len(snippet_edges) >= len(kb.snippets), (
        f"Expected at least {len(kb.snippets)} snippet edges, got {len(snippet_edges)}"
    )
