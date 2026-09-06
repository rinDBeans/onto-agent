"""Hybrid Retriever combining Dense Vector and BM25 Sparse Search."""

from typing import List, Literal, Optional
from langchain_core.embeddings import Embeddings
from onto_agent.models import SearchResult
from onto_agent.storage.chroma_store import ChromaStore
from onto_agent.storage.bm25_index import BM25Index
from onto_agent.retrieval.rrf import reciprocal_rank_fusion


class HybridRetriever:
    """Unified hybrid retriever with Dense, Sparse, and RRF fusion modes."""

    def __init__(
        self,
        chroma_store: ChromaStore,
        bm25_index: BM25Index,
        embeddings: Embeddings,
        rrf_k: int = 60,
    ):
        self.chroma_store = chroma_store
        self.bm25_index = bm25_index
        self.embeddings = embeddings
        self.rrf_k = rrf_k

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        mode: Literal["hybrid", "dense", "sparse"] = "hybrid"
    ) -> List[SearchResult]:
        """Retrieve most relevant chunks using specified retrieval mode."""
        if mode == "dense":
            return self.chroma_store.similarity_search(query, self.embeddings, top_k=top_k)

        if mode == "sparse":
            return self.bm25_index.search(query, top_k=top_k)

        # Hybrid mode: Retrieve broader candidate pool from both channels
        candidate_k = top_k * 2
        dense_results = self.chroma_store.similarity_search(query, self.embeddings, top_k=candidate_k)
        sparse_results = self.bm25_index.search(query, top_k=candidate_k)

        # Merge with Reciprocal Rank Fusion
        fused = reciprocal_rank_fusion(
            ranked_lists=[dense_results, sparse_results],
            k=self.rrf_k,
            top_k=top_k
        )
        return fused
