# FalkorDB graph schema - node label constants and graph node dataclasses.
#
# SOURCE OF TRUTH: docs/schema.md
#
# This file defines:
#   - NodeLabel: string constants for FalkorDB node labels
#   - RelType: string constants for relationship type names
#   - *Node dataclasses: property shapes for each node type
#   - INDEXES: list of (label, property) pairs to create indexes for
#
# Every property name and type here must match docs/schema.md exactly.
# When schema.md changes, update this file in the same commit.
#
# FEATURE ID COLLISION RULE (docs/schema.md section 2):
#   features/admin-panel.md           -> FeatureNode(id="admin-panel",           type="backend")
#   features/ui/admin-panel.md        -> FeatureNode(id="admin-panel-ui",        type="ui")
#   features/data-visualization.md    -> FeatureNode(id="data-visualization",    type="backend")
#   features/ui/data-visualization.md -> FeatureNode(id="data-visualization-ui", type="ui")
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
    CAPABILITY    = "Capability"
    INSIGHT       = "Insight"
    BUSINESS_GOAL = "BusinessGoal"
    PERSON        = "Person"


# ---------------------------------------------------------------------------
# Relationship types
# ---------------------------------------------------------------------------

class RelType:
    USES             = "USES"              # (Project)-[:USES]->(Technology)
    IMPLEMENTS       = "IMPLEMENTS"        # (Project)-[:IMPLEMENTS]->(Capability)
    MAPS_TO          = "MAPS_TO"           # (Capability)-[:MAPS_TO]->(Feature)
    IMPLEMENTED_WITH = "IMPLEMENTED_WITH"  # (Feature)-[:IMPLEMENTED_WITH]->(Technology)
    DEMONSTRATES     = "DEMONSTRATES"      # (Snippet)-[:DEMONSTRATES]->(Technology)
    WRITTEN_IN       = "WRITTEN_IN"        # (Snippet)-[:WRITTEN_IN]->(Language)
    HAS_INSIGHT      = "HAS_INSIGHT"       # (Project)-[:HAS_INSIGHT]->(Insight)
    IMPLEMENTED_BY   = "IMPLEMENTED_BY"    # (BusinessGoal)-[:IMPLEMENTED_BY]->(Project)
    REQUIRES         = "REQUIRES"          # (BusinessGoal)-[:REQUIRES]->(Feature)
    PROVIDES         = "PROVIDES"          # (Project)-[:PROVIDES]->(Feature)
    KNOWS            = "KNOWS"             # (Person)-[:KNOWS]->(Technology)
    OWNS             = "OWNS"              # (Person)-[:OWNS]->(Project)


# ---------------------------------------------------------------------------
# FalkorDB indexes — created once at import time
# ---------------------------------------------------------------------------

INDEXES: list[tuple[str, str]] = [
    (NodeLabel.PROJECT,       "id"),
    (NodeLabel.FEATURE,       "id"),
    (NodeLabel.TECHNOLOGY,    "id"),
    (NodeLabel.LANGUAGE,      "id"),
    (NodeLabel.SNIPPET,       "id"),
    (NodeLabel.CAPABILITY,    "id"),
    (NodeLabel.INSIGHT,       "id"),
    (NodeLabel.BUSINESS_GOAL, "id"),
    (NodeLabel.PERSON,        "id"),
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
class CapabilityNode:
    id: str
    name: str


@dataclass
class InsightNode:
    id: str               # format: "<project_id>/<filename-stem>"
    title: str
    project_id: str       # parent directory under insights/ (may differ from Project.id)
    category: str         # from **Category**: field
    author: str           # from **Author**: field
    date: str             # from **Date**: field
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
