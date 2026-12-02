# Football Booking Bot

A Codex project for researching football fixtures and building manual-entry SportyBet bet slips from public evidence. It is designed for its operator, not as a public betting service or an AI chat assistant.

## MVP

1. Research upcoming fixtures with confirmed or high-confidence projected lineups, statistics, patterns, and recent comments from public web sources.
2. Apply the configured strategy to identify eligible selections.
3. Check that each event is still upcoming and each market/outcome is still available.
4. Build distinct slips with combined decimal odds of at least 50 and show the evidence behind each selection.
5. Prepare a SportyBet entry sheet. The user enters it manually and can record the resulting share code locally.

The first release does not place a stake or create a SportyBet share code programmatically.

## Strategy rules confirmed so far

- Require combined decimal odds of at least 50. There is no upper odds cap.
- Prefer confirmed starting lineups. When they are not published yet, allow the most likely projected lineup at confidence 0.60 or higher, label it as predicted, and weight its lineup evidence by confidence. Skip unavailable or lower-confidence lineups.
- Do not reuse the same match + exact market line on another slip before kickoff. Market identity includes the source market ID and its line specifier, so Over 1.5 and Over 2.5 are distinct lines; the same line cannot be repeated with a changed outcome or price.
- Generate every qualifying distinct slip; the number of matches per slip and slips per day is secondary to the lineup's combined tactical and psychological fit.
- Consider player and coach form, mentality, philosophy, recent statistics, and recent public comments as evidence for predictions.
- Treat match-fixing allegations as risk signals whose source and status must be recorded, not as established facts.
- Cover Nigeria and all competitions available in public sources. Consider every practical source-supported market, with no 1X2-only restriction: 1X2, double chance, draw-no-bet, goal-total lines, BTTS, team totals, corners, cards, player props, and any other verifiable pre-match markets.
- Use public reference odds when available to enforce the 50+ combined-odds threshold; they may differ from SportyBet.

## Initial strategy defaults

These are configurable operating defaults, not claims about outcome probability:

- Player form: last 10 competitive appearances; for projected lineups, assess likely starters and reduce lineup-fit support according to confidence.
- Coach/team form: last 10 competitive matches under the current coach; use the last 20 for tactical philosophy.
- Public comments: last 30 days. Prefer official press conferences and named, reputable reporters; retain the source and publication time.
- Qualification: composite evidence-support score of at least 70/100. This score measures the quality and fit of the evidence, not the chance that a bet wins.
- Evidence score weights: confirmed lineup and role fit 30%, recent player/team performance 25%, coach tactics and opponent fit 20%, injuries/rest/context 15%, verified recent comments 10%.
- Integrity risk: unverified social posts are recorded as low-confidence warnings; credible reporting pauses the candidate for review; an official investigation or finding excludes the affected event until cleared.
- If no plausible lineup, public reference odds, or sufficient evidence is available, skip the candidate. Never describe odds as sure.
- Candidate selections across all supplied market types are ranked by evidence score, then grouped into disjoint slips until each reaches 50 combined odds. Emit every such generated bundle; there is no daily slip or odds ceiling. This avoids enumerating every mathematical subset of every market.

## Implementation plan

- Keep the strategy engine independent from fixture retrieval and bookmaker booking.
- Normalize fixture, market, outcome, and odds data before strategy evaluation.
- Validate selected outcomes against the latest available fixture data before building a slip.
- Keep data-source adapters independent from the strategy. Never assume every competition has complete lineup or player statistics.
- Keep an audit trail of evidence sources, timestamps, scores, selected market/outcome, and any integrity risk flag.
- Record a selection as used only after the user confirms it has been booked on SportyBet; expire the deduplication record at kickoff.

## Local slip generator

The CLI accepts a normalized JSON feed assembled from public web research. Include fixtures with confirmed or projected lineups, all available source-backed market lines and outcomes, current public reference odds, and a separate assessment for each candidate selection. There is no market whitelist, so the generator can process 1X2, BTTS, goal totals (including different line specifiers such as 1.5 and 2.5), corners, cards, player props, or any other source-supported market. Predicted lineups must be labeled with confidence; the generator skips those below 0.60. Fixture start times and evidence timestamps must include a timezone. Each assessment has five 0–100 evidence components matching `config/strategy.defaults.json`, an integrity-risk label, and source records with a dimension, URL, publication/retrieval times, trust level, and short summary.

Install and generate:

```powershell
python -m pip install -e .
python -m football_booking_bot.cli generate --input work/todays-feed.json --output outputs/slips.json
```

After entering a slip on SportyBet and receiving its code, record it so its exact match + market lines are excluded from future slips until kickoff:

```powershell
python -m football_booking_bot.cli record --report outputs/slips.json --slip-id S001 --booking-code YOUR_CODE
```

The local CLI formats and filters researched data; it does not fetch web pages directly. For a current run in this Codex project, invoke `/start`. The project skill gathers public web evidence, writes the feed using [the research workflow](docs/public-web-research.md), and runs the local strategy engine. No separate service or API key is needed for this in-session workflow. Public reference odds and market availability must still be checked manually on SportyBet.

## Public research repositories

The project includes optional source adapters for the public repositories reviewed for this workflow. They create research snapshots under `work/`, which remains local and is excluded from GitHub sync. These snapshots are discovery and analysis inputs only; they do not meet the normalized slip-feed requirements by themselves.

```powershell
# Find same-day OpenFootball fixture candidates (default date: Africa/Lagos today)
python -m football_booking_bot.cli sources fixtures --output work/fixture-candidates.json

# Score the settled 1X2 model dataset against its own recorded outcomes
python -m football_booking_bot.cli sources calibrate --output work/prediction-calibration.json

# List historical StatsBomb competition/season coverage
python -m football_booking_bot.cli sources statsbomb catalog --output work/statsbomb-catalog.json

# Optional SoccerData scraper install, then fetch a provider-specific table
python -m pip install -e .[research]
python -m football_booking_bot.cli sources soccerdata --provider FBref --league "ENG-Premier League" --season 2627 --dataset schedule
```

SoccerData's current package metadata requires Python earlier than 3.15. Use Python 3.14 or earlier for that optional adapter; the other project commands do not require it.

OpenFootball provides community-maintained fixture candidates, but times have no guaranteed timezone and coverage may be incomplete; verify every match and kickoff with an official or reputable current source. For Nigeria, the latest file in OpenFootball's Nigeria directory may be from a completed season, so it is not a current NPFL schedule. SoccerData scrapes third-party websites; league coverage, fields, and scraper availability vary. StatsBomb Open Data is a selected historical archive, not live lineups or complete coverage; published analysis derived from it must credit StatsBomb and include the logo required by its terms. The prediction dataset contains settled 1X2 probabilities, not future picks or odds, and is licensed CC BY 4.0; derived calibration summaries retain attribution. These repositories do not supply SportyBet prices, comments, confirmed current lineups, or every market.

See [the source integration guide](docs/source-integrations.md) for roles, commands, caveats, and citations. Use `/start` to research current fixtures and markets; source snapshots still require current source checks before they can support a pick.

## Generate slips in Codex

In this Codex project, invoke **`/start`** to research today's football fixtures and generate qualifying slips. The shortcut uses the project football research skill, saves `work/todays-feed.json`, runs the CLI, and returns slips with source links and the reference-odds caveat. You can also select `start` from Codex's skill command menu or type `$start`.

For local CLI use, clone the GitHub repository into Codex, open the cloned folder as a project, then run from that folder:

```powershell
git clone https://github.com/PrinceHeavendows/football-booking-bot.git
Set-Location .\football-booking-bot
python -m pip install -e .
python -m football_booking_bot.cli generate --input work/todays-feed.json --output outputs/slips.json
```

Once the project is open, `/start` runs the research workflow in the Codex chat. The repo-local skill and code are included in the clone.

The research is initiated on demand in this Codex project. The local CLI alone does not perform web research or run as a background service.

## Automatic GitHub updates

This checkout can publish approved project changes to `origin/main` automatically. In PowerShell, run once from the repository folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\auto_sync.ps1 -Install
```

The per-user scheduled task starts the watcher when you sign in and runs on battery or AC power. After a 30-second quiet period, it commits and pushes source, configuration, documentation, the packaged skill, `work/todays-feed.json`, and `outputs/slips.json`. It retries failed pushes and rebases local commits when `origin/main` advances. The output files are part of the public repository, so generated feeds and slips will be visible to anyone who can access it.

The sync allowlist excludes the local `work/booked_markets.sqlite3` booking history, credentials, secret-named files, and other local work/output files. It also pauses if secret-like content is detected, a non-`main` branch is checked out, or the Git staging area already contains changes. The log stays in `.git/auto-sync.log` and is not published. To remove the background task, run `Set-ExecutionPolicy -Scope Process Bypass`, then run `.\scripts\auto_sync.ps1 -Uninstall`.

## Use with ChatGPT

The optional MCP adapter lets an enabled ChatGPT app call the same slip-generation engine and return results in the active chat. ChatGPT performs the web research; the local server validates and scores the supplied feed. It binds only to loopback, does not save generated feeds/reports, and does not place bets. See [the ChatGPT connection guide](docs/chatgpt-mcp.md). The installable `start` skill is packaged at [chatgpt/football-booking-start.zip](chatgpt/football-booking-start.zip).

## Decisions to resolve

- Reassess source coverage when an upstream repository changes its data layout or license.

## Integration note

SportyBet's Nigeria terms prohibit robots and similar devices from accessing or interfering with the site and state that automated/robotic traffic may be blocked. No official public developer API was found. Therefore, this project prepares slips for manual entry on SportyBet and does not call undocumented site endpoints or automate the site. [SportyBet terms](https://www.sportybet.com/ng/help?nav=terms-and-conditions)

API-Football documents broad competition coverage, while also noting that lineup, player-statistics, and odds coverage varies by competition and season. Third-party odds are labeled as public reference odds and must be checked manually on SportyBet. [API-Football documentation](https://www.api-football.com/documentation-v3)

## License

MIT. See [LICENSE](LICENSE).
