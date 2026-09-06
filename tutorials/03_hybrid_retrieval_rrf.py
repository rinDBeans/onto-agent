"""Tutorial 03: Hybrid Retrieval & RRF Fusion (混合检索与 RRF 融合机制)

核心知识点：
1. 单纯 Dense 向量检索的痛点：面对专业英文缩写、型号、错误码（如 Raft, P0, Invalidate Cache）容易漏检。
2. 单纯 Sparse BM25 的痛点：无法理解近义词与口语化提问（如“防止并发脏数据”匹配不到“延时双删”）。
3. 工业级多路召回融合：RRF (Reciprocal Rank Fusion) 的数学原理与代码实现。
"""

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from onto_agent.models import DocumentChunk
from onto_agent.storage.bm25_index import BM25Index
from onto_agent.storage.chroma_store import ChromaStore
from onto_agent.retrieval.rrf import reciprocal_rank_fusion
from onto_agent.config import settings


def run_hybrid_demo():
    print("=" * 70)
    print("🔀 教学实战 03: 向量检索 + BM25 关键词检索 + RRF 融合对比")
    print("=" * 70)

    # 1. 模拟三个技术知识切片
    chunks = [
        DocumentChunk(
            chunk_id="chunk_1",
            doc_name="arch_doc.md",
            heading_path="缓存设计",
            text="更新数据时，先更新数据库事务，提交成功后再删除缓存 (Cache-Aside Invalidate Cache)。",
        ),
        DocumentChunk(
            chunk_id="chunk_2",
            doc_name="arch_doc.md",
            heading_path="共识协议",
            text="系统核心协调与元数据中心基于 Raft 共识算法，包含 Leader 选举和多数派 AppendEntries 日志复制。",
        ),
        DocumentChunk(
            chunk_id="chunk_3",
            doc_name="policy_doc.md",
            heading_path="故障应急",
            text="P0 级生产事故属于灾难级事故，要求 5 分钟内响应，30 分钟内完成止血措施，首要动作是降级与熔断。",
        ),
    ]

    # 2. 构建 BM25 索引
    bm25 = BM25Index()
    bm25.build_index(chunks)

    # 3. 构建 Chroma 向量索引
    chroma = ChromaStore(persist_dir="./.onto_data/chroma_hybrid_demo")
    embeddings = settings.get_embeddings()
    chroma.add_chunks(chunks, embeddings)

    # 4. 测试案例 A：精确术语/缩写提问 -> "Raft 算法中日志怎么复制？"
    query_exact = "Raft 算法中日志怎么复制？"
    print(f"\n【实验 A: 精确术语检索】提问: 「{query_exact}」")

    bm25_res_a = bm25.search(query_exact, top_k=2)
    dense_res_a = chroma.similarity_search(query_exact, embeddings, top_k=2)
    fused_a = reciprocal_rank_fusion([dense_res_a, bm25_res_a], k=60, top_k=2)

    print("  BM25 检索召回:")
    for r in bm25_res_a:
        print(f"    - [{r.chunk.chunk_id}] {r.chunk.text} (BM25 分: {r.score:.3f})")

    print("  向量稠密检索召回:")
    for r in dense_res_a:
        print(f"    - [{r.chunk.chunk_id}] {r.chunk.text} (余弦分: {r.score:.3f})")

    print("  🌟 RRF 融合排名 (Reciprocal Rank Fusion):")
    for r in fused_a:
        print(f"    - [{r.chunk.chunk_id}] RRF Score: {r.score:.5f} | {r.chunk.heading_path}")

    # 5. 测试案例 B：口语化提问 -> "线上遇到重大故障怎么抢救？"
    query_semantic = "线上遇到重大故障怎么抢救？"
    print(f"\n【实验 B: 口语化/语义提问】提问: 「{query_semantic}」")

    bm25_res_b = bm25.search(query_semantic, top_k=2)
    dense_res_b = chroma.similarity_search(query_semantic, embeddings, top_k=2)
    fused_b = reciprocal_rank_fusion([dense_res_b, bm25_res_b], k=60, top_k=2)

    print("  BM25 检索召回 (因缺乏完全同名关键字，BM25 难以精准命中):")
    if not bm25_res_b:
        print("    [空] BM25 无精确词匹配命中")
    else:
        for r in bm25_res_b:
            print(f"    - [{r.chunk.chunk_id}] {r.chunk.text} (BM25 分: {r.score:.3f})")

    print("  向量稠密检索召回 (语义理解'重大故障/抢救'对应到'P0级/止血措施'):")
    for r in dense_res_b:
        print(f"    - [{r.chunk.chunk_id}] {r.chunk.text} (余弦分: {r.score:.3f})")

    print("  🌟 RRF 最终融合排名:")
    for r in fused_b:
        print(f"    - [{r.chunk.chunk_id}] RRF Score: {r.score:.5f} | {r.chunk.text}")

    print("\n" + "=" * 70)
    print("💡 结论：")
    print("BM25 保障了专业术语/专有名词的零漏失，向量检索保障了同义词与意图泛化能力。")
    print("RRF 算法消除了不同打分体系的量纲差异，使得系统在两类提问下都能稳定给出最优召回！")
    print("=" * 70)


if __name__ == "__main__":
    run_hybrid_demo()
