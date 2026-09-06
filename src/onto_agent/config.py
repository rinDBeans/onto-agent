"""Configuration management for OntoAgent RAG."""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.embeddings import Embeddings


class Settings(BaseSettings):
    """Global configuration settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # --- LLM Provider Settings ---
    openai_api_key: str = "sk-placeholder"
    openai_api_base: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"
    llm_temperature: float = 0.1

    # --- Embedding Provider Settings ---
    embedding_api_key: Optional[str] = None
    embedding_api_base: Optional[str] = None
    embedding_model: str = "text-embedding-3-small"

    # --- Storage & Indexing Settings ---
    chroma_persist_dir: str = "./.onto_data/chroma"
    bm25_persist_path: str = "./.onto_data/bm25/index.pkl"

    # --- Retrieval & Graph Settings ---
    retrieval_top_k: int = 4
    rrf_k: int = 60
    relevance_threshold: float = 0.3
    max_rewrite_retries: int = 2

    @property
    def effective_embedding_key(self) -> str:
        return self.embedding_api_key or self.openai_api_key

    @property
    def effective_embedding_base(self) -> str:
        return self.embedding_api_base or self.openai_api_base

    def get_llm(self) -> ChatOpenAI:
        """Instantiate LangChain ChatOpenAI model."""
        return ChatOpenAI(
            model=self.llm_model,
            api_key=self.openai_api_key,
            base_url=self.openai_api_base,
            temperature=self.llm_temperature,
        )

    def get_embeddings(self) -> Embeddings:
        """Instantiate LangChain Embeddings model."""
        # If running offline or placeholder key, provide fallback
        if self.effective_embedding_key == "sk-placeholder" and not os.getenv("OPENAI_API_KEY"):
            # Fallback lightweight deterministic embedding for offline dev / test
            return OfflineFallbackEmbeddings()

        return OpenAIEmbeddings(
            model=self.embedding_model,
            api_key=self.effective_embedding_key,
            base_url=self.effective_embedding_base,
            check_embedding_ctx_length=False,
        )


class OfflineFallbackEmbeddings(Embeddings):
    """Deterministic hash-based embedding for zero-network testing and offline development."""
    def __init__(self, dimension: int = 128):
        self.dimension = dimension

    def _embed(self, text: str) -> list[float]:
        import hashlib
        import math
        import re
        vec = [0.0] * self.dimension
        pattern = re.compile(r"[\u4e00-\u9fa5]|[a-zA-Z0-9_]+", re.UNICODE)
        tokens = pattern.findall(text.lower())
        if not tokens:
            tokens = [text.lower()]
        for token in tokens:
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dimension
            sign = 1.0 if (h >> 1) % 2 == 0 else -1.0
            vec[idx] += sign
        # Normalize L2
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


# Global singleton instance
settings = Settings()
