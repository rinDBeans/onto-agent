"""Reciprocal Rank Fusion (RRF) algorithm for multi-channel retrieval."""

from typing import Dict, List
from onto_agent.models import DocumentChunk, SearchResult


def reciprocal_rank_fusion(
    ranked_lists: List[List[SearchResult]],
    k: int = 60,
    top_k: int = 4
) -> List[SearchResult]:
    """Combine multiple ranked search result lists using Reciprocal Rank Fusion (RRF).

    Formula:
        RRF_Score(d) = sum_{list in ranked_lists} (1 / (k + rank(d)))

    Why RRF is the industry standard for Hybrid RAG:
    1. Score Normalization Invariant:
       - Dense vector similarity gives [0, 1] cosine scores.
       - BM25 keyword matching gives unbounded [0, +inf) term frequency scores.
       - Direct addition of raw scores is heavily biased. RRF ranks each list independently
         and uses relative positions, completely eliminating score disparity.
    2. Equal Voting Power:
       - A document ranked #1 in either BM25 or Vector search receives significant weight.
       - Documents that appear near the top of both lists receive amplified boosts.

    Args:
        ranked_lists: List of search result lists (e.g. [dense_results, bm25_results])
        k: Smoothing constant (industry standard default is 60)
        top_k: Number of fused results to return

    Returns:
        List of fused SearchResult sorted by descending RRF score.
    """
    chunk_map: Dict[str, DocumentChunk] = {}
    rrf_scores: Dict[str, float] = {}

    for results in ranked_lists:
        for rank, res in enumerate(results, start=1):
            cid = res.chunk.chunk_id
            if cid not in chunk_map:
                chunk_map[cid] = res.chunk
                rrf_scores[cid] = 0.0

            # Accumulate 1 / (k + rank)
            rrf_scores[cid] += 1.0 / (k + rank)

    # Sort chunks by fused RRF score descending
    sorted_cids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)

    fused_results: List[SearchResult] = []
    for cid in sorted_cids[:top_k]:
        fused_results.append(SearchResult(
            chunk=chunk_map[cid],
            score=rrf_scores[cid],
            retrieval_type="hybrid_rrf"
        ))

    return fused_results
