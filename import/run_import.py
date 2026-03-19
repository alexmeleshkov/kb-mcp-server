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
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Drop the graph before importing (clean slate)",
    )
    args = parser.parse_args()

    if args.drop:
        from .connection import get_graph
        try:
            get_graph().delete()
            print("Graph dropped.")
        except Exception:
            pass  # Graph didn't exist yet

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
    for label in ("Project", "Feature", "Technology", "Language", "Snippet", "Detail", "BusinessGoal", "Person"):
        count = counts.get(label, 0)
        if count:
            print(f"  {label:<14} {count}")

    print()
    print("Edges:")
    for rel in ("HAS", "USES", "KNOWS", "ABOUT"):
        count = counts.get(rel, 0)
        if count:
            print(f"  {rel:<14} {count}")

    node_labels = ("Project", "Feature", "Technology", "Language", "Snippet", "Detail", "BusinessGoal", "Person")
    edge_labels = ("HAS", "USES", "KNOWS", "ABOUT")
    total_nodes = sum(counts.get(l, 0) for l in node_labels)
    total_edges = sum(counts.get(r, 0) for r in edge_labels)
    print()
    print(f"Total nodes: {total_nodes}  |  Total edges: {total_edges}")


if __name__ == "__main__":
    main()
