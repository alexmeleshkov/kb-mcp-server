# Draft — pending architect review (docs/schema.md)
#
# DATA ISSUE (flagged by test_parser.py):
# 'admin-panel' exists in both features/ (type='backend') and features/ui/ (type='ui').
# This means a Feature node id is not unique across type boundaries.
# Architect should decide: merge into one node with a types list, keep both with a
# composite id (e.g. 'admin-panel-ui'), or enforce that feature ids are globally unique.
#
# Source of truth for this schema: CLAUDE.md > Knowledge Graph Schema

from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Node labels
# ---------------------------------------------------------------------------

class NodeLabel:
    PROJECT = "Project"
    FEATURE = "Feature"
    TECHNOLOGY = "Technology"
    LANGUAGE = "Language"
    SNIPPET = "Snippet"
    CAPABILITY = "Capability"
    INSIGHT = "Insight"


# ---------------------------------------------------------------------------
# Relationship types
# ---------------------------------------------------------------------------

class RelType:
    USES = "USES"                          # (Project)-[:USES]->(Technology)
    IMPLEMENTS = "IMPLEMENTS"              # (Project)-[:IMPLEMENTS]->(Capability)
    MAPS_TO = "MAPS_TO"                    # (Capability)-[:MAPS_TO]->(Feature)
    IMPLEMENTED_WITH = "IMPLEMENTED_WITH"  # (Feature)-[:IMPLEMENTED_WITH]->(Technology)
    DEMONSTRATES = "DEMONSTRATES"          # (Snippet)-[:DEMONSTRATES]->(Technology)
    WRITTEN_IN = "WRITTEN_IN"              # (Snippet)-[:WRITTEN_IN]->(Language)
    HAS_INSIGHT = "HAS_INSIGHT"            # (Project)-[:HAS_INSIGHT]->(Insight)


# ---------------------------------------------------------------------------
# Graph node property definitions
# (separate from parser.py dataclasses — these represent graph node shapes)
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
    id: str
    name: str
    type: str   # 'backend' | 'ui'


@dataclass
class TechnologyNode:
    id: str
    name: str
    description: str


@dataclass
class LanguageNode:
    id: str
    name: str


@dataclass
class SnippetNode:
    id: str
    title: str
    content: str


@dataclass
class CapabilityNode:
    id: str
    name: str


@dataclass
class InsightNode:
    id: str
    title: str
    content: str
    project_id: str
