"""Reusable strategy-to-report service shared by the CLI and local workflow."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from .booking_history import BookingHistory
from .models import BetSlip, Fixture
from .pipeline import SlipPipeline
from .reporting import report_slip
from .strategy import ProbabilityFirstStrategy, SelectionAssessment


class _FixtureProvider:
    def __init__(self, fixtures: tuple[Fixture, ...]) -> None:
        self.fixtures = fixtures

    def upcoming_fixtures(self) -> tuple[Fixture, ...]:
        return self.fixtures


class _EvidenceAnalyzer:
    def __init__(self, assessments: tuple[SelectionAssessment, ...]) -> None:
        self.assessments = assessments

    def assess(self, fixtures: tuple[Fixture, ...]) -> tuple[SelectionAssessment, ...]:
        return self.assessments


def generate_report(
    fixtures: tuple[Fixture, ...],
    assessments: tuple[SelectionAssessment, ...],
    history_path: str | Path,
    *,
    history_read_only: bool = False,
    minimum_combined_odds: Decimal = Decimal("50"),
    first_slip_number: int = 1,
) -> tuple[dict[str, Any], tuple[BetSlip, ...]]:
    """Run the deterministic strategy and return its report plus slip objects."""
    assessment_by_key = {
        (
            item.selection.event_id,
            item.selection.market_id,
            item.selection.outcome_id,
            item.selection.specifier,
        ): item
        for item in assessments
    }
    pipeline = SlipPipeline(
        _FixtureProvider(fixtures),
        ProbabilityFirstStrategy(
            _EvidenceAnalyzer(assessments), minimum_combined_odds
        ),
        BookingHistory(history_path, read_only=history_read_only),
        minimum_combined_odds,
    )
    generated = pipeline.generate()
    slips = [
        {
            **report_slip(slip, f"S{index:03d}", assessment_by_key),
            "manual_entry": manual_entry,
        }
        for index, (slip, manual_entry) in enumerate(
            generated, start=first_slip_number
        )
    ]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": "ng",
        "minimum_combined_decimal_odds": str(minimum_combined_odds),
        "strategy": "highest_source_probability_per_fixture_then_add_until_minimum_odds",
        "maximum_reference_odds_age_hours": "12",
        "maximum_probability_age_hours": "24",
        "combined_probability_note": "Product of per-leg estimates assuming independence; illustrative and not calibrated.",
        "booking_mode": "manual_sportybet_entry",
        "no_empty_output_reason": "The generator ranks every fresh, source-backed available market without squad-depth or market-family gates. It cannot invent a probability or price when the feed contains none.",
        "slips": slips,
    }
    return report, tuple(slip for slip, _ in generated)
