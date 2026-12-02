"""Knowledge MCP server: public reading material, no patient data (stdio transport).

The client starts this as a child process, so it needs no port or token. That is
fine only because it serves nothing private.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from common.care import knowledge  # noqa: E402

mcp = FastMCP(
    "knowledge",
    instructions="General health reading material and specialty explanations. Not personal advice.",
    log_level="WARNING",  # stderr is shared with the parent process
)


@mcp.tool()
def search_articles(query: str, limit: int = 3):
    """Search public articles about specialties, tests and visit preparation."""
    return knowledge.search_articles(query, max(1, min(limit, 5)))


@mcp.tool()
def specialty_info(specialty: str):
    """Explain what a specialty covers (general_medicine, cardiology, endocrinology,
    dermatology) and list related articles."""
    return knowledge.specialty_info(specialty)


@mcp.resource("kb://articles/{article_id}")
def read_article(article_id: str) -> str:
    """Full text of one article."""
    found = knowledge.article(article_id)
    return json.dumps(found) if found else json.dumps({"error": "not found"})


@mcp.prompt()
def visit_checklist(concern: str) -> str:
    """Template that turns a concern into a short checklist for a doctor visit."""
    return (f"Make a short checklist I can take to a doctor visit about: {concern}. "
            "Use the 'Preparing for your appointment' article. No diagnosis or medicine advice.")


if __name__ == "__main__":
    mcp.run(transport="stdio")
