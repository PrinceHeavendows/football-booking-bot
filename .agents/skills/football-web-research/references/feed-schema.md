# Normalized feed schema

The ChatGPT MCP tool accepts this object serialized as a JSON string. The local Codex workflow writes the same object to `work/todays-feed.json`.

```json
{
  "fixtures": [
    {
      "id": "source-stable-event-id",
      "competition": "Competition name",
      "home_team": "Home team",
      "away_team": "Away team",
      "starts_at": "2026-11-28T15:00:00+01:00",
      "squad_depth": {
        "status": "current_season",
        "season": "2026-27",
        "confidence": 0.85
      },
      "active": true,
      "markets": [
        {
          "id": "goals_over_under",
          "name": "Total goals over/under 1.5",
          "specifier": "total=1.5",
          "active": true,
          "outcomes": [
            {
              "id": "over",
              "name": "Over 1.5 goals",
              "odds": "1.85",
              "active": true,
              "odds_source_url": "https://example.com/odds",
              "odds_retrieved_at": "2026-11-28T12:00:00+01:00",
              "estimated_probability": "0.72",
              "probability_method": "Poisson estimate from both teams' recent xG",
              "probability_source_url": "https://example.com/model-or-statistics",
              "probability_retrieved_at": "2026-11-28T12:00:00+01:00"
            }
          ]
        },
        {
          "id": "goals_over_under",
          "name": "Total goals over/under 2.5",
          "specifier": "total=2.5",
          "active": true,
          "outcomes": [
            {
              "id": "over",
              "name": "Over 2.5 goals",
              "odds": "2.30",
              "active": true,
              "odds_source_url": "https://example.com/odds",
              "odds_retrieved_at": "2026-11-28T12:00:00+01:00"
            }
          ]
        },
        {
          "id": "both_teams_to_score",
          "name": "Both teams to score",
          "specifier": null,
          "active": true,
          "outcomes": [
            {
              "id": "yes",
              "name": "Yes",
              "odds": "1.90",
              "active": true,
              "odds_source_url": "https://example.com/odds",
              "odds_retrieved_at": "2026-11-28T12:00:00+01:00"
            }
          ]
        }
      ]
    }
  ],
  "assessments": [
    {
      "event_id": "source-stable-event-id",
      "market_id": "goals_over_under",
      "outcome_id": "over",
      "specifier": "total=1.5",
      "rationale": "Short evidence-based explanation.",
      "evidence": {
        "squad_depth_and_role_fit": 80,
        "recent_performance": 75,
        "coach_tactics_and_opponent_fit": 70,
        "injuries_rest_and_context": 80,
        "verified_comments": 60,
        "integrity_risk": "clear",
        "sources": [
          {
            "name": "Source name",
            "url": "https://example.com/report",
            "dimension": "squad_depth_and_role_fit",
            "published_at": "2026-11-28T10:00:00+01:00",
            "retrieved_at": "2026-11-28T12:00:00+01:00",
            "trust_level": 4,
            "summary": "What this source supports."
          }
        ]
      }
    }
  ]
}
```

Required timestamps include a timezone. Odds must be public reference prices for the exact fixture and market. The five evidence scores are 0–100 support scores, not estimated win probabilities. Prefer a composite score of 70 or more. If no 70+ market candidate exists for a fixture, a 50–69 candidate may be used and must be labeled as a fallback. Scores below 50 are excluded. This fallback does not relax source, probability, price, timestamp, squad-depth, or integrity checks. The outcome's odds source URL and retrieval time must both be present or both omitted; candidates without verifiable odds cannot contribute to the 50.0 minimum combined odds.

`squad_depth.status` must be `current_season`, with a competition-appropriate `season` label and a confidence from `0` to `1`. The research source must establish that the roster/depth data are for the competition's present season. Confidence must be at least `0.60`; it describes coverage and reliability of the squad-depth record, not the chance of a bet winning. Record current role/position coverage and rotation options in the rationale and supporting source summaries. Current injuries, suspensions, and player availability should be separately sourced as context. A predicted or confirmed starting XI is optional and does not replace squad-depth evidence.

`estimated_probability` is a decimal from `0` to `1` for that exact market outcome; for example, `0.72` is reported as `72.0%`. Every candidate outcome needs a probability method, source URL, and timezone-aware retrieval timestamp. Probabilities must come from a named public model or a clearly described calculation from cited data. Never infer them from the evidence scores. Probabilities older than 24 hours are skipped. The probability source can differ from the public odds source.

There is no code-level whitelist for non-result markets: include every practical active market whose exact line, odds, probability, and evidence can be sourced. Match winner/result markets are excluded, including 1X2, double chance, draw-no-bet, and handicap result lines. A market's stable `id` can be shared across lines; use `specifier` to distinguish exact lines (for example, totals 1.5 and 2.5). Assessments must repeat the matching `market_id` and `specifier`. Deduplication uses the exact event + market + specifier, so one line cannot be repeated across slips while a distinct line remains eligible.

After all filters, the generator selects the highest-probability qualified outcome per fixture, breaking ties by evidence support and then odds. Fixtures without current-season squad-depth data at the confidence threshold are skipped. It reports each selected probability as a percentage and ranks those fixture selections by probability when forming slips. It does not combine multiple markets from the same match in one generated batch.
