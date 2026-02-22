"""
CLI entry point for the KB import pipeline.

Usage:
    python -m import.run_import
    python -m import.run_import --source /path/to/ai-knowledge-db/docs/kb
"""
import argparse
import logging
import sys

from .config import config
from .importer import import_kb

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(message)s",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import KB files into FalkorDB")
    parser.add_argument(
        "--source",
        default=config.KB_SOURCE_PATH,
        help=f"Path to docs/kb directory (default: {config.KB_SOURCE_PATH})",
    )
    args = parser.parse_args()

    print(f"Importing KB from: {args.source}")
    print(f"Target graph:      {config.GRAPH_NAME} @ {config.FALKORDB_HOST}:{config.FALKORDB_PORT}")
    print()

    try:
        counts = import_kb(args.source)
    except Exception as e:
        print(f"ERROR: Import failed: {e}", file=sys.stderr)
        sys.exit(1)

    print("Import complete.")
    print()
    print("Nodes:")
    for label in ("Project", "Feature", "Technology", "Language", "Snippet", "Capability", "Insight"):
        count = counts.get(label, 0)
        print(f"  {label:<12} {count}")

    print()
    print("Edges:")
    for rel in ("USES", "IMPLEMENTS", "IMPLEMENTED_WITH", "DEMONSTRATES", "WRITTEN_IN", "HAS_INSIGHT", "MAPS_TO"):
        count = counts.get(rel, 0)
        print(f"  {rel:<20} {count}")

    total_nodes = sum(counts.get(l, 0) for l in ("Project", "Feature", "Technology", "Language", "Snippet", "Capability", "Insight"))
    total_edges = sum(counts.get(r, 0) for r in ("USES", "IMPLEMENTS", "IMPLEMENTED_WITH", "DEMONSTRATES", "WRITTEN_IN", "HAS_INSIGHT", "MAPS_TO"))
    print()
    print(f"Total nodes: {total_nodes}  |  Total edges: {total_edges}")


if __name__ == "__main__":
    main()
