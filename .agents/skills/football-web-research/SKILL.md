---
name: start
description: Research today's football fixtures and generate current manual-entry slips from cited public sources. Use when the user invokes /start or asks for current football slip research; do not use for general football discussion.
---

# Start Daily Slip Research

Use public web research as the data layer for this project's local slip generator. The local CLI does not fetch websites; gather the evidence in this Codex session, create the normalized feed, and run the CLI.

## Defaults

- Use the requested date or the current date in Africa/Lagos.
- Scope: football fixtures across available competitions; common pre-match markets include 1X2, double chance, draw-no-bet, goal totals, both teams to score, team totals, corners, cards, and player props when sources support them.
- Prefer confirmed starting lineups. If not yet published, use the most likely projected XI only when confidence is at least 0.60; label it as predicted and confidence-weight its lineup-fit evidence. Skip unavailable or lower-confidence lineups.
- Review each player's last 10 competitive appearances, the coach's last 10 matches in the current spell, and the last 20 matches for tactical patterns.
- Review public comments from the last 30 days, favoring official press conferences and named reputable reporters.
- Minimum composite evidence-support score: 70/100. This is evidence quality, not a probability of winning.
- Minimum combined public reference odds per slip: 50.0 decimal, no upper limit. Do not present third-party reference prices as SportyBet prices.
- No direct SportyBet access, automated booking, or wager submission. Prepare slips for manual entry only.

## Research and selection

Find the fixture, kickoff and source data from public pages. Prefer official league/club announcements for schedules and confirmed lineups. If lineups are not confirmed, compare reputable projected-lineup sources and select the most plausible XI only at confidence 0.60 or above. Search reputable statistical/news sources for form and comments. Search separately for player availability, coach statements, tactical patterns, and integrity reporting when relevant. Keep source URLs and publication/retrieval timestamps for every scored evidence dimension.

Assess lineup and role fit, recent player/team performance, coach tactics against the opponent, injuries/rest/context, and verified recent comments using the weights in `config/strategy.defaults.json`. Use sourced player/coach statistics and attributable comments; confidence-weight projected lineups. Mark unverified fixing posts as low-confidence warnings; hold candidates with credible reporting for review; exclude events with official investigations/findings until cleared.

Use only public odds that name the same fixture and market, and retain the odds source URL and retrieval time. If a market price or selection cannot be verified, do not invent one. A slip cannot meet the 50.0 threshold without leg prices. Do not call any result “sure”.

The composer ranks eligible selections by evidence score and then groups them into disjoint slips. A match + market pair may appear at most once across the generated batch and remains excluded after the user records a manual booking until kickoff. Emit every generated bundle that meets the odds threshold; do not enumerate all mathematical subsets.

## Feed and output

Write source-backed fixture and assessment data to `work/todays-feed.json` using the structure described in `docs/public-web-research.md` and the loader in `src/football_booking_bot/json_feed.py`. Use stable IDs from the data source, or deterministic namespaced IDs when a page provides none. Include a concise rationale for each candidate.

Run:

```powershell
python -m football_booking_bot.cli generate --input work/todays-feed.json --output outputs/slips.json
```

Return the generated slips with their lineup status, reference-odds caveat, evidence/rationale, and web citations. Tell the user to confirm the matching market and current price on SportyBet before manual entry. Omit candidates with stale, conflicting, or insufficiently sourced information.
