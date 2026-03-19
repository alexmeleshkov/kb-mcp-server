"""
Shared embedding utility using OpenAI text-embedding-3-large (3072 dims).

Used by both the import pipeline (to store embeddings on nodes)
and the MCP server (to embed queries at search time).

Requires OPENAI_API_KEY environment variable.
"""
from __future__ import annotations

import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_DIM = 3072

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def is_embedding_available() -> bool:
    """Check if the OpenAI API key is configured."""
    return bool(os.getenv("OPENAI_API_KEY"))


def embed_text(text: str) -> list[float]:
    """Generate an embedding vector for text using OpenAI text-embedding-3-large.

    Returns a list of 3072 floats.
    Raises openai.OpenAIError on failure.
    """
    response = _get_client().embeddings.create(
        model=EMBEDDING_MODEL,
        input=text,
    )
    return response.data[0].embedding
