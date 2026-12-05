# Football Booking Bot

A personal Codex workflow that researches public football predictions and prepares manual-entry SportyBet slips. It does not place bets, create booking codes, or access a SportyBet account.

## Current strategy

- Search all available competitions and source-supported pre-match markets, including 1X2, double chance, draw-no-bet, totals, BTTS, and other verifiable markets.
- Do not require lineup confirmation, current-season squad-depth data, psychology/comment research, or an evidence score. Those can provide context but must not silently eliminate otherwise usable source-backed forecasts.
- For each fixture, select the highest-probability available market. Prefer agreement across independent public prediction sources; show conflicting probabilities and use a conservative estimate when they differ materially.
- Every selected market needs a public probability and exact-market reference price with source URLs and retrieval times. Probability freshness limit is 24 hours; odds freshness limit is 12 hours.
- Rank one selection per fixture by probability and add selections until combined decimal reference odds reach at least 50.0. Generate one slip per run.
- Produce a non-empty qualifying slip whenever current source-backed data can support one. Never fabricate a price, fixture, or probability to force the threshold. If there are no usable candidates or their total cannot reach 50, report the specific missing data rather than hide the cause.
- Report per-leg probabilities and an illustrative joint chance. Multiplying the leg estimates assumes independence and is not a calibrated accumulator forecast. A 50.0 price implies roughly 2% break-even chance before bookmaker margin.
- Public reference prices may differ from SportyBet Nigeria. Verify each market and live price manually before entry. No outcome is certain.

The previous gates could exclude hundreds of fixtures and return no predictions because roster depth, evidence scores, and market-family restrictions were treated as eligibility requirements. Those gates have been removed. See [public strategy lessons](docs/strategy-lessons.md).

## Generate today's slip in Codex

With this repository open in Codex, invoke `/start`. The project skill researches current fixtures, compares other public tipsters, writes `work/todays-feed.json`, runs the generator, and returns the slip with sources.

The local command accepts a normalized source-backed JSON feed:

```powershell
python -m pip install -e .
python -m football_booking_bot.cli generate --input work/todays-feed.json --output outputs/slips.json
```

For a more risk-tilted ticket, prepare a feed containing the higher-variance markets you want considered, then raise the combined-odds floor for that run. The normal default remains 50.0:

```powershell
python -m football_booking_bot.cli generate --input work/second-slip-feed.json --output outputs/slips-2026-12-05-riskier.json --minimum-odds 100 --slip-number 2
```

Each selected outcome must include decimal reference odds, odds source URL and timezone-aware retrieval time, an estimated probability from 0 to 1, its method/source URL, and timezone-aware retrieval time. A feed with probabilities on the outcomes can omit the legacy `assessments` list; the parser derives candidate assessments automatically. See [the web research workflow](docs/public-web-research.md) for the feed shape and current process.

After you place a slip manually and receive a code, record it locally to avoid reusing its exact match/market lines before kickoff:

```powershell
python -m football_booking_bot.cli record --report outputs/slips.json --slip-id S001 --booking-code YOUR_CODE
```

The web research happens in the active Codex session. The local CLI does not scrape websites or run in the background by itself.

## Fixture and historical source adapters

The optional `sources` commands broaden fixture discovery with OpenFootball and open-matchday; fetch historical StatsBomb match summaries; fetch SoccerData tables; and create a settled 1X2 calibration snapshot:

```powershell
python -m football_booking_bot.cli sources fixtures --output work/fixture-candidates.json
python -m football_booking_bot.cli sources calibrate --output work/prediction-calibration.json
python -m football_booking_bot.cli sources statsbomb catalog --output work/statsbomb-catalog.json
python -m pip install -e .[research]
python -m football_booking_bot.cli sources soccerdata --provider FBref --league "ENG-Premier League" --season 2627 --dataset schedule
```

These snapshots do not provide a complete current market feed. Confirm fixtures and kickoff time independently. Follow source licensing and attribution; source coverage limitations and details are in [source integrations](docs/source-integrations.md).

## Automatic GitHub updates

This checkout can publish project updates to `origin/main`. Install its per-user scheduled watcher from PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\auto_sync.ps1 -Install
```

After a 30-second quiet period, the watcher commits and pushes the allowlisted project files, including `work/todays-feed.json` and `outputs/slips.json`. Generated slips and feeds are public in the GitHub repository. The allowlist excludes credentials, secrets, `work/booked_markets.sqlite3`, private notes, and other local data. The watcher stops if secret-like content is detected or the working branch is not `main`.

## Optional ChatGPT connection

The repository has an optional MCP adapter for an enabled ChatGPT app to research in-chat and call the same generator. It does not place bets or access SportyBet. See [the ChatGPT connection guide](docs/chatgpt-mcp.md).

## License

MIT. See [LICENSE](LICENSE).
