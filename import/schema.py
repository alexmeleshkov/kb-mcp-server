# FalkorDB graph schema - node label constants and graph node dataclasses.
#
# SOURCE OF TRUTH: docs/schema.md
#
# This file defines:
#   - NodeLabel: string constants for FalkorDB node labels
#   - RelType: string constants for relationship type names
#   - *Node dataclasses: property shapes for each node type
#
# Every property name and type here must match docs/schema.md exactly.
# When schema.md changes, update this file in the same commit.
#
# ADMIN-PANEL DUPLICATE RESOLUTION (docs/schema.md section 2):
#   features/admin-panel.md      -> FeatureNode(id="admin-panel",          type="backend")
#   features/ui/admin-panel.md   -> FeatureNode(id="admin-panel-ui",       type="ui")
#   features/data-visualization.md    -> FeatureNode(id="data-visualization",     type="backend")
#   features/ui/data-visualization.md -> FeatureNode(id="data-visualization-ui",  type="ui")
# The parser must apply the -ui suffix when a ui stem collides with a backend stem.

from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Node labels
# ---------------------------------------------------------------------------

class NodeLabel:
    PROJECT    = "Project"
    FEATURE    = "Feature"
    TECHNOLOGY = "Technology"
    LANGUAGE   = "Language"
    SNIPPET    = "Snippet"
    CAPABILITY = "Capability"
    INSIGHT    = "Insight"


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


# ---------------------------------------------------------------------------
# Graph node property definitions
# (separate from parser.py dataclasses -- these represent graph node shapes)
# ---------------------------------------------------------------------------

@dataclass
class ProjectNode:
    id: str
    name: str
    description: str
    status: str
    architecture_pattern: str


@dataclass
class FeatureNode:
    id: str    # composite id rule: if ui stem collides with backend stem, suffix with "-ui"
    name: str
    type: str  # "backend" | "ui"


@dataclass
class TechnologyNode:
    id: str
    name: str
    description: str  # first paragraph from technology file, max 500 chars; empty string if absent


@dataclass
class LanguageNode:
    id: str
    name: str


@dataclass
class SnippetNode:
    id: str
    title: str
    language: str    # parent language directory name
    technology: str  # first dash-delimited token of filename stem
    content: str


@dataclass
class CapabilityNode:
    id: str
    name: str


@dataclass
class InsightNode:
    id: str          # format: "<project_id>/<filename-stem>"
    title: str
    content: str
    project_id: str  # parent directory name under insights/ (may differ from Project.id)
