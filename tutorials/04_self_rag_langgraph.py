"""Tutorial 04: Self-RAG & Agentic Workflow with LangGraph (自省智能体工作流)

核心知识点：
1. 为什么传统 Chain 不够用？（Chain 是单向线性流，无法处理“检索失败->重写提问->再次检索”的回退与循环控制）
2. 状态机 (StateGraph)：State 定义、Node 动作、Conditional Edge 条件路由。
3. Self-RAG 三大自省闭环：
   - 文档质量评估 (Document Relevance Grading)
   - 查询自动重写 (Query Transformation / Rewrite)
   - 事实生成与幻觉拦截 (Grounded Generation & Hallucination Guard)
"""

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from onto_agent.models import DocumentChunk
from onto_agent.storage.chroma_store import ChromaStore
from onto_agent.storage.bm25_index import BM25Index
from onto_agent.retrieval.hybrid import HybridRetriever
from onto_agent.graph.workflow import SelfRAGWorkflow
from onto_agent.config import settings


def run_self_rag_demo():
    print("=" * 75)
    print("🧠 教学实战 04: LangGraph Self-RAG 智能体状态机实战")
    print("=" * 75)

    # 1. 初始化演示知识库
    demo_chunks = [
        DocumentChunk(
            chunk_id="chunk_redis_01",
            doc_name="redis_cache.md",
            heading_path="缓存架构 > 双写一致性",
            text="更新数据库后删除缓存为 Cache-Aside 模式。若需防止并发脏读，可使用延时双删或 Canal 监听 Binlog。",
        ),
        DocumentChunk(
            chunk_id="chunk_circuit_02",
            doc_name="resilience.md",
            heading_path="稳定性 > 断路器",
            text="断路器包含三种状态：Closed (正常)、Open (跳闸熔断)、Half-Open (半开探测)。错误率超过 50% 跳闸。",
        ),
    ]

    chroma = ChromaStore(persist_dir="./.onto_data/chroma_self_rag_demo")
    embeddings = settings.get_embeddings()
    chroma.add_chunks(demo_chunks, embeddings)

    bm25 = BM25Index(persist_path="./.onto_data/bm25_self_rag_demo.pkl")
    bm25.build_index(demo_chunks)

    retriever = HybridRetriever(
        chroma_store=chroma,
        bm25_index=bm25,
        embeddings=embeddings,
        rrf_k=60
    )

    # 2. 实例化 Self-RAG 工作流图
    print("\n[Step 1] 编译并加载 LangGraph Self-RAG 状态图...")
    workflow = SelfRAGWorkflow(retriever=retriever)

    # 3. 场景一：直接命中的清晰提问
    q1 = "断路器熔断跳闸的条件是什么？"
    print(f"\n【场景 1: 直接命中场景】提问: 「{q1}」")
    resp1 = workflow.run(q1)

    print("\n--- 状态图流转轨迹 ---")
    for step in resp1.steps:
        print(f"  {step}")

    print("\n--- 智能体最终回答 ---")
    print(resp1.answer)

    # 4. 场景二：模糊/口语化提问 -> 观察触发自适应改写与循环重试
    q2 = "缓存怎么搞才不会读到脏东西？"
    print(f"\n" + "-" * 75)
    print(f"【场景 2: 意图模糊场景】提问: 「{q2}」")
    resp2 = workflow.run(q2)

    print("\n--- 状态图流转轨迹 (观察自适应改写与过滤) ---")
    for step in resp2.steps:
        print(f"  {step}")

    print("\n--- 智能体最终回答 ---")
    print(resp2.answer)

    print("\n" + "=" * 75)
    print("💡 架构启示：")
    print("LangGraph 使得整个检索流程具备了『自我纠错、自省过滤与有界循环』的能力。")
    print("这是从普通的 Toy RAG 迈向工业级可靠 RAG 系统的关键分水岭！")
    print("=" * 75)


if __name__ == "__main__":
    run_self_rag_demo()
