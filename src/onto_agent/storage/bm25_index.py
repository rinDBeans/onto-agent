"""Inverted BM25 Index for exact term and keyword retrieval."""

import os
import re
import pickle
from pathlib import Path
from typing import List, Optional
from rank_bm25 import BM25Okapi
from onto_agent.models import DocumentChunk, SearchResult


def tokenize_text(text: str) -> List[str]:
    """Tokenize text supporting both English words and Chinese characters."""
    # Matches sequences of alphanumeric characters or single CJK characters
    pattern = re.compile(r"[\u4e00-\u9fa5]|[a-zA-Z0-9_]+", re.UNICODE)
    tokens = pattern.findall(text.lower())
    return tokens if tokens else [text.lower()]


class BM25Index:
    """Keyword search engine based on BM25Okapi with disk persistence."""

    def __init__(self, persist_path: Optional[str] = None):
        self.persist_path = persist_path
        self.chunks: List[DocumentChunk] = []
        self.corpus_tokens: List[List[str]] = []
        self.bm25: Optional[BM25Okapi] = None

    def build_index(self, chunks: List[DocumentChunk]) -> None:
        """Build or rebuild BM25 index from document chunks."""
        self.chunks = list(chunks)
        self.corpus_tokens = [tokenize_text(c.text) for c in self.chunks]
        if self.corpus_tokens:
            self.bm25 = BM25Okapi(self.corpus_tokens)
        else:
            self.bm25 = None

        if self.persist_path:
            self.save()

    def search(self, query: str, top_k: int = 4) -> List[SearchResult]:
        """Perform BM25 search and return top_k ranked results."""
        if not self.bm25 or not self.chunks:
            return []

        query_tokens = tokenize_text(query)
        if not query_tokens:
            return []

        scores = self.bm25.get_scores(query_tokens)
        # Pair chunk and score
        scored_pairs = list(zip(self.chunks, scores))
        # Filter non-zero scores and sort descending
        scored_pairs = [pair for pair in scored_pairs if pair[1] > 0.0]
        scored_pairs.sort(key=lambda x: x[1], reverse=True)

        results: List[SearchResult] = []
        for chunk, score in scored_pairs[:top_k]:
            results.append(SearchResult(
                chunk=chunk,
                score=float(score),
                retrieval_type="sparse_bm25"
            ))

        return results

    def save(self, path: Optional[str] = None) -> None:
        """Serialize index to disk."""
        target_path = path or self.persist_path
        if not target_path:
            return

        p = Path(target_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "chunks": [c.model_dump() for c in self.chunks],
            "corpus_tokens": self.corpus_tokens,
        }
        with open(p, "wb") as f:
            pickle.dump(data, f)

    def load(self, path: Optional[str] = None) -> bool:
        """Load index from disk. Returns True if successfully loaded."""
        target_path = path or self.persist_path
        if not target_path:
            return False

        p = Path(target_path).resolve()
        if not p.is_file():
            return False

        try:
            with open(p, "rb") as f:
                data = pickle.load(f)
            self.chunks = [DocumentChunk(**c) for c in data["chunks"]]
            self.corpus_tokens = data["corpus_tokens"]
            if self.corpus_tokens:
                self.bm25 = BM25Okapi(self.corpus_tokens)
            return True
        except Exception as e:
            print(f"[Warning] Failed to load BM25 index from {p}: {e}")
            return False
