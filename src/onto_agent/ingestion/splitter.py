"""Hierarchical text and Markdown chunking with metadata enrichment."""

import re
from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from onto_agent.models import DocumentChunk


class HierarchicalSplitter:
    """Intelligent splitter with Markdown header awareness and recursive fallback."""

    def __init__(
        self,
        chunk_size: int = 600,
        chunk_overlap: int = 100,
        separators: List[str] = None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators or ["\n\n", "\n", "。", "！", "？", ". ", " ", ""]
        )

    def split_documents(self, documents: List[Document]) -> List[DocumentChunk]:
        """Split a list of documents into enriched DocumentChunk objects."""
        all_chunks: List[DocumentChunk] = []

        for doc in documents:
            file_name = doc.metadata.get("file_name", "unknown")
            ext = doc.metadata.get("extension", "")

            if ext in {".md", ".markdown"}:
                chunks = self._split_markdown(doc)
            else:
                chunks = self._split_generic(doc)

            all_chunks.extend(chunks)

        return all_chunks

    def _split_markdown(self, doc: Document) -> List[DocumentChunk]:
        """Split Markdown document by headings, preserving section hierarchy."""
        lines = doc.page_content.splitlines()
        sections: List[dict] = []
        current_heading_stack: List[str] = []
        current_lines: List[str] = []

        header_regex = re.compile(r"^(#{1,6})\s+(.*)$")

        for line in lines:
            match = header_regex.match(line)
            if match:
                # Save previous section if not empty
                if current_lines:
                    text_block = "\n".join(current_lines).strip()
                    if text_block:
                        sections.append({
                            "heading_path": " > ".join(current_heading_stack) if current_heading_stack else "Root",
                            "text": text_block,
                        })
                    current_lines = []

                level = len(match.group(1))
                title = match.group(2).strip()

                # Adjust heading stack depth
                if len(current_heading_stack) >= level:
                    current_heading_stack = current_heading_stack[:level - 1]
                current_heading_stack.append(title)
            else:
                current_lines.append(line)

        # Flush trailing section
        if current_lines:
            text_block = "\n".join(current_lines).strip()
            if text_block:
                sections.append({
                    "heading_path": " > ".join(current_heading_stack) if current_heading_stack else "Root",
                    "text": text_block,
                })

        # Now subdivide oversized sections using recursive splitter
        chunks: List[DocumentChunk] = []
        file_name = doc.metadata.get("file_name", "unknown")

        chunk_counter = 0
        for sec in sections:
            heading = sec["heading_path"]
            raw_text = sec["text"]

            if len(raw_text) <= self.chunk_size:
                chunk_id = f"{file_name}#{chunk_counter}"
                meta = dict(doc.metadata)
                meta["heading_path"] = heading
                chunks.append(DocumentChunk(
                    chunk_id=chunk_id,
                    text=f"[{heading}]\n{raw_text}",
                    doc_name=file_name,
                    heading_path=heading,
                    chunk_index=chunk_counter,
                    metadata=meta,
                ))
                chunk_counter += 1
            else:
                sub_texts = self.recursive_splitter.split_text(raw_text)
                for sub in sub_texts:
                    chunk_id = f"{file_name}#{chunk_counter}"
                    meta = dict(doc.metadata)
                    meta["heading_path"] = heading
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        text=f"[{heading}]\n{sub}",
                        doc_name=file_name,
                        heading_path=heading,
                        chunk_index=chunk_counter,
                        metadata=meta,
                    ))
                    chunk_counter += 1

        return chunks

    def _split_generic(self, doc: Document) -> List[DocumentChunk]:
        """Split plain text or PDF with recursive character text splitter."""
        file_name = doc.metadata.get("file_name", "unknown")
        texts = self.recursive_splitter.split_text(doc.page_content)
        chunks: List[DocumentChunk] = []

        for idx, t in enumerate(texts):
            chunk_id = f"{file_name}#{idx}"
            chunks.append(DocumentChunk(
                chunk_id=chunk_id,
                text=t,
                doc_name=file_name,
                heading_path=doc.metadata.get("heading_path", ""),
                chunk_index=idx,
                metadata=dict(doc.metadata),
            ))

        return chunks
