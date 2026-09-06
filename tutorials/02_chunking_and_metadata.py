"""Tutorial 02: Chunking Strategies & Metadata Enrichment (分块策略与元数据增强)

核心知识点：
1. 为什么不能粗暴按字数切块？（跨段落切断、丢失父章节上下文）
2. 基于 Markdown 标题层级的结构感知切分（Heading Stack & Path Injection）
3. 元数据（Metadata）在精准检索与过滤中的决定性作用
"""

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from langchain_core.documents import Document
from langchain_text_splitters import CharacterTextSplitter
from onto_agent.ingestion.splitter import HierarchicalSplitter


def run_chunking_comparison():
    print("=" * 65)
    print("🔬 教学实战 02: 结构化分块对比实验 (Naive vs Hierarchical)")
    print("=" * 65)

    sample_markdown = """# 支付中台架构规范

## 交易核心服务
负责订单创建、扣款流水与事务对账。采用两阶段提交保障强一致性。

## 风控反欺诈引擎
### 实时规则引擎
在用户下单前 50ms 内执行黑名单过滤与设备指纹检测。

### 离线行为分析
夜间执行 MapReduce 任务，分析洗钱特征并更新风险分值库。
"""

    doc = Document(page_content=sample_markdown, metadata={"file_name": "payment_spec.md"})

    # --- 方案 A: 传统固定字数切块 ---
    print("\n【方案 A: 传统固定字数切分 (Character Chunking)】")
    naive_splitter = CharacterTextSplitter(chunk_size=70, chunk_overlap=10, separator="\n")
    naive_chunks = naive_splitter.split_documents([doc])

    for i, c in enumerate(naive_chunks):
        print(f"--- Chunk A-{i} (缺失父级结构): ---")
        print(f"  {repr(c.page_content)}")

    print("\n⚠️ 观察：如果检索「离线行为分析」，方案 A 召回的内容只有段落正文，模型根本不知道这是属于哪个系统或父章节的！")

    # --- 方案 B: 层次化 Markdown 标题感知切分 ---
    print("\n【方案 B: 结构感知切分 (Hierarchical Markdown Splitter)】")
    smart_splitter = HierarchicalSplitter(chunk_size=100, chunk_overlap=15)
    smart_chunks = smart_splitter.split_documents([doc])

    for i, sc in enumerate(smart_chunks):
        print(f"--- Chunk B-{i} ---")
        print(f"  标题路径: [bold cyan]{sc.heading_path}[/bold cyan]")
        print(f"  注入内容: {sc.text.replace(chr(10), ' ')}")
        print(f"  关联元数据: doc={sc.doc_name}, index={sc.chunk_index}")

    print("\n" + "=" * 65)
    print("💡 生产结论：")
    print("1. 注入标题路径 (如 [支付中台架构规范 > 风控反欺诈引擎 > 实时规则引擎])，能为每个切片提供独立的自解释性。")
    print("2. 在向量匹配时，标题的关键词天然增强了相似度命中概率，显著降低语义漂移！")
    print("=" * 65)


if __name__ == "__main__":
    run_chunking_comparison()
