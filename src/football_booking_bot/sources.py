"""Adapters for public football research repositories.

These sources enrich research and calibration; none is an odds feed or a
substitute for checking an upcoming fixture, market, current-season squad depth,
and kickoff time.
"""

from __future__ import annotations

import csv
import hashlib
import inspect
import io
import json
import math
import re
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


OPENFOOTBALL_API = "https://api.github.com/repos/openfootball/football.json/git/trees/master?recursive=1"
OPENFOOTBALL_RAW = "https://raw.githubusercontent.com/openfootball/football.json/master/"
OPEN_MATCHDAY_TREE = "https://api.github.com/repos/oladeeayo/open-matchday/git/trees/master?recursive=1"
OPEN_MATCHDAY_RAW = "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/"
OPEN_MATCHDAY_INDEX = OPEN_MATCHDAY_RAW + "LEAGUE_INDEX.md"
PREDICTIONS_CSV = "https://raw.githubusercontent.com/serayd61/football-predictions-open-data/main/data/all.csv"
STATSBOMB_RAW = "https://raw.githubusercontent.com/hudl/open-data/master/data/"
PREDICTIONS_LICENSE = "CC BY 4.0"


class SourceError(RuntimeError):
    """Raised when a public source cannot be read or parsed."""


def today_lagos() -> date:
    try:
        return datetime.now(ZoneInfo("Africa/Lagos")).date()
    except ZoneInfoNotFoundError:
        # Lagos has observed UTC+01:00 year-round; keep the CLI usable on
        # minimal Windows Python installations without the tzdata package.
        return datetime.now(timezone(timedelta(hours=1))).date()


def default_season(for_date: date) -> str:
    start_year = for_date.year if for_date.month >= 7 else for_date.year - 1
    return f"{start_year}-{(start_year + 1) % 100:02d}"


def _cache_file(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{digest}.cache"


def _get_bytes(
    url: str,
    *,
    cache_dir: Path | None = None,
    cache_seconds: int = 0,
    timeout: int = 40,
) -> bytes:
    cache_path = _cache_file(cache_dir, url) if cache_dir else None
    if cache_path and cache_seconds > 0 and cache_path.is_file():
        age = datetime.now(timezone.utc).timestamp() - cache_path.stat().st_mtime
        if age <= cache_seconds:
            return cache_path.read_bytes()

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "football-booking-bot research adapter (public data)",
            "Accept": "application/vnd.github+json, text/csv, application/json, */*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceError(f"Could not fetch {url}: {exc}") from exc

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(body)
    return body


def _get_json(url: str, *, cache_dir: Path | None = None, cache_seconds: int = 0) -> Any:
    try:
        return json.loads(
            _get_bytes(url, cache_dir=cache_dir, cache_seconds=cache_seconds).decode("utf-8-sig")
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SourceError(f"The response from {url} was not valid JSON: {exc}") from exc


def _write_json(path: str | Path, payload: Any) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def _has_result(match: dict[str, Any]) -> bool:
    if match.get("result") or match.get("home_score") is not None or match.get("away_score") is not None:
        return True
    score = match.get("score")
    if isinstance(score, dict):
        return any(value not in (None, "", [], {}) for value in score.values())
    return score not in (None, "", [], {})


def _find_openfootball_matches(node: Any, source_path: str, inherited_competition: str = ""):
    if isinstance(node, list):
        for item in node:
            yield from _find_openfootball_matches(item, source_path, inherited_competition)
        return
    if not isinstance(node, dict):
        return

    competition = str(node.get("name") or node.get("competition") or inherited_competition)
    if (
        node.get("date")
        and (node.get("team1") or node.get("home_team"))
        and (node.get("team2") or node.get("away_team"))
    ):
        yield node, source_path, competition
        return

    for value in node.values():
        yield from _find_openfootball_matches(value, source_path, competition)


def openfootball_candidates(
    for_date: date,
    season: str | None = None,
    *,
    cache_dir: Path = Path("work/source-cache/openfootball"),
) -> dict[str, Any]:
    """Fetch same-day upcoming fixture candidates; kickoff timezone remains unknown."""
    season = season or default_season(for_date)
    tree = _get_json(OPENFOOTBALL_API, cache_dir=cache_dir, cache_seconds=6 * 60 * 60)
    paths = [
        item.get("path", "")
        for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and item.get("path", "").lower().endswith(".json")
        and season in item.get("path", "")
    ]
    candidates: list[dict[str, Any]] = []
    failed_paths: list[str] = []
    for relative_path in sorted(paths):
        url = OPENFOOTBALL_RAW + relative_path
        try:
            dataset = _get_json(url, cache_dir=cache_dir, cache_seconds=30 * 60)
        except SourceError:
            failed_paths.append(relative_path)
            continue
        for match, source_path, competition in _find_openfootball_matches(dataset, relative_path):
            match_date = str(match.get("date", ""))[:10]
            if match_date != for_date.isoformat() or _has_result(match):
                continue
            home = str(match.get("team1") or match.get("home_team"))
            away = str(match.get("team2") or match.get("away_team"))
            stable_key = f"openfootball:{source_path}:{match_date}:{home}:{away}"
            candidates.append(
                {
                    "id": "of-" + hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:16],
                    "competition": competition or Path(source_path).stem,
                    "home_team": home,
                    "away_team": away,
                    "date": match_date,
                    "time_as_published": match.get("time"),
                    "timezone": None,
                    "status": "unverified_candidate",
                    "source": "OpenFootball / football.json",
                    "source_license": "Public domain / CC0 as stated by the repository.",
                    "source_url": url,
                    "source_path": source_path,
                    "requires_official_fixture_and_timezone_check": True,
                }
            )
    candidates.sort(key=lambda item: (item["competition"], item["home_team"], item["away_team"]))
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_date": for_date.isoformat(),
        "season": season,
        "source": "https://github.com/openfootball/football.json",
        "source_license": "Public domain / CC0 as stated by the repository",
        "candidate_count": len(candidates),
        "candidates": candidates,
        "failed_files": failed_paths,
        "limitations": [
            "This community-maintained dataset may be incomplete or stale.",
            "Published match times do not provide a guaranteed timezone.",
            "No current-season squad-depth evidence, odds, or player-level statistics are included.",
            "Candidates must be checked against official or reputable current sources before research or slip generation.",
        ],
    }


def _open_matchday_season_code(season: str) -> str:
    match = re.fullmatch(r"(\d{4})-(\d{2})", season)
    if match is None:
        raise SourceError(
            f"Season must use the YYYY-YY format for open-matchday: {season!r}."
        )
    return f"{int(match.group(1)) % 100:02d}{match.group(2)}"


def _open_matchday_league_index(
    *, cache_dir: Path
) -> dict[str, tuple[str, str]]:
    try:
        index_text = _get_bytes(
            OPEN_MATCHDAY_INDEX,
            cache_dir=cache_dir,
            cache_seconds=12 * 60 * 60,
        ).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SourceError("open-matchday's league index was not valid UTF-8.") from exc

    leagues: dict[str, tuple[str, str]] = {}
    row_pattern = re.compile(
        r"^\|\s*`(?P<folder>[^`]+)`\s*\|\s*(?P<league>[^|]+)\|\s*(?P<country>[^|]+)\|",
        re.MULTILINE,
    )
    for match in row_pattern.finditer(index_text):
        leagues[match.group("folder")] = (
            match.group("league").strip(),
            match.group("country").strip(),
        )
    return leagues


def open_matchday_candidates(
    for_date: date,
    season: str | None = None,
    *,
    cache_dir: Path = Path("work/source-cache/open-matchday"),
) -> dict[str, Any]:
    """Read broad, daily fixture CSVs from the open-matchday public repository.

    The repository currently tracks 75 competitions. Its fixture dates and
    kickoff strings are discovery data only: keep the published time intact
    and verify the event, date, and timezone with an official source.
    """
    season = season or default_season(for_date)
    season_code = _open_matchday_season_code(season)
    tree = _get_json(
        OPEN_MATCHDAY_TREE,
        cache_dir=cache_dir,
        cache_seconds=6 * 60 * 60,
    )
    fixture_paths = sorted(
        item.get("path", "")
        for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and item.get("path", "").startswith("data/")
        and item.get("path", "").endswith(f"/fixtures_{season_code}.csv")
    )
    if not fixture_paths:
        raise SourceError(
            f"open-matchday has no fixture CSV files for season {season_code}."
        )

    league_index = _open_matchday_league_index(cache_dir=cache_dir)
    target = for_date.isoformat()
    candidates: list[dict[str, Any]] = []
    failed_paths: list[dict[str, str]] = []

    def read_fixture_file(path: str) -> tuple[str, list[dict[str, Any]]]:
        url = OPEN_MATCHDAY_RAW + path
        body = _get_bytes(url, cache_dir=cache_dir, cache_seconds=30 * 60)
        try:
            rows = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
            required_columns = {"date", "time", "home", "away"}
            if not required_columns.issubset(set(rows.fieldnames or ())):
                raise SourceError(
                    f"Fixture CSV is missing required columns: {path}"
                )
            return path, [row for row in rows if row.get("date", "")[:10] == target]
        except (UnicodeDecodeError, csv.Error) as exc:
            raise SourceError(f"Could not parse fixture CSV {path}: {exc}") from exc

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {
            executor.submit(read_fixture_file, path): path for path in fixture_paths
        }
        for future in as_completed(futures):
            path = futures[future]
            try:
                path, rows = future.result()
            except SourceError as exc:
                failed_paths.append({"path": path, "error": str(exc)})
                continue

            folder = path.split("/")[1] if len(path.split("/")) > 2 else "unknown"
            league, country = league_index.get(folder, (folder, ""))
            source_url = OPEN_MATCHDAY_RAW + path
            for row in rows:
                home = (row.get("home") or "").strip()
                away = (row.get("away") or "").strip()
                if not home or not away:
                    continue
                published_date = (row.get("date") or "")[:10]
                published_time = (row.get("time") or "").strip() or None
                stable_key = (
                    f"open-matchday:{folder}:{published_date}:{home}:{away}"
                )
                candidates.append(
                    {
                        "id": "om-"
                        + hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:16],
                        "competition": f"{league} ({country})" if country else league,
                        "home_team": home,
                        "away_team": away,
                        "date": published_date,
                        "time_as_published": published_time,
                        "timezone": None,
                        "status": "unverified_candidate",
                        "source": "open-matchday",
                        "source_url": source_url,
                        "source_path": path,
                        "source_license": "Informational, non-commercial use with attribution; upstream provider terms also apply.",
                        "requires_official_fixture_and_timezone_check": True,
                    }
                )

    candidates.sort(
        key=lambda item: (
            item["competition"],
            item["date"],
            item["time_as_published"] or "",
            item["home_team"],
            item["away_team"],
        )
    )
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_date": target,
        "season": season,
        "season_code": season_code,
        "source": "https://github.com/oladeeayo/open-matchday",
        "source_license": "Informational, non-commercial use with attribution; upstream provider terms also apply.",
        "tracked_competition_count": len(league_index),
        "competition_count": len({item["competition"] for item in candidates}),
        "fixture_files_checked": len(fixture_paths),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "failed_files": failed_paths,
        "limitations": [
            "The source tracks a broad but finite set of competitions, not every football competition worldwide.",
            "Published fixtures are unverified candidates; independently check the event and kickoff.",
            "The source publishes dates and times in its own conventions; timezone is intentionally left unknown.",
            "No current-season squad-depth evidence, injuries, odds, comments, or market probabilities are included.",
            "Use is informational and non-commercial; attribute open-matchday and follow each upstream provider's terms.",
        ],
    }


def _fixture_dedupe_key(candidate: dict[str, Any]) -> tuple[str, str, str]:
    def normalize_team(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", value.casefold())

    return (
        str(candidate.get("date", "")),
        normalize_team(str(candidate.get("home_team", ""))),
        normalize_team(str(candidate.get("away_team", ""))),
    )


def fixture_candidates(
    for_date: date,
    season: str | None = None,
    *,
    openfootball_cache_dir: Path = Path("work/source-cache/openfootball"),
    open_matchday_cache_dir: Path = Path("work/source-cache/open-matchday"),
) -> dict[str, Any]:
    """Merge broad daily fixtures from every configured public source."""
    collected: list[dict[str, Any]] = []
    source_reports: list[dict[str, Any]] = []
    source_errors: list[dict[str, str]] = []

    adapters = (
        (
            "OpenFootball",
            lambda: openfootball_candidates(
                for_date, season, cache_dir=openfootball_cache_dir
            ),
        ),
        (
            "open-matchday",
            lambda: open_matchday_candidates(
                for_date, season, cache_dir=open_matchday_cache_dir
            ),
        ),
    )
    for source_name, adapter in adapters:
        try:
            payload = adapter()
        except SourceError as exc:
            source_errors.append({"source": source_name, "error": str(exc)})
            continue
        source_reports.append(
            {
                "name": source_name,
                "source": payload.get("source"),
                "license": payload.get("source_license"),
                "candidate_count": payload.get("candidate_count", 0),
                "failed_files": payload.get("failed_files", []),
            }
        )
        collected.extend(payload.get("candidates", []))

    if not source_reports:
        detail = "; ".join(
            f"{item['source']}: {item['error']}" for item in source_errors
        )
        raise SourceError(f"All fixture sources failed. {detail}")

    merged: dict[tuple[str, str, str], dict[str, Any]] = {}
    for candidate in collected:
        key = _fixture_dedupe_key(candidate)
        existing = merged.get(key)
        if existing is None:
            candidate["source_records"] = [
                {
                    "name": candidate.get("source"),
                    "url": candidate.get("source_url"),
                    "license": candidate.get("source_license"),
                }
            ]
            merged[key] = candidate
            continue
        record = {
            "name": candidate.get("source"),
            "url": candidate.get("source_url"),
            "license": candidate.get("source_license"),
        }
        if record not in existing["source_records"]:
            existing["source_records"].append(record)

    candidates = sorted(
        merged.values(),
        key=lambda item: (
            item["date"],
            item["time_as_published"] or "",
            item["competition"],
            item["home_team"],
            item["away_team"],
        ),
    )
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_date": for_date.isoformat(),
        "season": season or default_season(for_date),
        "source": "OpenFootball + open-matchday",
        "source_reports": source_reports,
        "source_errors": source_errors,
        "candidate_count": len(candidates),
        "competition_count": len({item["competition"] for item in candidates}),
        "candidates": candidates,
        "limitations": [
            "This is a multi-source discovery list, not a verified fixture feed.",
            "Coverage differs by source and is not exhaustive worldwide.",
            "Times and timezone fields must be confirmed from official or reputable current sources before slip research.",
        "The sources provide fixtures only; they do not provide current-season squad depth, odds, probabilities, injuries, or comments.",
        ],
    }


def _result_key(value: str) -> int:
    return {"1": 0, "X": 1, "2": 2}[value]


def _score_prediction_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    total_brier = 0.0
    total_log_loss = 0.0
    total_correct = 0
    valid: list[tuple[list[float], int, str]] = []
    by_league: dict[str, list[tuple[list[float], int]]] = defaultdict(list)
    for row in rows:
        try:
            probabilities = [float(row[key]) for key in ("p_home", "p_draw", "p_away")]
            actual = _result_key(row["result"])
            if not all(0 <= value <= 1 for value in probabilities):
                continue
            if abs(sum(probabilities) - 1.0) > 0.02:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        valid.append((probabilities, actual, row.get("league", "Unknown")))

    if not valid:
        raise SourceError("No valid settled probability rows were found in the prediction dataset.")

    calibration_counts = [{"n": 0, "predicted": 0.0, "observed": 0} for _ in range(10)]
    for probabilities, actual, league in valid:
        one_hot = [1.0 if idx == actual else 0.0 for idx in range(3)]
        brier = sum((p - observed) ** 2 for p, observed in zip(probabilities, one_hot))
        top_idx = max(range(3), key=probabilities.__getitem__)
        total_brier += brier
        total_log_loss += -math.log(max(probabilities[actual], 1e-15))
        total_correct += int(top_idx == actual)
        by_league[league].append((probabilities, actual))
        for idx, probability in enumerate(probabilities):
            bin_idx = min(int(probability * 10), 9)
            calibration_counts[bin_idx]["n"] += 1
            calibration_counts[bin_idx]["predicted"] += probability
            calibration_counts[bin_idx]["observed"] += int(idx == actual)

    def league_metrics(values: list[tuple[list[float], int]]) -> dict[str, Any]:
        league_brier = 0.0
        league_correct = 0
        for probabilities, actual in values:
            league_brier += sum(
                (probability - (1.0 if idx == actual else 0.0)) ** 2
                for idx, probability in enumerate(probabilities)
            )
            league_correct += int(max(range(3), key=probabilities.__getitem__) == actual)
        count = len(values)
        return {
            "matches": count,
            "multiclass_brier_score": round(league_brier / count, 6),
            "argmax_accuracy": round(league_correct / count, 4),
        }

    count = len(valid)
    bins = []
    for index, bucket in enumerate(calibration_counts):
        if not bucket["n"]:
            continue
        bins.append(
            {
                "probability_range": f"{index / 10:.1f}-{(index + 1) / 10:.1f}",
                "observations": bucket["n"],
                "mean_predicted_probability": round(bucket["predicted"] / bucket["n"], 4),
                "observed_frequency": round(bucket["observed"] / bucket["n"], 4),
            }
        )
    return {
        "matches": count,
        "multiclass_brier_score": round(total_brier / count, 6),
        "multiclass_log_loss": round(total_log_loss / count, 6),
        "argmax_accuracy": round(total_correct / count, 4),
        "reliability_bins_all_outcomes": bins,
        "by_competition": {
            league: league_metrics(values)
            for league, values in sorted(by_league.items())
        },
    }


def prediction_calibration(
    *, cache_dir: Path = Path("work/source-cache/predictions"),
) -> dict[str, Any]:
    csv_bytes = _get_bytes(PREDICTIONS_CSV, cache_dir=cache_dir, cache_seconds=6 * 60 * 60)
    try:
        rows = list(csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise SourceError(f"Could not read the settled prediction CSV: {exc}") from exc
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "https://github.com/serayd61/football-predictions-open-data",
        "dataset_url": PREDICTIONS_CSV,
        "canonical_attribution": "Football Analytics. Settled model predictions dataset: pre-match 1X2 probabilities and results. https://footballanalytics.pro/data",
        "license": PREDICTIONS_LICENSE,
        "metrics": _score_prediction_rows(rows),
        "use_limits": [
            "Historical settled 1X2 predictions only; not a current fixture or pick feed.",
            "Coverage is limited to the competitions in the source dataset.",
            "Do not use this result as a probability for a different model, competition, or market.",
            "Use the calibration report to set a cautious benchmark and continue tracking this project's own forecasts separately.",
        ],
    }


def statsbomb_catalog(*, cache_dir: Path = Path("work/source-cache/statsbomb")) -> dict[str, Any]:
    competitions_url = STATSBOMB_RAW + "competitions.json"
    entries = _get_json(competitions_url, cache_dir=cache_dir, cache_seconds=24 * 60 * 60)
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "https://github.com/hudl/open-data",
        "attribution": "StatsBomb Open Data. If publishing analysis derived from these data, follow the repository terms, including source credit and the required StatsBomb logo.",
        "competitions": entries,
        "limitation": "This is a selective historical archive, not a live fixture, current-season squad-depth, or complete player-statistics service.",
    }


def _statsbomb_lineup_summary(lineups: Any) -> list[dict[str, Any]]:
    result = []
    if not isinstance(lineups, list):
        return result
    for team in lineups:
        roster = []
        starters = []
        for player in team.get("lineup", []):
            name = player.get("player_name")
            if not name:
                continue
            roster.append(name)
            positions = player.get("positions") or []
            if any(position.get("start_reason") == "Starting XI" for position in positions):
                starters.append(name)
        result.append(
            {
                "team": team.get("team_name"),
                "coach": (team.get("coach") or {}).get("name"),
                "historical_roster": roster,
                "starters_when_identified": starters,
            }
        )
    return result


def _statsbomb_event_summary(events: Any) -> dict[str, Any]:
    teams: dict[str, dict[str, Any]] = defaultdict(lambda: {"shots": 0, "goals": 0, "xg_sum": 0.0, "shots_with_xg": 0})
    if isinstance(events, list):
        for event in events:
            if (event.get("type") or {}).get("name") != "Shot":
                continue
            team_name = (event.get("team") or {}).get("name") or "Unknown"
            shot = event.get("shot") or {}
            summary = teams[team_name]
            summary["shots"] += 1
            if (shot.get("outcome") or {}).get("name") == "Goal":
                summary["goals"] += 1
            xg = shot.get("statsbomb_xg")
            if isinstance(xg, (int, float)):
                summary["xg_sum"] += float(xg)
                summary["shots_with_xg"] += 1
    return {
        team: {
            "shots": values["shots"],
            "goals_in_shot_events": values["goals"],
            "summed_statsbomb_xg": round(values["xg_sum"], 3),
            "shots_with_xg": values["shots_with_xg"],
        }
        for team, values in sorted(teams.items())
    }


def statsbomb_match_summary(
    competition_id: int,
    season_id: int,
    match_id: int,
    *,
    cache_dir: Path = Path("work/source-cache/statsbomb"),
) -> dict[str, Any]:
    """Summarize one archived match; outputs remain local under work/."""
    match_url = STATSBOMB_RAW + f"matches/{competition_id}/{season_id}.json"
    matches = _get_json(match_url, cache_dir=cache_dir, cache_seconds=24 * 60 * 60)
    match_record = next(
        (item for item in matches if int(item.get("match_id", -1)) == match_id),
        None,
    )
    if match_record is None:
        raise SourceError(f"StatsBomb match {match_id} was not found in the public archive.")

    lineups_url = STATSBOMB_RAW + f"lineups/{match_id}.json"
    events_url = STATSBOMB_RAW + f"events/{match_id}.json"
    try:
        lineups = _get_json(lineups_url, cache_dir=cache_dir, cache_seconds=365 * 24 * 60 * 60)
    except SourceError:
        lineups = None
    try:
        events = _get_json(events_url, cache_dir=cache_dir, cache_seconds=365 * 24 * 60 * 60)
    except SourceError:
        events = None

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "StatsBomb Open Data",
        "source_url": "https://github.com/hudl/open-data",
        "match_url": match_url,
        "match": match_record,
        "historical_lineup_data": _statsbomb_lineup_summary(lineups),
        "historical_event_summary": _statsbomb_event_summary(events),
        "not_for_current_squad_depth_use": True,
        "attribution": "If this analysis is published or shared, credit StatsBomb and include the logo required by the StatsBomb Open Data terms.",
    }


def soccerdata_extract(
    *,
    provider: str,
    league: str,
    season: str,
    dataset: str,
    cache_dir: Path = Path("work/source-cache/soccerdata"),
) -> dict[str, Any]:
    """Read a source-backed table from the optional soccerdata package."""
    try:
        import soccerdata as sd  # type: ignore[import-not-found]
    except ImportError as exc:
        raise SourceError(
            "The optional soccerdata package is not installed. Install with `python -m pip install -e .[research]` "
            "in an interpreter supported by SoccerData; current upstream metadata requires Python <3.15."
        ) from exc

    reader_class = getattr(sd, provider, None)
    if reader_class is None:
        raise SourceError(f"soccerdata has no provider named {provider!r} in this installed version.")
    method_names = {
        "schedule": "read_schedule",
        "team-season": "read_team_season_stats",
        "player-season": "read_player_season_stats",
    }
    method_name = method_names[dataset]
    cache_dir.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, Any] = {"leagues": [league], "seasons": [season]}
    try:
        signature = inspect.signature(reader_class)
        if "data_dir" in signature.parameters:
            kwargs["data_dir"] = cache_dir
    except (TypeError, ValueError):
        pass
    try:
        reader = reader_class(**kwargs)
        method = getattr(reader, method_name, None)
        if method is None:
            raise SourceError(f"Provider {provider} does not expose {method_name}().")
        frame = method()
        if hasattr(frame, "reset_index"):
            frame = frame.reset_index()
        records = json.loads(frame.to_json(orient="records", date_format="iso", default_handler=str))
    except SourceError:
        raise
    except Exception as exc:
        raise SourceError(
            f"soccerdata {provider}.{method_name} failed for {league} {season}: {exc}. "
            "Source coverage and scraper behavior vary by league; check the source's terms and current availability."
        ) from exc

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "dataset": dataset,
        "league": league,
        "season": season,
        "source_project": "https://github.com/probberechts/soccerdata",
        "record_count": len(records),
        "records": records,
        "use_limits": [
            "Coverage is provider- and competition-specific; an empty table does not mean a team has no record.",
            "Scraped data may be delayed or change when the upstream site changes.",
            "Not a current-season squad-depth feed, odds feed, or probability model.",
            "Check upstream source terms and rate limits before repeated runs.",
        ],
    }


def write_json(path: str | Path, payload: Any) -> Path:
    return _write_json(path, payload)
