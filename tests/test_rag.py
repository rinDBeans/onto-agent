"""Automated tests for OntoAgent RAG Pipeline."""

import pytest
from pathlib import Path

from onto_agent.models import DocumentChunk, SearchResult
from onto_agent.ingestion.loader import DocumentLoader
from onto_agent.ingestion.splitter import HierarchicalSplitter
from onto_agent.storage.bm25_index import BM25Index
from onto_agent.storage.chroma_store import ChromaStore
from onto_agent.retrieval.rrf import reciprocal_rank_fusion
from onto_agent.retrieval.hybrid import HybridRetriever
from onto_agent.config import OfflineFallbackEmbeddings
from onto_agent.engine import RAGEngine


def test_document_loader(tmp_path):
    """Test loading Markdown documents."""
    sample_file = tmp_path / "test_doc.md"
    sample_file.write_text("# Test Title\n\nThis is a sample document for testing.", encoding="utf-8")

    docs = DocumentLoader.load_file(sample_file)
    assert len(docs) == 1
    assert "Test Title" in docs[0].page_content
    assert docs[0].metadata["file_name"] == "test_doc.md"


def test_hierarchical_splitter(tmp_path):
    """Test Markdown heading extraction and chunk enrichment."""
    sample_file = tmp_path / "spec.md"
    content = (
        "# System Spec\n"
        "Introduction overview text.\n\n"
        "## Architecture\n"
        "Details about microservices and gateways.\n\n"
        "### Storage\n"
        "Details about Redis cluster and cache invalidation.\n"
    )
    sample_file.write_text(content, encoding="utf-8")

    docs = DocumentLoader.load_file(sample_file)
    splitter = HierarchicalSplitter(chunk_size=200)
    chunks = splitter.split_documents(docs)

    assert len(chunks) >= 2
    # Verify heading path is tracked
    headings = [c.heading_path for c in chunks]
    assert any("Architecture" in h for h in headings)
    assert any("Storage" in h for h in headings)


def test_bm25_index():
    """Test BM25 exact keyword matching."""
    chunks = [
        DocumentChunk(chunk_id="c1", text="Redis 使用 Cache-Aside 模式保障缓存一致性", doc_name="redis.md"),
        DocumentChunk(chunk_id="c2", text="Raft 共识算法包含 Leader 选举和日志复制", doc_name="raft.md"),
        DocumentChunk(chunk_id="c3", text="网关层基于 Envoy 统一处理鉴权与限流", doc_name="gateway.md"),
    ]

    index = BM25Index()
    index.build_index(chunks)

    res = index.search("Raft Leader 选举", top_k=2)
    assert len(res) > 0
    assert res[0].chunk.chunk_id == "c2"
    assert res[0].retrieval_type == "sparse_bm25"


def test_rrf_fusion():
    """Test Reciprocal Rank Fusion algorithm scoring and ranking."""
    c1 = DocumentChunk(chunk_id="doc_a", text="Doc A text", doc_name="a.md")
    c2 = DocumentChunk(chunk_id="doc_b", text="Doc B text", doc_name="b.md")
    c3 = DocumentChunk(chunk_id="doc_c", text="Doc C text", doc_name="c.md")

    # List 1: doc_a (#1), doc_b (#2)
    list1 = [SearchResult(chunk=c1, score=0.9), SearchResult(chunk=c2, score=0.8)]
    # List 2: doc_b (#1), doc_c (#2)
    list2 = [SearchResult(chunk=c2, score=5.2), SearchResult(chunk=c3, score=3.1)]

    fused = reciprocal_rank_fusion([list1, list2], k=60, top_k=3)
    assert len(fused) == 3

    # doc_b is rank 2 in list 1 and rank 1 in list 2 -> 1/62 + 1/61 ~ 0.0161 + 0.0163 = 0.0325
    # doc_a is rank 1 in list 1 only -> 1/61 ~ 0.0163
    # Therefore doc_b should be #1 in fused output!
    assert fused[0].chunk.chunk_id == "doc_b"
    assert fused[0].retrieval_type == "hybrid_rrf"


def test_chroma_store(tmp_path):
    """Test ChromaStore vector persistence and search."""
    persist_dir = str(tmp_path / "chroma_test")
    chroma = ChromaStore(persist_dir=persist_dir)
    embeddings = OfflineFallbackEmbeddings(dimension=64)

    chunks = [
        DocumentChunk(chunk_id="k1", text="断路器熔断有三种状态：Closed, Open, Half-Open", doc_name="d.md"),
        DocumentChunk(chunk_id="k2", text="数据库主从复制支持半同步与异步复制模式", doc_name="db.md"),
    ]

    count = chroma.add_chunks(chunks, embeddings)
    assert count == 2
    assert chroma.count() == 2

    results = chroma.similarity_search("断路器熔断", embeddings, top_k=1)
    assert len(results) == 1
    assert results[0].chunk.chunk_id == "k1"


def test_rag_engine_end_to_end(tmp_path):
    """Test full RAGEngine workflow (ingest, retrieve, query)."""
    chroma_dir = str(tmp_path / "chroma_e2e")
    bm25_path = str(tmp_path / "bm25_e2e.pkl")

    sample_doc = tmp_path / "system.md"
    sample_doc.write_text(
        "# 系统运维规范\n\n"
        "## P0 事故\n"
        "P0 级生产故障必须在 5 分钟内响应，并在 30 分钟内完成服务止血。\n",
        encoding="utf-8"
    )

    embeddings = OfflineFallbackEmbeddings(dimension=64)
    engine = RAGEngine(chroma_dir=chroma_dir, bm25_path=bm25_path, embeddings=embeddings)

    ingest_count = engine.ingest_path(sample_doc)
    assert ingest_count > 0

    status = engine.get_status()
    assert status["chroma_vectors"] > 0
    assert status["bm25_documents"] > 0

    response = engine.query("P0 事故响应时间要求是什么？")
    assert response.question == "P0 事故响应时间要求是什么？"
    assert len(response.steps) > 0
    assert response.answer is not None
