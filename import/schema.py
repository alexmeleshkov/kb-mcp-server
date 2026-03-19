# FalkorDB graph schema - node label constants and graph node dataclasses.
#
# SOURCE OF TRUTH for the graph schema. All other files (CLAUDE.md, tools.py
# docstrings, tests) must match this file.
#
# This file defines:
#   - NodeLabel: string constants for FalkorDB node labels
#   - RelType: string constants for relationship type names
#   - *Node dataclasses: property shapes for each node type
#   - INDEXES: list of (label, property) pairs to create indexes for
#
# FEATURE ID COLLISION RULE:
#   features/admin-panel.md           -> FeatureNode(id="admin-panel",           type="backend")
#   features/ui/admin-panel.md        -> FeatureNode(id="admin-panel-ui",        type="ui")
#   Rule: if a ui stem collides with a backend stem, suffix the ui id with "-ui".

from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Node labels
# ---------------------------------------------------------------------------

class NodeLabel:
    PROJECT       = "Project"
    FEATURE       = "Feature"
    TECHNOLOGY    = "Technology"
    LANGUAGE      = "Language"
    SNIPPET       = "Snippet"
    BUSINESS_GOAL = "BusinessGoal"
    PERSON        = "Person"
    DETAIL        = "Detail"


# ---------------------------------------------------------------------------
# Relationship types
# ---------------------------------------------------------------------------

class RelType:
    HAS   = "HAS"
    USES  = "USES"   # Feature/Project -> Technology
    KNOWS = "KNOWS"  # Person -> Technology
    ABOUT = "ABOUT"  # Detail -> Technology/Feature


# ---------------------------------------------------------------------------
# FalkorDB indexes — created once at import time
# ---------------------------------------------------------------------------

INDEXES: list[tuple[str, str]] = [
    (NodeLabel.PROJECT,       "id"),
    (NodeLabel.FEATURE,       "id"),
    (NodeLabel.TECHNOLOGY,    "id"),
    (NodeLabel.LANGUAGE,      "id"),
    (NodeLabel.SNIPPET,       "id"),
    (NodeLabel.BUSINESS_GOAL, "id"),
    (NodeLabel.PERSON,        "id"),
    (NodeLabel.DETAIL,        "id"),
]


# ---------------------------------------------------------------------------
# Graph node property definitions
# ---------------------------------------------------------------------------

@dataclass
class ProjectNode:
    id: str
    name: str
    description: str
    status: str
    architecture_pattern: str
    content: str = ""


@dataclass
class FeatureNode:
    id: str               # collision rule: ui variant gets "-ui" suffix
    name: str
    type: str             # "backend" | "ui"
    description: str      # first prose paragraph after ## Overview
    category: str         # from **Category**: field
    technology_ids: list[str] = field(default_factory=list)  # from Technologies field
    content: str = ""


@dataclass
class TechnologyNode:
    id: str
    name: str
    description: str      # first prose paragraph after ## Overview
    category: str         # from **Category**: field
    website: str          # from **Website**: field (empty string if absent)
    content: str = ""


@dataclass
class LanguageNode:
    id: str
    name: str
    version: str          # from **Version**: field (empty string if absent)


@dataclass
class SnippetNode:
    id: str
    title: str
    language_id: str      # parent language directory name (e.g. "python")
    technology_id: str    # from **Technology**: field, normalized to slug
    feature_pattern: str  # from **Feature/Pattern**: field
    difficulty: str       # from **Difficulty**: field
    content: str


@dataclass
class BusinessGoalNode:
    id: str
    name: str
    description: str
    status: str
    priority: str


@dataclass
class PersonNode:
    id: str
    name: str
    role: str
    team: str


@dataclass
class DetailNode:
    id: str               # "<entity_id>--<project_id>"
    entity_type: str      # "Technology" | "Feature"
    entity_id: str        # e.g. "fastapi"
    project_id: str       # e.g. "db-chat-nl-master"
    content: str
