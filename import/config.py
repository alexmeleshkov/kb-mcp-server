from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()


@dataclass(frozen=True)
class Config:
    FALKORDB_HOST: str
    FALKORDB_PORT: int
    FALKORDB_PASSWORD: str
    GRAPH_NAME: str
    KB_SOURCE_PATH: str


config = Config(
    FALKORDB_HOST=os.getenv("FALKORDB_HOST", "localhost"),
    FALKORDB_PORT=int(os.getenv("FALKORDB_PORT", "6379")),
    FALKORDB_PASSWORD=os.getenv("FALKORDB_PASSWORD", ""),
    GRAPH_NAME=os.getenv("GRAPH_NAME", "knowledge_base"),
    KB_SOURCE_PATH=os.getenv("KB_SOURCE_PATH", "../ai-knowledge-db/docs/kb"),
)
