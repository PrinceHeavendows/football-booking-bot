"""Optional read-only MCP interface for ChatGPT slip generation."""

import json
import os
from pathlib import Path
from typing import Any

try:
    from mcp.server import MCPServer
    from mcp.types import ToolAnnotations
except ImportError as error:  # pragma: no cover - exercised by optional install path
    raise SystemExit(
        'ChatGPT support is optional. Install it with: python -m pip install -e ".[chatgpt]"'
    ) from error

from .generation import generate_report
from .json_feed import parse_feed

MAX_FEED_BYTES = 1_000_000
DEFAULT_PORT = 8000

mcp = MCPServer(
    "football-booking-bot",
    instructions=(
        "Generate manual-entry football slips only from a source-backed normalized "
        "feed supplied by the caller. Never access SportyBet or place wagers."
    ),
)


@mcp.tool(
    annotations=ToolAnnotations(
        title="Generate manual-entry slips",
        readOnlyHint=True,
        destructiveHint=False,
        openWorldHint=False,
    )
)
def generate_current_slips(feed_json: str) -> dict[str, Any]:
    """Validate a researched JSON feed and return qualifying manual-entry slips.

    The feed must match the schema in references/feed-schema.md. It is not saved.
    Existing local booking history is read without creating or changing files.
    """
    if len(feed_json.encode("utf-8")) > MAX_FEED_BYTES:
        raise ValueError("Feed exceeds the 1 MB limit.")

    payload = json.loads(feed_json)
    if not isinstance(payload, dict):
        raise ValueError("Feed must be a JSON object.")

    fixtures, assessments = parse_feed(payload)
    history_path = Path(
        os.environ.get(
            "FOOTBALL_BOOKING_BOT_HISTORY",
            str(Path.cwd() / "work" / "booked_markets.sqlite3"),
        )
    )
    report, _ = generate_report(
        fixtures,
        assessments,
        history_path,
        history_read_only=True,
    )
    return report


def main() -> None:
    host = "127.0.0.1"
    port = int(os.environ.get("FOOTBALL_BOOKING_BOT_PORT", DEFAULT_PORT))
    mcp.run(
        transport="streamable-http",
        host=host,
        port=port,
        stateless_http=True,
        json_response=True,
    )


if __name__ == "__main__":
    main()
