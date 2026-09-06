"""ChromaDB embedded vector store management."""

import json
from pathlib import Path
from typing import List, Optional
import chromadb
from langchain_core.embeddings import Embeddings
from onto_agent.models import DocumentChunk, SearchResult


class ChromaStore:
    """Embedded ChromaDB vector store with disk persistence."""

    COLLECTION_NAME = "onto_agent_kb"

    def __init__(self, persist_dir: str = "./.onto_data/chroma"):
        self.persist_dir = Path(persist_dir).resolve()
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}
        )

    def add_chunks(self, chunks: List[DocumentChunk], embeddings: Embeddings) -> int:
        """Embed and insert document chunks into Chroma collection."""
        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        texts = [c.text for c in chunks]

        # Flatten metadata for Chroma (Chroma accepts str, int, float, bool)
        metadatas = []
        for c in chunks:
            meta = {
                "chunk_id": c.chunk_id,
                "doc_name": c.doc_name,
                "heading_path": c.heading_path,
                "chunk_index": c.chunk_index,
                "extra_json": json.dumps(c.metadata, ensure_ascii=False)
            }
            metadatas.append(meta)

        vectors = embeddings.embed_documents(texts)

        # Upsert into Chroma (overwrites if chunk_id already exists)
        self.collection.upsert(
            ids=ids,
            embeddings=vectors,
            metadatas=metadatas,
            documents=texts,
        )
        return len(chunks)

    def similarity_search(
        self,
        query: str,
        embeddings: Embeddings,
        top_k: int = 4
    ) -> List[SearchResult]:
        """Query Chroma with vector cosine similarity."""
        if self.collection.count() == 0:
            return []

        query_vector = embeddings.embed_query(query)
        res = self.collection.query(
            query_embeddings=[query_vector],
            n_results=min(top_k, self.collection.count()),
            include=["documents", "metadatas", "distances"]
        )

        results: List[SearchResult] = []
        if not res["ids"] or not res["ids"][0]:
            return []

        ids = res["ids"][0]
        documents = res["documents"][0]
        metadatas = res["metadatas"][0]
        distances = res["distances"][0]

        for chunk_id, text, meta, dist in zip(ids, documents, metadatas, distances):
            # Chroma returns cosine distance (0 to 2, where 0 is identical)
            # Convert to similarity score: 1.0 - (distance / 2.0)
            score = max(0.0, 1.0 - (dist / 2.0))

            extra = {}
            if "extra_json" in meta:
                try:
                    extra = json.loads(meta["extra_json"])
                except Exception:
                    pass

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                text=text,
                doc_name=meta.get("doc_name", ""),
                heading_path=meta.get("heading_path", ""),
                chunk_index=meta.get("chunk_index", 0),
                metadata=extra,
            )
            results.append(SearchResult(
                chunk=chunk,
                score=score,
                retrieval_type="dense"
            ))

        return results

    def count(self) -> int:
        """Get total number of chunks stored."""
        return self.collection.count()

    def delete_all(self) -> None:
        """Clear the collection."""
        self.client.delete_collection(self.COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}
        )
