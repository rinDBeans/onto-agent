"""Ingestion module for document loading and splitting."""

from onto_agent.ingestion.loader import DocumentLoader
from onto_agent.ingestion.splitter import HierarchicalSplitter

__all__ = ["DocumentLoader", "HierarchicalSplitter"]
