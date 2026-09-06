"""State definition for LangGraph Self-RAG agent."""

from typing import List, Optional
from typing_extensions import TypedDict
from onto_agent.models import SearchResult


class RAGGraphState(TypedDict):
    """Represents the state of the Self-RAG reasoning graph."""

    question: str
    original_question: str
    documents: List[SearchResult]
    filtered_documents: List[SearchResult]
    generation: str
    retry_count: int
    max_retries: int
    hallucination_detected: bool
    steps: List[str]
