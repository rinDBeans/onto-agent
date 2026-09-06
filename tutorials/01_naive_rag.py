"""Tutorial 01: Naive RAG (朴素 RAG 原理极简跑通)

核心知识点：
1. 什么是 RAG？(Retrieval-Augmented Generation = 检索召回 + Prompt 增强 + 生成)
2. 基础 5 步流水线：加载 -> 切分 -> 向量化与存储 -> Top-K 检索 -> 组装 Prompt 调用大模型。
"""

import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from onto_agent.config import settings
from onto_agent.storage.chroma_store import ChromaStore


def run_naive_rag():
    print("=" * 60)
    print("🚀 教学实战 01: 50行代码跑通 Naive RAG 核心链路")
    print("=" * 60)

    # 1. 准备原始文档数据 (模拟知识库)
    raw_text = (
        "OntoAgent 是一款面向 AI 智能体的现代工程级 RAG 引擎。\n"
        "它的核心架构基于 LangChain 和 LangGraph 构建，内置了 ChromaDB 嵌入式向量库。\n"
        "为了解决关键词匹配不准的问题，它同时集成了 BM25 倒排索引，并通过 RRF (Reciprocal Rank Fusion) 算法做多路召回融合。\n"
        "针对大模型幻觉问题，它在 LangGraph 中设计了 Self-RAG 状态机，包含文档相关性自检与查询重写功能。\n"
    )
    docs = [Document(page_content=raw_text, metadata={"source": "onto_intro.txt"})]

    # 2. 文本切块 (Chunking)
    splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=20)
    chunks = splitter.split_documents(docs)
    print(f"\n[Step 1] 文档切块完成，生成了 {len(chunks)} 个切片:")
    for idx, c in enumerate(chunks):
        print(f"  Chunk {idx}: {c.page_content.strip()}")

    # 3. 向量化与存入 ChromaDB (Embedding & Storage)
    from onto_agent.models import DocumentChunk
    model_chunks = [
        DocumentChunk(
            chunk_id=f"naive#{i}",
            text=c.page_content,
            doc_name="onto_intro.txt",
            chunk_index=i
        ) for i, c in enumerate(chunks)
    ]

    chroma = ChromaStore(persist_dir="./.onto_data/chroma_naive_demo")
    embeddings = settings.get_embeddings()
    chroma.add_chunks(model_chunks, embeddings)
    print(f"\n[Step 2] 向量嵌入完成，已存入 ChromaDB (共 {chroma.count()} 条向量)")

    # 4. 向量相似度检索 (Top-K Retrieval)
    query = "OntoAgent 是如何解决大模型幻觉问题的？"
    print(f"\n[Step 3] 执行向量相似度检索，提问: 「{query}」")
    search_results = chroma.similarity_search(query, embeddings, top_k=2)

    retrieved_context = "\n".join([f"- {r.chunk.text}" for r in search_results])
    print("召回的最佳切片:")
    for r in search_results:
        print(f"  [得分 {r.score:.4f}] {r.chunk.text.strip()}")

    # 5. 组装 Prompt 并调用 LLM 生成回答 (Augmented Generation)
    print(f"\n[Step 4] 组装上下文 Prompt，交付 LLM 生成回答...")
    prompt_template = ChatPromptTemplate.from_messages([
        ("system", "你是一个技术知识问答助手。请仅根据提供的参考资料回答问题：\n{context}"),
        ("human", "{question}")
    ])

    llm = settings.get_llm()
    chain = prompt_template | llm | StrOutputParser()

    try:
        answer = chain.invoke({"context": retrieved_context, "question": query})
        print(f"\n[Step 5] 最终大模型生成回答:\n{answer}")
    except Exception as e:
        print(f"\n[Step 5] （LLM调用离线降级演示）组装生成的 Prompt 内容如下:\n")
        formatted = prompt_template.format(context=retrieved_context, question=query)
        print(formatted)

    print("\n" + "=" * 60)
    print("💡 思考题：如果检索切片里根本没有答案，或者召回了无关噪音，Naive RAG 会发生什么？")
    print("答案：模型容易强行根据预训练权重胡编乱造（幻觉）。这就是为什么我们需要进阶的 Self-RAG！")
    print("=" * 60)


if __name__ == "__main__":
    run_naive_rag()
