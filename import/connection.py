from falkordb import FalkorDB
from .config import config


def get_graph():
    """Return a connected FalkorDB graph object."""
    client = FalkorDB(
        host=config.FALKORDB_HOST,
        port=config.FALKORDB_PORT,
        password=config.FALKORDB_PASSWORD or None,
    )
    return client.select_graph(config.GRAPH_NAME)
