"""
FalkorDB query functions for the MCP server.

Plain Python functions — not MCP tools yet. Each function queries the graph
and returns plain dicts. MCP tool wrappers are added in tools.py.
"""
from __future__ import annotations

import sys
import os

# Allow running standalone: resolve import/ via sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from import_.connection import get_graph


def search_technologies(keyword: str) -> list[dict]:
    """
    Find Technology nodes whose name or category contains keyword (case-insensitive).

    Returns list of {id, name, description, category, website}.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (t:Technology) "
        "WHERE toLower(t.name) CONTAINS toLower($kw) "
        "   OR toLower(t.category) CONTAINS toLower($kw) "
        "RETURN t.id, t.name, t.description, t.category, t.website "
        "ORDER BY t.name",
        {"kw": keyword},
    )
    return [
        {
            "id": row[0],
            "name": row[1],
            "description": row[2],
            "category": row[3],
            "website": row[4],
        }
        for row in result.result_set
    ]


def get_project(project_id: str) -> dict | None:
    """
    Return full details for a project: node properties + technologies + capabilities + languages.

    Returns None if the project does not exist.
    """
    graph = get_graph()

    # Node properties
    r = graph.query(
        "MATCH (p:Project {id: $id}) "
        "RETURN p.id, p.name, p.description, p.status, p.architecture_pattern",
        {"id": project_id},
    )
    if not r.result_set:
        return None

    row = r.result_set[0]
    project: dict = {
        "id": row[0],
        "name": row[1],
        "description": row[2],
        "status": row[3],
        "architecture_pattern": row[4],
    }

    # Technologies via [:USES]
    rt = graph.query(
        "MATCH (p:Project {id: $id})-[:USES]->(t:Technology) "
        "RETURN t.id ORDER BY t.id",
        {"id": project_id},
    )
    project["technologies"] = [row[0] for row in rt.result_set]

    # Capabilities via [:IMPLEMENTS]
    rc = graph.query(
        "MATCH (p:Project {id: $id})-[:IMPLEMENTS]->(c:Capability) "
        "RETURN c.id ORDER BY c.id",
        {"id": project_id},
    )
    project["capabilities"] = [row[0] for row in rc.result_set]

    # Features via [:PROVIDES]
    rf = graph.query(
        "MATCH (p:Project {id: $id})-[:PROVIDES]->(f:Feature) "
        "RETURN f.id ORDER BY f.id",
        {"id": project_id},
    )
    project["features"] = [row[0] for row in rf.result_set]

    # Languages via [:WRITTEN_IN]
    rl = graph.query(
        "MATCH (proj:Project {id: $id})-[:WRITTEN_IN]->(l:Language) "
        "RETURN l.id ORDER BY l.id",
        {"id": project_id},
    )
    project["languages"] = [row[0] for row in rl.result_set]

    return project


def find_projects_by_technology(tech_id: str) -> list[dict]:
    """
    Return all projects that use the given technology.

    Returns list of {id, name, description, status}.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (p:Project)-[:USES]->(t:Technology {id: $id}) "
        "RETURN p.id, p.name, p.description, p.status "
        "ORDER BY p.name",
        {"id": tech_id},
    )
    return [
        {
            "id": row[0],
            "name": row[1],
            "description": row[2],
            "status": row[3],
        }
        for row in result.result_set
    ]


def get_feature(feature_id: str) -> dict | None:
    """
    Return a feature node and its related technologies.

    Returns None if the feature does not exist.
    """
    graph = get_graph()

    r = graph.query(
        "MATCH (f:Feature {id: $id}) "
        "RETURN f.id, f.name, f.type, f.description, f.category",
        {"id": feature_id},
    )
    if not r.result_set:
        return None

    row = r.result_set[0]
    feature: dict = {
        "id": row[0],
        "name": row[1],
        "type": row[2],
        "description": row[3],
        "category": row[4],
    }

    rt = graph.query(
        "MATCH (f:Feature {id: $id})-[:IMPLEMENTED_WITH]->(t:Technology) "
        "RETURN t.id ORDER BY t.id",
        {"id": feature_id},
    )
    feature["technologies"] = [row[0] for row in rt.result_set]

    rp = graph.query(
        "MATCH (p:Project)-[:PROVIDES]->(f:Feature {id: $id}) "
        "RETURN p.id, p.name ORDER BY p.id",
        {"id": feature_id},
    )
    feature["projects"] = [{"id": row[0], "name": row[1]} for row in rp.result_set]

    return feature


def find_snippets_by_technology(tech_id: str) -> list[dict]:
    """
    Return code snippets that demonstrate the given technology, including language.

    Returns list of {id, title, language_id, technology_id, feature_pattern, difficulty}.
    Content is excluded to keep responses concise; call get_snippet() for full content.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (s:Snippet)-[:DEMONSTRATES]->(t:Technology {id: $id}) "
        "MATCH (s)-[:WRITTEN_IN]->(l:Language) "
        "RETURN s.id, s.title, l.id, s.technology_id, s.feature_pattern, s.difficulty "
        "ORDER BY l.id, s.id",
        {"id": tech_id},
    )
    return [
        {
            "id": row[0],
            "title": row[1],
            "language": row[2],
            "technology_id": row[3],
            "feature_pattern": row[4],
            "difficulty": row[5],
        }
        for row in result.result_set
    ]


def find_snippets_by_language(language: str) -> list[dict]:
    """
    Return all snippets written in the given language (e.g. 'python', 'typescript').

    Returns list of {id, title, language, technology_id, feature_pattern, difficulty}.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (s:Snippet)-[:WRITTEN_IN]->(l:Language {id: $lang}) "
        "RETURN s.id, s.title, l.id, s.technology_id, s.feature_pattern, s.difficulty "
        "ORDER BY s.id",
        {"lang": language},
    )
    return [
        {
            "id": row[0],
            "title": row[1],
            "language": row[2],
            "technology_id": row[3],
            "feature_pattern": row[4],
            "difficulty": row[5],
        }
        for row in result.result_set
    ]


def multi_hop_project_snippets(project_id: str) -> list[dict]:
    """
    Return all snippets reachable via: Project -[:USES]-> Technology <-[:DEMONSTRATES]- Snippet.

    Returns list of {technology_id, snippet_id, snippet_title, language, feature_pattern}.
    Ordered by technology then snippet id.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (p:Project {id: $id})-[:USES]->(t:Technology)<-[:DEMONSTRATES]-(s:Snippet) "
        "MATCH (s)-[:WRITTEN_IN]->(l:Language) "
        "RETURN t.id, s.id, s.title, l.id, s.feature_pattern "
        "ORDER BY t.id, s.id",
        {"id": project_id},
    )
    return [
        {
            "technology_id": row[0],
            "snippet_id": row[1],
            "snippet_title": row[2],
            "language": row[3],
            "feature_pattern": row[4],
        }
        for row in result.result_set
    ]


def get_business_goal(goal_id: str) -> dict | None:
    """
    Return a business goal node with its related projects and features.

    Returns None if the business goal does not exist.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (g:BusinessGoal {id: $goal_id}) "
        "OPTIONAL MATCH (g)-[:IMPLEMENTED_BY]->(p:Project) "
        "OPTIONAL MATCH (g)-[:REQUIRES]->(f:Feature) "
        "RETURN g, collect(DISTINCT p.id) as projects, collect(DISTINCT f.id) as features",
        {"goal_id": goal_id},
    )
    if not result.result_set:
        return None

    row = result.result_set[0]
    node = row[0]
    return {
        "id": node.properties.get("id"),
        "name": node.properties.get("name"),
        "description": node.properties.get("description"),
        "projects": row[1],
        "features": row[2],
    }


def find_projects_by_language(language_id: str) -> list[dict]:
    """
    Return all projects written in the given language.

    Returns list of {id, name, status, description}.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (p:Project)-[:WRITTEN_IN]->(l:Language {id: $language_id}) "
        "RETURN p.id, p.name, p.status, p.description",
        {"language_id": language_id},
    )
    return [
        {
            "id": row[0],
            "name": row[1],
            "status": row[2],
            "description": row[3],
        }
        for row in result.result_set
    ]


def get_person(person_id: str) -> dict | None:
    """
    Return a person node with their known technologies and owned projects.

    Returns None if the person does not exist.
    """
    graph = get_graph()
    result = graph.query(
        "MATCH (p:Person {id: $person_id}) "
        "OPTIONAL MATCH (p)-[:KNOWS]->(t:Technology) "
        "OPTIONAL MATCH (p)-[:OWNS]->(proj:Project) "
        "RETURN p, collect(DISTINCT t.id) as technologies, collect(DISTINCT proj.id) as projects",
        {"person_id": person_id},
    )
    if not result.result_set:
        return None

    row = result.result_set[0]
    node = row[0]
    return {
        "id": node.properties.get("id"),
        "name": node.properties.get("name"),
        "role": node.properties.get("role"),
        "email": node.properties.get("email"),
        "technologies": row[1],
        "projects": row[2],
    }
