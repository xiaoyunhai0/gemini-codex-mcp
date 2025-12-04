"""Console entry point for the Gemini Codex MCP server."""

from geminicodexmcp.server import run


def main() -> None:
    """Boot the MCP server."""
    run()


if __name__ == "__main__":
    main()
