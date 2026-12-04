# Public web research workflow

Use this workflow when generating slips from current public web sources in Codex. It does not require SportyBet odds or a SportyBet API. The research agent gathers sources and prepares `work/todays-feed.json`; the local CLI filters and formats the feed.

## Research sequence

1. Use the optional [public source adapters](source-integrations.md) to broaden discovery across OpenFootball and open-matchday's current set of about 75 competitions. These are candidates, not confirmed fixtures; verify event identity, competition, kickoff time, and timezone from official competition/club pages or reputable fixture services. Follow each source's attribution and usage terms.
2. Find current-season squad registration and depth sources. Record the competition's season label, role/position coverage, rotation options, and current availability reports where published. Require confidence of at least 0.60 and confidence-weight squad-depth evidence. Omit missing, stale, or lower-confidence squad-depth records. A starting XI is optional context and is not an eligibility requirement.
3. Review player competitive appearances over the last 10 appearances, coach results over the last 10 matches in the current spell, and tactical patterns over the last 20 matches. Note squad role fit, depth at key positions, injuries, suspensions, rotation, rest, and opponent style.
4. Search official press conferences and recent public comments from the last 30 days. Prefer club/coach/player statements and named reputable reporters. Record publication time, retrieval time, source URL, trust level, and a concise summary.
5. Record match-integrity reporting separately. Unverified posts are low-confidence warnings; credible reporting pauses the candidate for review; an official investigation or finding excludes the event until cleared.
6. Search broadly across every practical source-supported pre-match market family except match-result/winner options: 1X2, home/draw/away, moneyline, double chance, draw-no-bet, and handicap-result lines are excluded. Consider each available non-result line, including goals and team totals, BTTS, halves, corners, cards, offsides, goalkeeper saves, player shots/goals/assists, exact score, time bands, and other verifiable markets. Do not assume every market exists for every fixture.
7. Use public reference odds only when a source publishes prices for the exact fixture and market. Record the odds URL and retrieval time, and use prices retrieved within the last 3 hours. Do not invent missing or stale odds; the 50.0 combined-odds threshold cannot be evaluated without them.
8. Add one source-backed `assessment` per candidate outcome. Include an estimated probability from 0–1 with a described model/calculation, source URL, and timezone-aware retrieval timestamp no older than 24 hours. Report probability as a percentage. The evidence score is source support, not win probability. Keep both source types visible.
9. Save the feed, run the CLI, and return all generated distinct slips with citations and squad-depth season/status/confidence. The user checks market availability and the final price manually on SportyBet.

The project can also produce a local calibration benchmark from a public, settled 1X2 predictions dataset. It is useful for understanding calibration methods, not for predicting a different competition, market, or model. Read any available benchmark separately from this project's own pre-match forecast record. For current post-match process lessons, consult the anonymized [public lessons summary](strategy-lessons.md); the match-level source review remains private.

## Feed fields

`fixtures` contain event ID, competition, teams, timezone-aware kickoff, current-season squad-depth status/season/confidence, and available non-result markets with outcomes, public reference odds, and a probability for each assessed outcome. Use each market's `specifier` for line values such as total goals 1.5 or 2.5. `assessments` contain an event/market/line/outcome key and five 0–100 evidence components: squad depth/role fit, recent performance, coach tactics/opponent fit, context, and verified comments. Each evidence source has a dimension, URL, publication/retrieval timestamps, trust level from 1 to 5, and a short summary. Each probability has its own method, URL, and retrieval timestamp.

The generator compares eligible outcomes within each fixture, selects the highest probability, and breaks ties by evidence support and then odds. It orders those per-fixture selections by probability before building slips; it does not include multiple markets from one match in the same batch. Only outcomes that pass all freshness, integrity, current-season squad-depth, odds, and evidence checks are considered.

If a fact cannot be verified, leave it unavailable or score it zero. Do not turn rumors into facts or describe any outcome as certain.
