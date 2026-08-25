"""Allow ``python -m onto_agent.mcp`` as an alias for the server entry."""

from .server import main

if __name__ == "__main__":
    main()
