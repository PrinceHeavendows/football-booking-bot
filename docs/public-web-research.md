# Public web research workflow

Use this workflow when generating a slip from current public web sources. It does not require a SportyBet odds feed or account access. Research is done in the active Codex session; the local CLI validates and formats the supplied feed.

## Selection approach

1. Discover fixtures across available competitions and confirm each match, kickoff, timezone, and pre-match status from a current fixture source.
2. Search all available source-supported pre-match market families, including 1X2 and other result markets, goals, BTTS, team totals, halves, corners, cards, and player props where exact lines can be verified.
3. Compare public prediction sites on the same market. Prefer independent agreement, show disagreement, and use the lower estimate when models materially differ. Keep the method, source URL, and retrieval time with every probability.
4. Use only exact-match, exact-market public reference prices no older than 12 hours. Use probabilities no older than 24 hours. These are freshness ceilings, not a substitute for confirming the outcome is still offered.
5. For each fixture, keep the highest-probability source-backed candidate market. Do not require current-season squad-depth data, lineups, evidence scores, comments, or a fixed market whitelist.
6. Rank those one-per-fixture selections by probability and add them until the combined reference price is at least 50.0 decimal. The generator prepares one daily slip. Continue through the available fixture set before concluding there is no qualifying ticket.
7. Report each selection's percentage, probability source, public odds, strongest counter-signal/model disagreement, combined odds, and an illustrative joint probability. If the latter is a product of leg estimates, say that it assumes independence and is not calibrated.
8. The user checks live markets and odds manually on SportyBet. The project does not connect to SportyBet, submit wagers, or guarantee outcomes.

The aim is a non-empty 50.0+ slip whenever the source data supports one. Do not output an empty slip merely because one former evidence or roster gate failed. Do not fabricate fixture data, probability, or price to force a ticket; if all source-backed candidates are unavailable or cannot reach the threshold, name the missing data and retain the available candidate report.

## Feed and command

`fixtures` contain an event ID, competition, teams, timezone-aware kickoff, and available markets. Every outcome used in a slip must carry decimal `odds`, `odds_source_url`, timezone-aware `odds_retrieved_at`, `estimated_probability` from 0 to 1, a `probability_method`, `probability_source_url`, and timezone-aware `probability_retrieved_at`. Add an `assessments` record for each candidate if you want a concise match-specific rationale. The parser can also derive candidate assessments from source-backed probabilities embedded directly in outcomes. Squad-depth fields remain accepted for old feeds but no longer gate selections.

```powershell
python -m football_booking_bot.cli generate --input work/todays-feed.json --output outputs/slips.json
```

The public fixture adapters documented in [source integrations](source-integrations.md) widen discovery but do not provide market probabilities or exact odds. The settled 1X2 calibration dataset is historical and must not be treated as a forecast for today's markets.
