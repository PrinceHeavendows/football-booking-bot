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
      "lineup_status": "predicted",
      "lineup_confidence": 0.85,
      "active": true,
      "markets": [
        {
          "id": "source-market-id",
          "name": "Market name",
          "specifier": null,
          "active": true,
          "outcomes": [
            {
              "id": "source-outcome-id",
              "name": "Outcome name",
              "odds": "1.85",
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
      "market_id": "source-market-id",
      "outcome_id": "source-outcome-id",
      "specifier": null,
      "rationale": "Short evidence-based explanation.",
      "evidence": {
        "lineup_and_role_fit": 80,
        "recent_performance": 75,
        "coach_tactics_and_opponent_fit": 70,
        "injuries_rest_and_context": 80,
        "verified_comments": 60,
        "integrity_risk": "clear",
        "sources": [
          {
            "name": "Source name",
            "url": "https://example.com/report",
            "dimension": "lineup",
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

Required timestamps include a timezone. Odds must be public reference prices for the exact fixture and market. The five evidence scores are 0–100 support scores, not estimated win probabilities. The outcome's odds source URL and retrieval time must both be present or both omitted; candidates without verifiable odds cannot contribute to the 50.0 minimum.
