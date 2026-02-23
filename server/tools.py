"""
MCP tool definitions for the KB knowledge graph server.

All tool handlers are synchronous — the MCP SDK runs them in a thread pool.
This avoids rewriting queries.py for async.

Tools wrap the 10 functions in server/queries.py and format their results
as readable text strings for agents.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from server.queries import (
    search_technologies,
    get_project,
    find_projects_by_technology,
    get_feature,
    find_snippets_by_technology,
    find_snippets_by_language,
    multi_hop_project_snippets,
    get_business_goal,
    find_projects_by_language,
    get_person,
)


def register_tools(mcp: FastMCP) -> None:
    """Register all 10 KB query tools on the MCP server instance."""

    @mcp.tool()
    def search_technologies_tool(keyword: str) -> str:
        """Search for technologies in the knowledge graph by name or category.

        Use this to discover what technologies are available for a given domain
        (e.g., 'authentication', 'web', 'database', 'streaming').

        Args:
            keyword: Search term matched against technology name and category (case-insensitive).
        """
        results = search_technologies(keyword)
        if not results:
            return f"No technologies found matching '{keyword}'."
        lines = [f"Technologies matching '{keyword}':\n"]
        for t in results:
            lines.append(f"  {t['id']}: {t['name']}")
            if t["category"]:
                lines.append(f"    Category: {t['category']}")
            if t["description"]:
                lines.append(f"    {t['description'][:200]}")
            if t["website"]:
                lines.append(f"    Website: {t['website']}")
        return "\n".join(lines)

    @mcp.tool()
    def get_project_tool(project_id: str) -> str:
        """Get full details for a project: description, technologies used, capabilities, and languages.

        Args:
            project_id: The project slug identifier (e.g., 'db-chat-nl-master').
        """
        project = get_project(project_id)
        if project is None:
            return f"Project '{project_id}' not found."
        lines = [
            f"Project: {project['name']} ({project['id']})",
            f"Status: {project['status']}",
            f"Architecture: {project['architecture_pattern']}",
            f"Description: {project['description']}",
            "",
            f"Technologies ({len(project['technologies'])}):",
        ]
        for t in sorted(project["technologies"]):
            lines.append(f"  - {t}")
        lines.append(f"\nCapabilities ({len(project['capabilities'])}):")
        for c in sorted(project["capabilities"]):
            lines.append(f"  - {c}")
        if project.get("languages"):
            lines.append(f"\nLanguages ({len(project['languages'])}):")
            for lang in sorted(project["languages"]):
                lines.append(f"  - {lang}")
        return "\n".join(lines)

    @mcp.tool()
    def find_projects_by_technology_tool(tech_id: str) -> str:
        """Find all projects that use a specific technology.

        Args:
            tech_id: Technology slug identifier (e.g., 'fastapi', 'postgresql', 'jwt').
        """
        projects = find_projects_by_technology(tech_id)
        if not projects:
            return f"No projects found using technology '{tech_id}'."
        lines = [f"Projects using '{tech_id}':\n"]
        for p in projects:
            lines.append(f"  {p['id']}: {p['name']} [{p['status']}]")
            if p["description"]:
                lines.append(f"    {p['description'][:200]}")
        return "\n".join(lines)

    @mcp.tool()
    def get_feature_tool(feature_id: str) -> str:
        """Get details for a feature, including its description and related technologies.

        Features are abstract capabilities (e.g., 'authentication', 'data-streaming').
        Use type 'backend' for system features and 'ui' for visual/interface features.

        Args:
            feature_id: Feature slug identifier (e.g., 'authentication', 'data-streaming',
                        'chat-interface'). Append '-ui' for UI variants (e.g., 'admin-panel-ui').
        """
        feature = get_feature(feature_id)
        if feature is None:
            return f"Feature '{feature_id}' not found."
        lines = [
            f"Feature: {feature['name']} ({feature['id']})",
            f"Type: {feature['type']}",
        ]
        if feature["category"]:
            lines.append(f"Category: {feature['category']}")
        if feature["description"]:
            lines.append(f"Description: {feature['description']}")
        if feature["technologies"]:
            lines.append(f"\nRelated technologies ({len(feature['technologies'])}):")
            for t in feature["technologies"]:
                lines.append(f"  - {t}")
        return "\n".join(lines)

    @mcp.tool()
    def find_snippets_by_technology_tool(tech_id: str) -> str:
        """Find code snippets that demonstrate a specific technology.

        Returns snippet titles and metadata. Use this to discover available
        code examples for a technology before requesting full snippet content.

        Args:
            tech_id: Technology slug identifier (e.g., 'fastapi', 'postgresql', 'react-hooks').
        """
        snippets = find_snippets_by_technology(tech_id)
        if not snippets:
            return f"No code snippets found for technology '{tech_id}'."
        lines = [f"Code snippets for '{tech_id}':\n"]
        for s in snippets:
            lines.append(f"  [{s['language']}] {s['id']}")
            lines.append(f"    {s['title']}")
            if s["feature_pattern"]:
                lines.append(f"    Pattern: {s['feature_pattern']}")
            if s["difficulty"]:
                lines.append(f"    Difficulty: {s['difficulty']}")
        return "\n".join(lines)

    @mcp.tool()
    def find_snippets_by_language_tool(language: str) -> str:
        """Find all code snippets written in a specific programming language.

        Args:
            language: Programming language slug (e.g., 'python', 'typescript', 'css').
        """
        snippets = find_snippets_by_language(language)
        if not snippets:
            return f"No code snippets found for language '{language}'."
        lines = [f"Code snippets in '{language}' ({len(snippets)} total):\n"]
        for s in snippets:
            lines.append(f"  {s['id']}")
            lines.append(f"    {s['title']}")
            if s["feature_pattern"]:
                lines.append(f"    Pattern: {s['feature_pattern']}")
            if s["difficulty"]:
                lines.append(f"    Difficulty: {s['difficulty']}")
        return "\n".join(lines)

    @mcp.tool()
    def multi_hop_project_snippets_tool(project_id: str) -> str:
        """Find all code snippets reachable from a project via its technologies.

        Traverses: Project -[USES]-> Technology <-[DEMONSTRATES]- Snippet

        This is the primary way to discover code examples relevant to a specific project.
        Results are grouped by technology.

        Args:
            project_id: Project slug identifier (e.g., 'db-chat-nl-master').
        """
        rows = multi_hop_project_snippets(project_id)
        if not rows:
            return f"No snippets found reachable from project '{project_id}'."

        # Group by technology
        by_tech: dict[str, list[dict]] = {}
        for row in rows:
            by_tech.setdefault(row["technology_id"], []).append(row)

        lines = [f"Code snippets reachable from '{project_id}' via technologies:\n"]
        for tech_id in sorted(by_tech):
            lines.append(f"  {tech_id}:")
            for row in by_tech[tech_id]:
                lines.append(f"    [{row['language']}] {row['snippet_id']}")
                lines.append(f"      {row['snippet_title']}")
                if row["feature_pattern"]:
                    lines.append(f"      Pattern: {row['feature_pattern']}")
        return "\n".join(lines)

    @mcp.tool()
    def get_business_goal_tool(goal_id: str) -> str:
        """Get details for a business goal, including related projects and required features.

        Args:
            goal_id: Business goal slug identifier (e.g., 'natural-language-db-query').
        """
        goal = get_business_goal(goal_id)
        if goal is None:
            return f"Business goal '{goal_id}' not found."
        lines = [
            f"Business Goal: {goal['name']} ({goal['id']})",
        ]
        if goal["description"]:
            lines.append(f"Description: {goal['description']}")
        if goal["projects"]:
            lines.append(f"\nImplemented by projects ({len(goal['projects'])}):")
            for p in sorted(goal["projects"]):
                lines.append(f"  - {p}")
        else:
            lines.append("\nImplemented by projects: none")
        if goal["features"]:
            lines.append(f"\nRequires features ({len(goal['features'])}):")
            for f in sorted(goal["features"]):
                lines.append(f"  - {f}")
        else:
            lines.append("\nRequires features: none")
        return "\n".join(lines)

    @mcp.tool()
    def find_projects_by_language_tool(language_id: str) -> str:
        """Find all projects written in a specific programming language.

        Args:
            language_id: Language slug identifier (e.g., 'python', 'typescript', 'go').
        """
        projects = find_projects_by_language(language_id)
        if not projects:
            return f"No projects found written in language '{language_id}'."
        lines = [f"Projects written in '{language_id}':\n"]
        for p in projects:
            lines.append(f"  {p['id']}: {p['name']} [{p['status']}]")
            if p["description"]:
                lines.append(f"    {p['description'][:200]}")
        return "\n".join(lines)

    @mcp.tool()
    def get_person_tool(person_id: str) -> str:
        """Get details for a person, including their known technologies and owned projects.

        Args:
            person_id: Person slug identifier (e.g., 'alice-smith').
        """
        person = get_person(person_id)
        if person is None:
            return f"Person '{person_id}' not found."
        lines = [
            f"Person: {person['name']} ({person['id']})",
        ]
        if person["role"]:
            lines.append(f"Role: {person['role']}")
        if person["email"]:
            lines.append(f"Email: {person['email']}")
        if person["technologies"]:
            lines.append(f"\nKnown technologies ({len(person['technologies'])}):")
            for t in sorted(person["technologies"]):
                lines.append(f"  - {t}")
        else:
            lines.append("\nKnown technologies: none")
        if person["projects"]:
            lines.append(f"\nOwned projects ({len(person['projects'])}):")
            for p in sorted(person["projects"]):
                lines.append(f"  - {p}")
        else:
            lines.append("\nOwned projects: none")
        return "\n".join(lines)
