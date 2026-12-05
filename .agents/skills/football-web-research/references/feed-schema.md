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
      "starts_at": "2026-12-05T15:00:00+01:00",
      "active": true,
      "markets": [
        {
          "id": "total_goals",
          "name": "Total Goals Over/Under",
          "specifier": "2.5",
          "active": true,
          "outcomes": [
            {
              "id": "over_2_5",
              "name": "Over 2.5 Goals",
              "odds": "1.85",
              "active": true,
              "odds_source_url": "https://example.com/exact-match-market",
              "odds_retrieved_at": "2026-12-05T12:00:00+01:00",
              "estimated_probability": "0.72",
              "probability_method": "Public model probability; cross-checked against a second forecast",
              "probability_source_url": "https://example.com/exact-match-forecast",
              "probability_retrieved_at": "2026-12-05T12:00:00+01:00"
            }
          ]
        }
      ]
    }
  ],
  "assessments": [
    {
      "event_id": "source-stable-event-id",
      "market_id": "total_goals",
      "outcome_id": "over_2_5",
      "specifier": "2.5",
      "rationale": "Concise reason, including disagreement or a counter-signal."
    }
  ]
}
```

Fixture kickoff and retrieval timestamps must include a timezone. Use exact-match, exact-market decimal prices no older than 12 hours and source probabilities no older than 24 hours. `estimated_probability` is a decimal from 0 to 1; `0.72` is reported as `72.0%`. Include the source URL and named method for every probability. The price source can differ from the forecast source.

`assessments` is optional when source-backed probabilities are present on outcomes. The parser automatically creates candidate assessments from those outcomes. Assessments add rationale and may include a legacy `evidence` object, but evidence scores and squad-depth data are not eligibility requirements. All active pre-match markets are allowed, including result markets. Market `specifier` distinguishes lines such as Over 1.5 and Over 2.5.

The generator chooses the highest-probability valid market for each fixture, sorts the fixture selections by probability, and adds them until the single slip reaches at least 50.0 combined decimal reference odds. It reports per-leg source estimates and an illustrative product of the estimates with an independence warning. If the source-backed feed cannot supply enough eligible prices to reach 50.0, the project must report the data limitation rather than fabricate a line.
