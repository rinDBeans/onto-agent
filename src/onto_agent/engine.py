"""Unified RAG Engine coordinating Ingestion, Storage, Retrieval, and LangGraph Agent."""

from pathlib import Path
from typing import List, Union, Dict, Any, Optional

from onto_agent.config import settings
from onto_agent.models import DocumentChunk, RAGResponse
from onto_agent.ingestion.loader import DocumentLoader
from onto_agent.ingestion.splitter import HierarchicalSplitter
from onto_agent.storage.chroma_store import ChromaStore
from onto_agent.storage.bm25_index import BM25Index
from onto_agent.retrieval.hybrid import HybridRetriever
from onto_agent.graph.workflow import SelfRAGWorkflow


from langchain_core.embeddings import Embeddings


class RAGEngine:
    """Production-grade unified RAG engine."""

    def __init__(
        self,
        chroma_dir: str = None,
        bm25_path: str = None,
        embeddings: Optional[Embeddings] = None,
    ):
        self.chroma_dir = chroma_dir or settings.chroma_persist_dir
        self.bm25_path = bm25_path or settings.bm25_persist_path

        # Components
        self.embeddings = embeddings or settings.get_embeddings()
        self.chroma_store = ChromaStore(persist_dir=self.chroma_dir)
        self.bm25_index = BM25Index(persist_path=self.bm25_path)
        # Attempt to load existing BM25 index if available
        self.bm25_index.load()

        self.retriever = HybridRetriever(
            chroma_store=self.chroma_store,
            bm25_index=self.bm25_index,
            embeddings=self.embeddings,
            rrf_k=settings.rrf_k,
        )
        self.splitter = HierarchicalSplitter()
        self.workflow = SelfRAGWorkflow(retriever=self.retriever)

    def ingest_path(self, target_path: Union[str, Path]) -> int:
        """Ingest a file or directory of documents into both Chroma and BM25 stores."""
        p = Path(target_path).resolve()
        if not p.exists():
            raise FileNotFoundError(f"Target path does not exist: {p}")

        if p.is_dir():
            raw_docs = DocumentLoader.load_directory(p)
        else:
            raw_docs = DocumentLoader.load_file(p)

        if not raw_docs:
            return 0

        # Hierarchical splitting
        chunks = self.splitter.split_documents(raw_docs)

        # Ingest to Chroma vector store
        self.chroma_store.add_chunks(chunks, self.embeddings)

        # Ingest to BM25 index (combine with existing chunks)
        existing_chunks = self.bm25_index.chunks
        # Deduplicate chunks by chunk_id
        chunk_dict = {c.chunk_id: c for c in existing_chunks}
        for c in chunks:
            chunk_dict[c.chunk_id] = c
        self.bm25_index.build_index(list(chunk_dict.values()))

        return len(chunks)

    def query(self, question: str) -> RAGResponse:
        """Query the RAG engine using LangGraph Self-RAG reasoning flow."""
        return self.workflow.run(question)

    def get_status(self) -> Dict[str, Any]:
        """Return operational statistics of the knowledge base."""
        return {
            "chroma_vectors": self.chroma_store.count(),
            "bm25_documents": len(self.bm25_index.chunks),
            "chroma_persist_dir": str(self.chroma_dir),
            "bm25_persist_path": str(self.bm25_path),
            "llm_model": settings.llm_model,
            "embedding_model": settings.embedding_model,
        }

    def reset_knowledge_base(self) -> None:
        """Clear all stored vectors and inverted indices."""
        self.chroma_store.delete_all()
        self.bm25_index.chunks = []
        self.bm25_index.corpus_tokens = []
        self.bm25_index.bm25 = None
        if self.bm25_path and Path(self.bm25_path).exists():
            Path(self.bm25_path).unlink()
