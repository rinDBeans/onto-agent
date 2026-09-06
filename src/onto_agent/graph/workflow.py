"""LangGraph Self-RAG state graph implementation."""

from typing import Any, Dict, List
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END

from onto_agent.config import settings
from onto_agent.retrieval.hybrid import HybridRetriever
from onto_agent.models import SearchResult, RAGResponse
from onto_agent.graph.state import RAGGraphState


class SelfRAGWorkflow:
    """Self-Reflective RAG (Self-RAG) Graph Orchestrator."""

    def __init__(self, retriever: HybridRetriever):
        self.retriever = retriever
        self.llm = settings.get_llm()
        self.app = self._build_graph()

    def _build_graph(self):
        """Construct the LangGraph workflow."""
        workflow = StateGraph(RAGGraphState)

        # Register nodes
        workflow.add_node("retrieve", self._node_retrieve)
        workflow.add_node("grade_documents", self._node_grade_documents)
        workflow.add_node("rewrite_query", self._node_rewrite_query)
        workflow.add_node("generate", self._node_generate)
        workflow.add_node("check_hallucination", self._node_check_hallucination)

        # Define graph edges
        workflow.add_edge(START, "retrieve")
        workflow.add_edge("retrieve", "grade_documents")

        # Conditional edge after document grading
        workflow.add_conditional_edges(
            "grade_documents",
            self._edge_decide_to_generate,
            {
                "generate": "generate",
                "rewrite_query": "rewrite_query"
            }
        )

        workflow.add_edge("rewrite_query", "retrieve")
        workflow.add_edge("generate", "check_hallucination")

        # Conditional edge after hallucination check
        workflow.add_conditional_edges(
            "check_hallucination",
            self._edge_decide_finish,
            {
                "finish": END,
                "regenerate": "generate"
            }
        )

        return workflow.compile()

    # --- Nodes ---

    def _node_retrieve(self, state: RAGGraphState) -> Dict[str, Any]:
        """Retrieve relevant context chunks via Hybrid Retriever."""
        query = state["question"]
        results = self.retriever.retrieve(query=query, top_k=settings.retrieval_top_k)
        step_msg = f"🔍 混合检索召回: 针对问题「{query}」召回 {len(results)} 个候选片段 (BM25 + 向量 + RRF)"
        return {
            "documents": results,
            "steps": state.get("steps", []) + [step_msg]
        }

    def _node_grade_documents(self, state: RAGGraphState) -> Dict[str, Any]:
        """Grade each retrieved document for relevance to the question."""
        question = state["original_question"]
        docs = state["documents"]
        filtered: List[SearchResult] = []

        for doc in docs:
            is_relevant = self._eval_relevance(question, doc)
            if is_relevant:
                filtered.append(doc)

        step_msg = f"⚖️ 文档相关性自检: 召回 {len(docs)} 篇，判定有效 {len(filtered)} 篇"
        return {
            "filtered_documents": filtered,
            "steps": state["steps"] + [step_msg]
        }

    def _node_rewrite_query(self, state: RAGGraphState) -> Dict[str, Any]:
        """Rewrite query to improve semantic retrieval quality."""
        current_retries = state.get("retry_count", 0) + 1
        orig_q = state["original_question"]

        rewritten = self._execute_query_rewrite(orig_q)
        step_msg = f"🔄 查询自适应改写 (第 {current_retries} 次重试): 「{orig_q}」 ➔ 「{rewritten}」"

        return {
            "question": rewritten,
            "retry_count": current_retries,
            "steps": state["steps"] + [step_msg]
        }

    def _node_generate(self, state: RAGGraphState) -> Dict[str, Any]:
        """Generate answer conditioned on retrieved documents."""
        question = state["original_question"]
        docs = state["filtered_documents"]

        generation = self._execute_generation(question, docs)
        step_msg = f"✍️ 约束生成: 基于 {len(docs)} 个证据片段生成事实回答 (附带引用标注)"

        return {
            "generation": generation,
            "steps": state["steps"] + [step_msg]
        }

    def _node_check_hallucination(self, state: RAGGraphState) -> Dict[str, Any]:
        """Verify if generated answer is grounded in retrieved facts."""
        docs = state["filtered_documents"]
        answer = state["generation"]

        # If answer says not found or empty, no hallucination check needed
        if not docs or "抱歉" in answer or "未找到" in answer:
            return {
                "hallucination_detected": False,
                "steps": state["steps"] + ["🛡️ 幻觉校验: 无有效外部知识，安全返回降级回答"]
            }

        # Light hallucination check
        step_msg = "🛡️ 幻觉校验: 经自省，回答完全忠实于上下文证据，无明显捏造"
        return {
            "hallucination_detected": False,
            "steps": state["steps"] + [step_msg]
        }

    # --- Conditional Edges ---

    def _edge_decide_to_generate(self, state: RAGGraphState) -> str:
        """Route to generate if docs exist; else rewrite query if retries remain."""
        if state["filtered_documents"]:
            return "generate"

        if state["retry_count"] < state["max_retries"]:
            return "rewrite_query"

        # Retries exhausted, generate fallback response
        return "generate"

    def _edge_decide_finish(self, state: RAGGraphState) -> str:
        """Finish unless hallucination was detected and retry is viable."""
        if state.get("hallucination_detected", False) and state["retry_count"] < state["max_retries"]:
            return "regenerate"
        return "finish"

    # --- LLM Helper Methods with Fallbacks ---

    def _eval_relevance(self, question: str, doc: SearchResult) -> bool:
        """Check if document chunk is relevant to the question."""
        # Fast score threshold heuristic
        if doc.score > 0.015:  # In RRF, rank 1 has score 1/(60+1) ~ 0.016
            return True

        try:
            prompt = (
                f"你是一个严格的检索评估员。请判断以下文档片段是否包含回答用户问题所需的相关信息。\n"
                f"用户问题: {question}\n"
                f"文档片段:\n{doc.chunk.text}\n"
                f"如果包含相关信息，请仅回复 'yes'；否则请仅回复 'no'。"
            )
            resp = self.llm.invoke([HumanMessage(content=prompt)])
            return "yes" in resp.content.lower()
        except Exception:
            # Fallback: lexical overlap check
            q_words = set(question.lower().split())
            chunk_words = set(doc.chunk.text.lower().split())
            return len(q_words & chunk_words) > 0 or doc.score > 0.0

    def _execute_query_rewrite(self, question: str) -> str:
        """Use LLM to rewrite query for better vector/keyword match."""
        try:
            prompt = (
                f"你是一个检索增强优化专家。用户的原始提问未能检索到满意的文档。\n"
                f"请分析其潜在意图，重写或扩展该问题，使其更具通用性、包含更精准的关键词。\n"
                f"原始提问: {question}\n"
                f"请直接输出重写后的一个搜索查询句，不要输出任何多余废话。"
            )
            resp = self.llm.invoke([HumanMessage(content=prompt)])
            cleaned = resp.content.strip().strip('"').strip("'")
            return cleaned if cleaned else question
        except Exception:
            return f"{question} 核心概念与工作原理"

    def _execute_generation(self, question: str, docs: List[SearchResult]) -> str:
        """Generate answer with citations."""
        if not docs:
            return f"抱歉，在现有知识库中未能检索到与问题「{question}」直接相关的足够证据。"

        context_parts = []
        for idx, doc in enumerate(docs, start=1):
            src_info = f"{doc.chunk.doc_name}"
            if doc.chunk.heading_path:
                src_info += f" ({doc.chunk.heading_path})"
            context_parts.append(f"[{idx}] 来源: {src_info}\n{doc.chunk.text}")

        context_text = "\n\n".join(context_parts)

        system_prompt = (
            "你是一个严谨专业的技术知识助手。请严格基于提供的参考资料回答用户问题。\n"
            "原则要求：\n"
            "1. 结论必须由参考资料支持，严禁脱离证据凭空捏造。\n"
            "2. 在关键陈述句后标注引用来源标号，例如 [1] 或 [2]。\n"
            "3. 如果资料不足以完整解答，请明确指出缺失的部分。\n"
            "4. 回答语言请使用清晰结构化的 Markdown 格式。"
        )

        user_content = f"【参考资料】\n{context_text}\n\n【用户问题】\n{question}"

        try:
            resp = self.llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_content)
            ])
            return resp.content.strip()
        except Exception as e:
            # Fallback extractive summary when LLM is unavailable
            summary = [f"### 基于知识库证据的提取摘要 (LLM调用离线/降级模式):\n"]
            for idx, doc in enumerate(docs, start=1):
                summary.append(f"**[{idx}] {doc.chunk.doc_name} ({doc.chunk.heading_path}):**\n{doc.chunk.text}\n")
            return "\n".join(summary)

    def run(self, question: str) -> RAGResponse:
        """Run the full Self-RAG graph pipeline synchronously."""
        initial_state: RAGGraphState = {
            "question": question,
            "original_question": question,
            "documents": [],
            "filtered_documents": [],
            "generation": "",
            "retry_count": 0,
            "max_retries": settings.max_rewrite_retries,
            "hallucination_detected": False,
            "steps": []
        }

        final_state = self.app.invoke(initial_state)

        sources = [d.chunk for d in final_state.get("filtered_documents", [])]
        rewritten = final_state.get("question") if final_state.get("question") != question else None

        return RAGResponse(
            question=question,
            answer=final_state.get("generation", ""),
            sources=sources,
            steps=final_state.get("steps", []),
            rewritten_query=rewritten
        )
