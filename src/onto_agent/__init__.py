"""OntoAgent: Modern Engineering & Learning RAG Pipeline."""

from onto_agent.models import DocumentChunk, SearchResult, RAGResponse
from onto_agent.config import settings, Settings
from onto_agent.engine import RAGEngine

__version__ = "0.2.0"

__all__ = [
    "RAGEngine",
    "DocumentChunk",
    "SearchResult",
    "RAGResponse",
    "settings",
    "Settings",
    "__version__",
]
