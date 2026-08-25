"""OntoAgent - SE-Ontology Cognitive Engine.

Track 2 implementation: cognitive engine (context extraction, steering,
reflection, lineage tracing) and the MCP server exposing the standard
onto_* tool suite.
"""

__version__ = "1.0.0"

__all__ = ["__version__", "OntoClient", "AsyncOntoClient"]


def __getattr__(name: str):
    """Lazily export the high-level SDK clients.

    The client package pulls in the Kùzu storage adapter; importing it lazily
    keeps ``import onto_agent`` light and preserves backward compatibility.
    """
    if name in ("OntoClient", "AsyncOntoClient"):
        from onto_agent.client import AsyncOntoClient, OntoClient

        return {"OntoClient": OntoClient, "AsyncOntoClient": AsyncOntoClient}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
