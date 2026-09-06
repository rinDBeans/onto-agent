"""Interactive Rich-powered CLI for OntoAgent RAG Engine."""

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
import argparse
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown

from onto_agent.engine import RAGEngine
from onto_agent.config import settings

console = Console()


def print_banner():
    console.print(
        Panel.fit(
            "[bold cyan]🌌 OntoAgent RAG Engine[/bold cyan]\n"
            "[dim]LangChain + LangGraph + ChromaDB + Hybrid BM25/RRF Search[/dim]",
            border_style="cyan"
        )
    )


def cmd_ingest(args):
    """Ingest documents into knowledge base."""
    target_path = Path(args.path).resolve()
    if not target_path.exists():
        console.print(f"[bold red]错误:[/bold red] 路径不存在: {target_path}")
        sys.exit(1)

    with console.status(f"[bold green]正在解析并切分文档: {target_path} ...[/bold green]"):
        engine = RAGEngine()
        count = engine.ingest_path(target_path)

    console.print(f"[bold green]✔ 成功入库![/bold green] 共切分为 [bold yellow]{count}[/bold yellow] 个结构化 Chunk。")
    stats = engine.get_status()
    console.print(f"📊 当前向量库总切片量: [cyan]{stats['chroma_vectors']}[/cyan] | BM25 倒排索引量: [cyan]{stats['bm25_documents']}[/cyan]")


def cmd_query(args):
    """Execute a single query through Self-RAG workflow."""
    question = args.question
    console.print(f"\n[bold yellow]❓ 提问:[/bold yellow] [bold white]{question}[/bold white]\n")

    engine = RAGEngine()

    with console.status("[bold cyan]🤖 LangGraph Self-RAG 正在推理检索与自检...[/bold cyan]"):
        response = engine.query(question)

    # 1. Print Workflow Steps
    if response.steps:
        table = Table(title="🧭 LangGraph 智能体状态图流转轨迹", border_style="dim", show_lines=False)
        table.add_column("步骤", style="cyan", no_wrap=True)
        table.add_column("节点操作与自省详情", style="white")
        for i, step in enumerate(response.steps, start=1):
            table.add_row(f"Node {i}", step)
        console.print(table)
        console.print()

    # 2. Print Answer
    console.print(Panel(
        Markdown(response.answer),
        title="[bold green]💡 智能体最终回答[/bold green]",
        border_style="green",
        padding=(1, 2)
    ))

    # 3. Print Sources
    if response.sources:
        src_table = Table(title="📚 召回参考依据与来源", border_style="dim")
        src_table.add_column("#", style="cyan", width=4)
        src_table.add_column("文档名称", style="yellow")
        src_table.add_column("结构层级 (Heading)", style="magenta")
        src_table.add_column("切片标号", style="dim")

        for idx, src in enumerate(response.sources, start=1):
            src_table.add_row(
                f"[{idx}]",
                src.doc_name,
                src.heading_path or "Root",
                src.chunk_id
            )
        console.print(src_table)


def cmd_chat(args):
    """Interactive continuous terminal chat mode."""
    print_banner()
    console.print("[dim]输入提问开始多轮对话，输入 'exit' 或 'quit' 退出。[/dim]\n")
    engine = RAGEngine()

    while True:
        try:
            q = console.input("[bold yellow]User > [/bold yellow]").strip()
            if not q:
                continue
            if q.lower() in {"exit", "quit", ":q"}:
                console.print("[cyan]👋 再见！[/cyan]")
                break

            with console.status("[bold cyan]思考并检索中...[/bold cyan]"):
                resp = engine.query(q)

            console.print(Panel(
                Markdown(resp.answer),
                title="[bold green]OntoAgent[/bold green]",
                border_style="green"
            ))
            if resp.sources:
                sources_str = ", ".join([f"[{i+1}] {s.doc_name} ({s.heading_path})" for i, s in enumerate(resp.sources)])
                console.print(f"[dim]来源: {sources_str}[/dim]\n")

        except (KeyboardInterrupt, EOFError):
            console.print("\n[cyan]👋 会话已结束。[/cyan]")
            break


def cmd_status(args):
    """Display knowledge base statistics."""
    engine = RAGEngine()
    stats = engine.get_status()

    table = Table(title="🌌 OntoAgent 知识库状态看板", border_style="cyan")
    table.add_column("指标", style="cyan")
    table.add_column("当前数值 / 配置", style="yellow")

    table.add_row("Chroma 向量总量", str(stats["chroma_vectors"]))
    table.add_row("BM25 索引总量", str(stats["bm25_documents"]))
    table.add_row("向量库本地路径", stats["chroma_persist_dir"])
    table.add_row("BM25 本地路径", stats["bm25_persist_path"])
    table.add_row("LLM 模型", stats["llm_model"])
    table.add_row("Embedding 模型", stats["embedding_model"])

    console.print(table)


def cmd_reset(args):
    """Clear all stored data."""
    engine = RAGEngine()
    confirm = console.input("[bold red]确定要清空所有向量和索引数据吗？(y/N): [/bold red]").strip()
    if confirm.lower() == "y":
        engine.reset_knowledge_base()
        console.print("[bold green]✔ 知识库已彻底清空。[/bold green]")
    else:
        console.print("[yellow]已取消操作。[/yellow]")


def main():
    parser = argparse.ArgumentParser(
        prog="onto-agent",
        description="OntoAgent: Modern Engineering & Learning RAG Pipeline"
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="解析并导入文档到知识库")
    p_ingest.add_argument("path", help="待导入的文件或文件夹路径")
    p_ingest.set_defaults(func=cmd_ingest)

    # query
    p_query = subparsers.add_parser("query", help="执行单次 RAG 问答")
    p_query.add_argument("question", help="用户提问内容")
    p_query.set_defaults(func=cmd_query)

    # chat
    p_chat = subparsers.add_parser("chat", help="进入终端交互式问答模式")
    p_chat.set_defaults(func=cmd_chat)

    # status
    p_status = subparsers.add_parser("status", help="查看知识库状态")
    p_status.set_defaults(func=cmd_status)

    # reset
    p_reset = subparsers.add_parser("reset", help="清空知识库所有数据")
    p_reset.set_defaults(func=cmd_reset)

    args = parser.parse_args()
    if not args.command:
        print_banner()
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
