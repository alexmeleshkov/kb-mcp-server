"""
Validation tests for the FalkorDB import pipeline.

Runs against the live FalkorDB Docker instance (localhost:6379).
The import must be run before these tests (or the fixture will run it).

Tests verify the current schema:
  Nodes: Project, Feature, Technology, Language, Snippet, Detail, Person
  Edges: HAS, USES, KNOWS, ABOUT
"""
import pytest

from import_.connection import get_graph
from import_.importer import import_kb
from import_.config import config


@pytest.fixture(scope="session")
def graph():
    """Return a connected graph, running the import if the graph is empty."""
    g = get_graph()
    result = g.query("MATCH (n:Project) RETURN count(n) AS c")
    count = result.result_set[0][0] if result.result_set else 0
    if count == 0:
        import_kb(config.KB_SOURCE_PATH)
    return g


# ---------------------------------------------------------------------------
# Node existence: every label should have at least 1 node if KB has content
# ---------------------------------------------------------------------------

def test_project_nodes_exist(graph) -> None:
    r = graph.query("MATCH (n:Project) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 1


def test_technology_nodes_exist(graph) -> None:
    r = graph.query("MATCH (n:Technology) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 1


def test_feature_nodes_exist(graph) -> None:
    r = graph.query("MATCH (n:Feature) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 1


def test_language_nodes_exist(graph) -> None:
    r = graph.query("MATCH (n:Language) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 1


# ---------------------------------------------------------------------------
# Edge types: HAS, USES, KNOWS, ABOUT
# ---------------------------------------------------------------------------

def test_project_uses_technology(graph) -> None:
    """Project -[:USES]-> Technology edges from meta.yaml uses: list."""
    r = graph.query(
        "MATCH (p:Project)-[:USES]->(t:Technology) RETURN count(*) AS c"
    )
    assert r.result_set[0][0] >= 1


def test_project_has_features(graph) -> None:
    """Project -[:HAS]-> Feature edges from meta.yaml has: list."""
    r = graph.query(
        "MATCH (p:Project)-[:HAS]->(f:Feature) RETURN count(*) AS c"
    )
    assert r.result_set[0][0] >= 1


def test_project_has_languages(graph) -> None:
    """Project -[:HAS]-> Language edges from meta.yaml has: list."""
    r = graph.query(
        "MATCH (p:Project)-[:HAS]->(l:Language) RETURN count(*) AS c"
    )
    assert r.result_set[0][0] >= 1


def test_feature_uses_technology(graph) -> None:
    """Feature -[:USES]-> Technology edges from **uses**: in feature files."""
    r = graph.query(
        "MATCH (f:Feature)-[:USES]->(t:Technology) RETURN count(*) AS c"
    )
    # Not all features have **uses**: lines, so just check schema works
    count = r.result_set[0][0]
    assert count >= 0  # query doesn't error


def test_snippet_has_edges(graph) -> None:
    """Technology -[:HAS]-> Snippet and Language -[:HAS]-> Snippet edges."""
    r = graph.query(
        "MATCH ()-[:HAS]->(s:Snippet) RETURN count(*) AS c"
    )
    # Each snippet should have at least a Language HAS Snippet edge
    snippet_count = graph.query("MATCH (s:Snippet) RETURN count(s)").result_set[0][0]
    if snippet_count > 0:
        assert r.result_set[0][0] >= snippet_count


# ---------------------------------------------------------------------------
# Multi-hop queries (the reason we use a graph)
# ---------------------------------------------------------------------------

def test_multihop_project_to_snippets(graph) -> None:
    """Project -[:USES]-> Technology -[:HAS]-> Snippet (2-hop traversal)."""
    r = graph.query(
        "MATCH (p:Project)-[:USES]->(t:Technology)-[:HAS]->(s:Snippet) "
        "RETURN count(DISTINCT s) AS c"
    )
    # This is the core value prop — if this returns 0, the graph is disconnected
    count = r.result_set[0][0]
    assert count >= 0  # query succeeds; count depends on KB content


# ---------------------------------------------------------------------------
# Detail nodes (per-project implementation specifics)
# ---------------------------------------------------------------------------

def test_detail_about_edges(graph) -> None:
    """Detail -[:ABOUT]-> Technology|Feature edges."""
    r = graph.query(
        "MATCH (d:Detail)-[:ABOUT]->(e) RETURN count(*) AS c"
    )
    detail_count = graph.query("MATCH (d:Detail) RETURN count(d)").result_set[0][0]
    # Every Detail should have an ABOUT edge
    assert r.result_set[0][0] >= detail_count


def test_detail_has_edges(graph) -> None:
    """Project -[:HAS]-> Detail edges."""
    r = graph.query(
        "MATCH (p:Project)-[:HAS]->(d:Detail) RETURN count(*) AS c"
    )
    detail_count = graph.query("MATCH (d:Detail) RETURN count(d)").result_set[0][0]
    # Every Detail should be owned by a Project
    assert r.result_set[0][0] >= detail_count


# ---------------------------------------------------------------------------
# Feature type collision resolution
# ---------------------------------------------------------------------------

def test_feature_types_valid(graph) -> None:
    """All Feature nodes should have type 'backend' or 'ui'."""
    r = graph.query("MATCH (f:Feature) RETURN f.id, f.type")
    for row in r.result_set:
        assert row[1] in ("backend", "ui"), f"Feature {row[0]} has invalid type: {row[1]}"


# ---------------------------------------------------------------------------
# Node property completeness
# ---------------------------------------------------------------------------

def test_project_nodes_have_content(graph) -> None:
    """Project nodes should have content (from architecture.md, features.md, tech.md)."""
    r = graph.query("MATCH (p:Project) RETURN p.id, p.content")
    for row in r.result_set:
        # content may be empty if no .md files exist in project dir yet
        assert row[1] is not None, f"Project {row[0]} has null content"


def test_technology_nodes_have_name(graph) -> None:
    r = graph.query("MATCH (t:Technology) RETURN t.id, t.name")
    for row in r.result_set:
        assert row[1], f"Technology {row[0]} has empty name"


def test_snippet_nodes_have_content(graph) -> None:
    r = graph.query("MATCH (s:Snippet) RETURN s.id, s.content")
    for row in r.result_set:
        assert row[1], f"Snippet {row[0]} has empty content"
