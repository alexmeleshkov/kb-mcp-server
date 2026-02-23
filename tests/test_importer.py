"""
Validation tests for the FalkorDB import pipeline.

Runs the 7 validation queries from docs/schema.md against the live FalkorDB
Docker instance (localhost:6379). The import must be run before these tests.

The session-scoped fixture ensures the import has been run exactly once per
test session, so tests are safe to run standalone or after a fresh import.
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
# Q1: Node count minimums
# ---------------------------------------------------------------------------

def test_q1_capability_count(graph) -> None:
    r = graph.query("MATCH (n:Capability) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 10


def test_q1_feature_count(graph) -> None:
    r = graph.query("MATCH (n:Feature) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 12


def test_q1_insight_count(graph) -> None:
    r = graph.query("MATCH (n:Insight) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 4


def test_q1_language_count(graph) -> None:
    r = graph.query("MATCH (n:Language) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 3


def test_q1_project_count(graph) -> None:
    r = graph.query("MATCH (n:Project) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 1


def test_q1_snippet_count(graph) -> None:
    r = graph.query("MATCH (n:Snippet) RETURN count(n) AS c")
    assert r.result_set[0][0] >= 11


def test_q1_technology_count(graph) -> None:
    r = graph.query("MATCH (n:Technology) RETURN count(n) AS c")
    # 11 from .md files + stubs from wiki-links
    assert r.result_set[0][0] >= 11


# ---------------------------------------------------------------------------
# Q2: Project uses expected technologies
# ---------------------------------------------------------------------------

def test_q2_project_technologies(graph) -> None:
    r = graph.query(
        "MATCH (p:Project {id: 'db-chat-nl-master'})-[:USES]->(t:Technology) "
        "RETURN collect(t.id) AS technologies"
    )
    techs = set(r.result_set[0][0])
    # jwt-bcrypt is split into jwt + bcrypt; typescript is a language, not a technology
    required = {
        "fastapi", "anthropic-claude", "postgresql", "react-hooks",
        "sse", "chartjs", "sqlalchemy", "jwt", "bcrypt", "docker",
    }
    assert required <= techs, f"Missing technologies: {required - techs}"


# ---------------------------------------------------------------------------
# Q3: Multi-hop — snippets for technologies used by the project
# ---------------------------------------------------------------------------

def test_q3_multihop_fastapi_snippets(graph) -> None:
    r = graph.query(
        "MATCH (p:Project {id: 'db-chat-nl-master'})-[:USES]->(t:Technology)"
        "<-[:DEMONSTRATES]-(s:Snippet) "
        "WHERE t.id = 'fastapi' "
        "RETURN s.id AS snippet_id ORDER BY s.id"
    )
    snippet_ids = {row[0] for row in r.result_set}
    assert "fastapi-jwt-bcrypt-auth" in snippet_ids
    assert "fastapi-service-layer-pattern" in snippet_ids
    assert "fastapi-sse-streaming" in snippet_ids


def test_q3_multihop_postgresql_snippet(graph) -> None:
    r = graph.query(
        "MATCH (p:Project {id: 'db-chat-nl-master'})-[:USES]->(t:Technology)"
        "<-[:DEMONSTRATES]-(s:Snippet) "
        "WHERE t.id = 'postgresql' "
        "RETURN s.id AS snippet_id"
    )
    snippet_ids = {row[0] for row in r.result_set}
    assert "postgresql-connection-pooling" in snippet_ids


def test_q3_multihop_sqlalchemy_snippet(graph) -> None:
    r = graph.query(
        "MATCH (p:Project {id: 'db-chat-nl-master'})-[:USES]->(t:Technology)"
        "<-[:DEMONSTRATES]-(s:Snippet) "
        "WHERE t.id = 'sqlalchemy' "
        "RETURN s.id AS snippet_id"
    )
    snippet_ids = {row[0] for row in r.result_set}
    assert "sqlalchemy-orm-dataclass-models" in snippet_ids


# ---------------------------------------------------------------------------
# Q4: Feature → technology links
# ---------------------------------------------------------------------------

def test_q4_authentication_technologies(graph) -> None:
    r = graph.query(
        "MATCH (f:Feature {id: 'authentication'})-[:IMPLEMENTED_WITH]->(t:Technology) "
        "RETURN collect(t.id) AS technologies"
    )
    techs = set(r.result_set[0][0])
    assert "jwt" in techs
    assert "bcrypt" in techs
    assert "fastapi" in techs


# ---------------------------------------------------------------------------
# Q5: Capability → feature mapping
# ---------------------------------------------------------------------------

def test_q5_capability_feature_mapping(graph) -> None:
    r = graph.query(
        "MATCH (c:Capability)-[:MAPS_TO]->(f:Feature) "
        "RETURN c.id AS capability, f.id AS feature ORDER BY c.id"
    )
    mapping = {row[0]: row[1] for row in r.result_set}
    # Capabilities now named <tech>-<feature> to distinguish from abstract features
    assert mapping.get("sse-data-streaming") == "data-streaming"
    assert mapping.get("chartjs-data-visualization") == "data-visualization"
    assert mapping.get("sse-real-time-chat") == "real-time-chat"
    assert mapping.get("jwt-authentication") == "authentication"
    # react-admin-panel maps to backend feature (not admin-panel-ui)
    assert mapping.get("react-admin-panel") == "admin-panel"


def test_q5_maps_to_edge_count(graph) -> None:
    r = graph.query("MATCH (c:Capability)-[:MAPS_TO]->(f:Feature) RETURN count(*) AS c")
    assert r.result_set[0][0] >= 9


# ---------------------------------------------------------------------------
# Q6: Project insights
# ---------------------------------------------------------------------------

def test_q6_project_insight_count(graph) -> None:
    r = graph.query(
        "MATCH (p:Project)-[:HAS_INSIGHT]->(i:Insight) "
        "RETURN count(*) AS c"
    )
    assert r.result_set[0][0] >= 4


def test_q6_project_insight_ids(graph) -> None:
    r = graph.query(
        "MATCH (p:Project {id: 'db-chat-nl-master'})-[:HAS_INSIGHT]->(i:Insight) "
        "RETURN i.id AS insight_id ORDER BY i.id"
    )
    insight_ids = {row[0] for row in r.result_set}
    assert "db-chat-nl/background-task-manager" in insight_ids
    assert "db-chat-nl/conversation-service-wrapper" in insight_ids
    assert "db-chat-nl/domain-specific-few-shot-examples" in insight_ids
    assert "db-chat-nl/query-validation-lru-cache" in insight_ids


# ---------------------------------------------------------------------------
# Q7: Snippets written in Python
# ---------------------------------------------------------------------------

def test_q7_python_snippet_count(graph) -> None:
    r = graph.query(
        "MATCH (s:Snippet)-[:WRITTEN_IN]->(l:Language {id: 'python'}) "
        "RETURN count(s) AS count"
    )
    assert r.result_set[0][0] >= 6


def test_q7_python_snippet_ids(graph) -> None:
    r = graph.query(
        "MATCH (s:Snippet)-[:WRITTEN_IN]->(l:Language {id: 'python'}) "
        "RETURN collect(s.id) AS snippets"
    )
    snippets = set(r.result_set[0][0])
    required = {
        "fastapi-jwt-bcrypt-auth",
        "fastapi-sse-streaming",
        "fastapi-service-layer-pattern",
        "postgresql-connection-pooling",
        "sqlalchemy-orm-dataclass-models",
        "anthropic-claude-tool-use-streaming",
    }
    assert required <= snippets, f"Missing snippets: {required - snippets}"


# ---------------------------------------------------------------------------
# Collision resolution: admin-panel-ui and data-visualization-ui nodes exist
# ---------------------------------------------------------------------------

def test_admin_panel_ui_node_exists(graph) -> None:
    r = graph.query("MATCH (f:Feature {id: 'admin-panel-ui'}) RETURN f.id, f.type")
    assert len(r.result_set) == 1
    assert r.result_set[0][1] == "ui"


def test_data_visualization_ui_node_exists(graph) -> None:
    r = graph.query("MATCH (f:Feature {id: 'data-visualization-ui'}) RETURN f.id, f.type")
    assert len(r.result_set) == 1
    assert r.result_set[0][1] == "ui"


def test_admin_panel_backend_node_still_exists(graph) -> None:
    r = graph.query("MATCH (f:Feature {id: 'admin-panel'}) RETURN f.id, f.type")
    assert len(r.result_set) == 1
    assert r.result_set[0][1] == "backend"


def test_both_admin_panel_nodes_distinct(graph) -> None:
    r = graph.query(
        "MATCH (f:Feature) WHERE f.id IN ['admin-panel', 'admin-panel-ui'] "
        "RETURN f.id, f.type ORDER BY f.id"
    )
    assert len(r.result_set) == 2
    ids = {row[0] for row in r.result_set}
    assert "admin-panel" in ids
    assert "admin-panel-ui" in ids
