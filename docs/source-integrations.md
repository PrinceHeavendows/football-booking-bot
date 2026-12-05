# Public source integrations

The source adapters give this project reproducible fixture discovery, historical data, and calibration snapshots without making the slip engine depend on a provider. Run them from the repository root. Outputs and downloaded source caches stay in ignored `work/` paths.

## 1. OpenFootball fixture candidates

Repository: [openfootball/football.json](https://github.com/openfootball/football.json)

```powershell
python -m football_booking_bot.cli sources fixtures --date 2026-12-02 --output work/fixture-candidates.json
```

The OpenFootball component of the merged command lists JSON data files for the requested season, fetches fixture records on that date, and adds them to the candidate list. It preserves the published time string but deliberately sets `timezone` to `null`. The output is not a normalized slip feed: verify every fixture, event status, and kickoff timezone using an official league or club source before considering it. The dataset contains no odds, current-season squad-depth evidence, player statistics, or market outcomes. Coverage depends on upstream volunteer updates; the repo's Nigeria data may not contain the current NPFL season.

The repository describes its data as public-domain/CC0. The `football.json` files are generated from upstream Football.TXT repositories; see [the project README](https://github.com/openfootball/football.json#readme) and [OpenFootball help](https://github.com/openfootball/help) for how coverage and updates work.

## 2. open-matchday broad fixture candidates

Repository: [oladeeayo/open-matchday](https://github.com/oladeeayo/open-matchday)

The fixture command also reads the repository's season CSVs and merges those candidates with OpenFootball by date and normalized home/away team names. Its [competition index](https://github.com/oladeeayo/open-matchday/blob/master/LEAGUE_INDEX.md) currently lists about 75 competitions, widening fixture discovery beyond prominent leagues. The adapter reads each listed `fixtures_YYZZ.csv` file, keeps candidates for the requested date, preserves the published time string, and leaves timezone unset. The result is still a discovery list: verify the event, date, competition, kickoff, and timezone independently before researching a market.

The repo's [disclaimer](https://github.com/oladeeayo/open-matchday/blob/master/DISCLAIMER.md) limits use to informational, non-commercial use with attribution and says upstream terms also apply. Attribute the source whenever derived fixture data are published. Its fixtures contain no current-season squad-depth evidence, odds, player statistics, comments, or probabilities, and the 75-competition index is not exhaustive worldwide.

The merged command is:

```powershell
python -m football_booking_bot.cli sources fixtures --date 2026-12-02 --output work/fixture-candidates.json
```

The output includes each source's candidate count and license notice. A same-day match found by either feed remains unverified. If a source is unavailable, the other source is still used and the error is recorded.

## 3. SoccerData statistics and schedules

Repository: [probberechts/soccerdata](https://github.com/probberechts/soccerdata)

Install the optional extra with Python 3.14 or earlier, then request an available provider table. The current upstream package metadata declares `requires-python >=3.10,<3.15`, so this adapter cannot be run in the repository's Python 3.15.2 environment until SoccerData ships Python 3.15 support.

```powershell
python -m pip install -e .[research]
python -m football_booking_bot.cli sources soccerdata --provider FBref --league "ENG-Premier League" --season 2627 --dataset schedule --output work/fbref-schedule.json
python -m football_booking_bot.cli sources soccerdata --provider FBref --league "ENG-Premier League" --season 2627 --dataset team-season --output work/fbref-team-stats.json
python -m football_booking_bot.cli sources soccerdata --provider FBref --league "ENG-Premier League" --season 2627 --dataset player-season --output work/fbref-player-stats.json
```

Provider class names and season codes depend on the installed SoccerData version. Use `--provider` for an installed reader, and check that reader's supported leagues and methods. Only schedule, team-season, and player-season tables are exposed by this adapter. The scraper may fail or return no rows when a site changes, blocks requests, or does not cover the chosen league. Follow the upstream site's terms and scrape limits. These data can inform historical form and tactical analysis, but do not confirm today's XI or produce market probabilities.

See [SoccerData's source and API docs](https://github.com/probberechts/soccerdata/tree/master/docs) and its [supported Python range](https://github.com/probberechts/soccerdata/blob/master/pyproject.toml).

## 4. StatsBomb Open Data historical match summaries

Repository: [hudl/open-data](https://github.com/hudl/open-data)

First save the coverage catalog, then choose a competition ID and season ID from that file. Fetching one match requires both IDs and its match ID:

```powershell
python -m football_booking_bot.cli sources statsbomb catalog --output work/statsbomb-catalog.json
python -m football_booking_bot.cli sources statsbomb match --competition-id 43 --season-id 106 --match-id 3869151 --output work/statsbomb-match.json
```

The adapter summarizes an archived match record, historical lineup roster/starters where marked, and shot-event goals and summed StatsBomb xG. The archive covers only selected competitions/seasons and is historical. It cannot establish current-season squad depth, current player availability, or a current prediction. All summaries remain in `work/`.

StatsBomb's [Open Data terms](https://github.com/hudl/open-data#terms--conditions) require crediting StatsBomb and using its logo when derived analysis is published, shared, or distributed. Therefore, do not copy a StatsBomb-derived analysis into public slips or GitHub summaries unless the required credit and logo accompany it.

## 5. Settled-prediction calibration benchmark

Repository: [serayd61/football-predictions-open-data](https://github.com/serayd61/football-predictions-open-data)

```powershell
python -m football_booking_bot.cli sources calibrate --output work/prediction-calibration.json
```

This downloads settled 1X2 predictions and results, then reports multiclass Brier score, log loss, top-probability accuracy, reliability bins, and per-competition metrics. The source is limited to covered competitions and is not an upcoming fixture feed, odds source, or a forecast for this project's selections. Use it to study forecast calibration and compare similar records only; keep this project's own pre-match probabilities and outcomes in a separate log before claiming improved accuracy.

The dataset is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The generated report preserves the required attribution to [Football Analytics data](https://footballanalytics.pro/data).

## Daily use

`/start` remains the current research workflow. Use both fixture feeds as a broad discovery list and verify date, competition, event, and timezone against current sources. Search all source-supported market families except match-result/winner markets such as 1X2, double chance, draw-no-bet, and result handicaps. For every assessed outcome, store a probability from a named source or documented calculation with its own URL and timestamp; display it as a percentage and choose the highest-probability qualified non-result market per fixture. Prefer evidence support of 70/100 or more. Use 50–69/100 only when no 70+ candidate exists for that fixture, label it as a fallback, and exclude scores below 50. This fallback does not relax other gates. Use SoccerData tables only for covered competitions and check freshness. StatsBomb is a historical source and should not be treated as current-season squad-depth evidence. The calibration benchmark can inform how cautiously to interpret probabilities, but never turns evidence-support scores into winning chances. Keep current-season squad-depth, exact-market public odds, comments, statistics, and source timestamps in the normalized feed. Starting-lineup data are optional context. The manual SportyBet check still determines whether a market and price are available there.

The previous slip review produced a separate, anonymized summary in [strategy lessons](strategy-lessons.md). Raw match-by-match notes remain local in `work/strategy_reviews/`.
