# Source of truth for this schema: docs/schema.md
#
# DATA ISSUE (resolved in importer.py):
# 'admin-panel' exists in both features/ (type='backend') and features/ui/ (type='ui').
# Resolution: UI feature id is renamed to 'admin-panel-ui' when a backend feature with
# the same id already exists. See schema.md section 6.6 and importer.py for the logic.

from dataclasses import dataclass, field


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
# ---------------------------------------------------------------------------

@dataclass
class ProjectNode:
    id: str
    name: str
    description: str
    status: str
    architecture_pattern: str
    technology_ids: list[str] = field(default_factory=list)   # -> [:USES]
    capability_ids: list[str] = field(default_factory=list)   # -> [:IMPLEMENTS]


@dataclass
class FeatureNode:
    id: str
    name: str
    type: str                  # backend | ui
    description: str
    category: str
    technology_ids: list[str] = field(default_factory=list)   # -> [:IMPLEMENTED_WITH]


@dataclass
class TechnologyNode:
    id: str
    name: str
    description: str
    category: str
    website: str = ""


@dataclass
class LanguageNode:
    id: str
    name: str
    version: str = ""


@dataclass
class SnippetNode:
    id: str
    title: str
    language_id: str
    technology_id: str
    feature_pattern: str
    difficulty: str
    content: str


@dataclass
class CapabilityNode:
    id: str
    name: str


@dataclass
class InsightNode:
    id: str
    title: str
    project_id: str
    category: str
    author: str = ""
    date: str = ""
    content: str = ""


# ---------------------------------------------------------------------------
# Indexes — create before importing data
# FalkorDB Cypher: CREATE INDEX FOR (n:Label) ON (n.property)
# ---------------------------------------------------------------------------

INDEXES: list[tuple[str, str]] = [
    (NodeLabel.PROJECT, "id"),
    (NodeLabel.FEATURE, "id"),
    (NodeLabel.TECHNOLOGY, "id"),
    (NodeLabel.LANGUAGE, "id"),
    (NodeLabel.SNIPPET, "id"),
    (NodeLabel.CAPABILITY, "id"),
    (NodeLabel.INSIGHT, "id"),
]
