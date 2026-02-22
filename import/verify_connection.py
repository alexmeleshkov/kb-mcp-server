"""
Verify FalkorDB connectivity and basic read/write operations.

Run with:
    python -m import.verify_connection
"""
import sys
from .connection import get_graph


def verify() -> bool:
    try:
        graph = get_graph()

        # Create a test node
        graph.query("CREATE (n:_VerifyTest {msg: 'ok'})")

        # Read it back
        result = graph.query("MATCH (n:_VerifyTest) RETURN n.msg")
        rows = result.result_set
        assert rows and rows[0][0] == "ok", f"Unexpected result: {rows}"

        # Clean up
        graph.query("MATCH (n:_VerifyTest) DELETE n")

        print("FalkorDB connection OK")
        return True

    except Exception as e:
        print(f"FalkorDB connection FAILED: {e}", file=sys.stderr)
        return False


if __name__ == "__main__":
    sys.exit(0 if verify() else 1)
