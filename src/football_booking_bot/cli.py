"""Local command-line interface for generating manual-entry slips."""

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from .booking_history import BookingHistory
from .generation import generate_report
from .json_feed import load_feed
from .reporting import slip_from_report
from .sources import (
    SourceError,
    fixture_candidates,
    prediction_calibration,
    soccerdata_extract,
    statsbomb_catalog,
    statsbomb_match_summary,
    today_lagos,
    write_json,
)


def _generate(args: argparse.Namespace) -> int:
    if not Path(args.input).is_file():
        print(
            f"Input feed not found: {args.input}\n"
            "Use /start in Codex to research current fixtures and prepare a source-backed feed."
        )
        return 2
    fixtures, assessments = load_feed(args.input)
    report, _ = generate_report(
        fixtures,
        assessments,
        args.history,
        minimum_combined_odds=Decimal(args.minimum_odds),
        first_slip_number=args.slip_number,
    )
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Generated {len(report['slips'])} slip(s): {output_path}")
    return 0


def _record(args: argparse.Namespace) -> int:
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    slip_data = next(
        (item for item in report["slips"] if item["slip_id"] == args.slip_id),
        None,
    )
    if slip_data is None:
        raise ValueError(f"Slip ID not found: {args.slip_id}")
    BookingHistory(args.history).record_manual_booking(
        slip_from_report(slip_data), args.booking_code
    )
    print(f"Recorded {args.slip_id}; its exact market lines expire at kickoff.")
    return 0


def _source_fixtures(args: argparse.Namespace) -> int:
    target_date = date.fromisoformat(args.date)
    payload = fixture_candidates(target_date, args.season)
    output = write_json(args.output, payload)
    print(
        f"Saved {payload['candidate_count']} unverified fixture candidate(s) "
        f"across {payload['competition_count']} competitions: {output}"
    )
    for source in payload["source_reports"]:
        print(f"  {source['name']}: {source['candidate_count']} candidate(s)")
    if payload["source_errors"]:
        for source_error in payload["source_errors"]:
            print(
                f"  Source unavailable: {source_error['source']}: "
                f"{source_error['error']}"
            )
    print("Confirm fixture identity and kickoff timezone from current official or reputable sources before use.")
    return 0


def _source_calibrate(args: argparse.Namespace) -> int:
    payload = prediction_calibration()
    output = write_json(args.output, payload)
    metrics = payload["metrics"]
    print(
        f"Calibrated {metrics['matches']} settled 1X2 rows; "
        f"Brier={metrics['multiclass_brier_score']}, accuracy={metrics['argmax_accuracy']:.1%}: {output}"
    )
    return 0


def _source_statsbomb_catalog(args: argparse.Namespace) -> int:
    payload = statsbomb_catalog()
    output = write_json(args.output, payload)
    print(f"Saved {len(payload['competitions'])} StatsBomb archive entries: {output}")
    return 0


def _source_statsbomb_match(args: argparse.Namespace) -> int:
    payload = statsbomb_match_summary(args.competition_id, args.season_id, args.match_id)
    output = write_json(args.output, payload)
    print(f"Saved historical StatsBomb match summary: {output}")
    return 0


def _source_soccerdata(args: argparse.Namespace) -> int:
    payload = soccerdata_extract(
        provider=args.provider,
        league=args.league,
        season=args.season,
        dataset=args.dataset,
    )
    output = write_json(args.output, payload)
    print(f"Saved {payload['record_count']} {args.dataset} row(s): {output}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="football-booking-bot")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Generate manual-entry slips from a feed")
    generate.add_argument("--input", required=True, help="Normalized fixture/evidence JSON")
    generate.add_argument("--output", default="outputs/slips.json")
    generate.add_argument("--history", default="work/booked_markets.sqlite3")
    generate.add_argument(
        "--minimum-odds",
        default="50",
        help="Minimum combined decimal odds for this run (default: 50)",
    )
    generate.add_argument(
        "--slip-number",
        type=int,
        default=1,
        help="Starting slip number in the report (default: 1)",
    )
    generate.set_defaults(handler=_generate)

    record = subparsers.add_parser(
        "record", help="Record a code created manually on SportyBet"
    )
    record.add_argument("--report", required=True, help="JSON generated by the generate command")
    record.add_argument("--slip-id", required=True)
    record.add_argument("--booking-code", required=True)
    record.add_argument("--history", default="work/booked_markets.sqlite3")
    record.set_defaults(handler=_record)

    sources = subparsers.add_parser("sources", help="Read public football research and calibration sources")
    source_commands = sources.add_subparsers(dest="source_command", required=True)

    fixtures = source_commands.add_parser(
        "fixtures", help="Discover fixture candidates across available public sources"
    )
    fixtures.add_argument("--date", default=today_lagos().isoformat(), help="Date in YYYY-MM-DD (Africa/Lagos default)")
    fixtures.add_argument("--season", default=None, help="Season such as 2026-27; inferred from date if omitted")
    fixtures.add_argument("--output", default="work/fixture-candidates.json")
    fixtures.set_defaults(handler=_source_fixtures)

    calibrate = source_commands.add_parser(
        "calibrate", help="Score the public settled 1X2 prediction dataset"
    )
    calibrate.add_argument("--output", default="work/prediction-calibration.json")
    calibrate.set_defaults(handler=_source_calibrate)

    statsbomb = source_commands.add_parser("statsbomb", help="Inspect historical StatsBomb Open Data")
    statsbomb_commands = statsbomb.add_subparsers(dest="statsbomb_command", required=True)
    catalog = statsbomb_commands.add_parser("catalog", help="Save the archived competitions and seasons")
    catalog.add_argument("--output", default="work/statsbomb-catalog.json")
    catalog.set_defaults(handler=_source_statsbomb_catalog)
    match = statsbomb_commands.add_parser("match", help="Summarize one archived match ID")
    match.add_argument("--competition-id", type=int, required=True)
    match.add_argument("--season-id", type=int, required=True)
    match.add_argument("--match-id", type=int, required=True)
    match.add_argument("--output", default="work/statsbomb-match.json")
    match.set_defaults(handler=_source_statsbomb_match)

    soccer = source_commands.add_parser("soccerdata", help="Fetch an optional SoccerData source table")
    soccer.add_argument("--provider", default="FBref", help="Provider class in the installed soccerdata package")
    soccer.add_argument("--league", required=True, help="Provider-specific league name")
    soccer.add_argument("--season", required=True, help="Provider-specific season code, e.g. 2025-26 or 2526")
    soccer.add_argument("--dataset", choices=("schedule", "team-season", "player-season"), default="schedule")
    soccer.add_argument("--output", default="work/soccerdata.json")
    soccer.set_defaults(handler=_source_soccerdata)

    args = parser.parse_args()
    try:
        return args.handler(args)
    except SourceError as exc:
        print(f"Source error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
