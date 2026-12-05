# Connect slip generation to ChatGPT

This repository can expose the existing strategy engine to ChatGPT through a local MCP server. The `/start` skill performs public web research in ChatGPT, prepares the normalized feed, calls `generate_current_slips`, and returns the report in that conversation.

The MCP server binds to `127.0.0.1:8000/mcp`. It accepts a JSON feed up to 1 MB, reads the local booked-market history when it exists, and returns a report without writing the feed, report, or booking history. It does not fetch web pages or contact SportyBet. Manual bookings can still be recorded with the local CLI.

## Start the local server

From the repository root in PowerShell:

```powershell
python -m pip install -e ".[chatgpt]"
python -m football_booking_bot.mcp_server
```

Keep the terminal running. The MCP endpoint uses Streamable HTTP and stays bound to loopback. For a non-default history database, set `FOOTBALL_BOOKING_BOT_HISTORY` before starting the server. `FOOTBALL_BOOKING_BOT_PORT` changes the port.

## Connect ChatGPT

1. In a supported ChatGPT workspace, enable developer mode or custom MCP apps as allowed by the workspace administrator.
2. Add a custom MCP app and select the secure tunnel option to connect to this local server. Do not expose the server directly to the public internet.
3. Upload the ChatGPT skill package at `chatgpt/football-booking-start.zip`, then enable/install the `start` skill.
4. Start a ChatGPT conversation with the app connected and invoke `/start` from the skill menu, or explicitly select `@start`.

ChatGPT skill availability and MCP permissions depend on the account plan and workspace settings. The app tool is annotated read-only because it only validates caller-supplied research and reads existing booking history; it does not persist generation results or place bets.

## Behavior and limits

- Each `/start` is an on-demand request. It returns slips in the active ChatGPT conversation; it does not push unsolicited updates into an open chat.
- ChatGPT must have web research available in the conversation to collect current fixtures, source probabilities, and exact-market public reference odds. Compare other public tipsters where possible and include disagreement in the rationale. Squad-depth, lineup, comments, statistics, and narrative context are optional, not eligibility gates. The local MCP server only runs the deterministic strategy engine.
- The generated slip uses public reference odds. Check the market and current price on SportyBet before manual entry.
- A generated slip is not recorded as booked. After manual booking, use the CLI `record` command so later runs can exclude its exact match + market lines until kickoff.

Official references: [Build skills](https://learn.chatgpt.com/docs/build-skills), [Add a custom MCP server](https://developers.openai.com/api/docs/guides/custom-mcp-server), and [MCP server quickstart](https://developers.openai.com/plugins/build/app-quickstart).
