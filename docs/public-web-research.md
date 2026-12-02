# Public web research workflow

Use this workflow when generating slips from current public web sources in Codex. It does not require SportyBet odds or a SportyBet API. The research agent gathers sources and prepares `work/todays-feed.json`; the local CLI filters and formats the feed.

## Research sequence

1. Use the optional [public source adapters](source-integrations.md) as discovery and historical-data support. An OpenFootball fixture candidate is not confirmed; verify event identity, competition, kickoff time, and timezone from official competition/club pages or reputable fixture services.
2. Find official or projected starting lineups. Prefer confirmed XIs. If not yet published, use the most likely projected XI only when confidence is at least 0.60, clearly label it as predicted, and reduce lineup-fit evidence by that confidence. Omit unavailable or lower-confidence lineups.
3. Review player competitive appearances over the last 10 appearances, coach results over the last 10 matches in the current spell, and tactical patterns over the last 20 matches. Note role fit, player combinations, injuries, rotation, rest, and opponent style.
4. Search official press conferences and recent public comments from the last 30 days. Prefer club/coach/player statements and named reputable reporters. Record publication time, retrieval time, source URL, trust level, and a concise summary.
5. Record match-integrity reporting separately. Unverified posts are low-confidence warnings; credible reporting pauses the candidate for review; an official investigation or finding excludes the event until cleared.
6. Assess every practical pre-match market supported by current public sources; do not default to 1X2 or use a fixed market whitelist. Common options include 1X2, double chance, draw-no-bet, each goals-total line (such as over 1.5 and over 2.5), both teams to score, team totals, corners, cards, player props, and other verified markets.
7. Use public reference odds only when a source publishes prices for the exact fixture and market. Record the odds URL and retrieval time, and use prices retrieved within the last 3 hours. Do not invent missing or stale odds; the 50.0 combined-odds threshold cannot be evaluated without them.
8. Add one source-backed `assessment` per candidate outcome. The evidence score is support quality, not win probability. Keep public sources in the output so the user can inspect each basis.
9. Save the feed, run the CLI, and return all generated distinct slips with citations and lineup status. The user checks market availability and the final price manually on SportyBet.

The project can also produce a local calibration benchmark from a public, settled 1X2 predictions dataset. It is useful for understanding calibration methods, not for predicting a different competition, market, or model. Read any available benchmark separately from this project's own pre-match forecast record. For current post-match process lessons, consult the anonymized [public lessons summary](strategy-lessons.md); the match-level source review remains private.

## Feed fields

`fixtures` contain event ID, competition, teams, timezone-aware kickoff, lineup status/confidence, and available markets with outcomes and public reference odds. Use each market's `specifier` for line values such as total goals 1.5 or 2.5. `assessments` contain an event/market/line/outcome key and five 0–100 evidence components: lineup/role fit, recent performance, coach tactics/opponent fit, context, and verified comments. Each source has a dimension, URL, publication/retrieval timestamps, trust level from 1 to 5, and a short summary.

If a fact cannot be verified, leave it unavailable or score it zero. Do not turn rumors into facts or describe any outcome as certain.
