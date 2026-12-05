"""Reusable strategy-to-report service shared by the CLI and local workflow."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .booking_history import BookingHistory
from .models import BetSlip, Fixture
from .pipeline import SlipPipeline
from .reporting import report_slip
from .strategy import EvidenceDrivenStrategy, SelectionAssessment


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
        EvidenceDrivenStrategy(_EvidenceAnalyzer(assessments)),
        BookingHistory(history_path, read_only=history_read_only),
    )
    generated = pipeline.generate()
    slips = [
        {
            **report_slip(slip, f"S{index:03d}", assessment_by_key),
            "manual_entry": manual_entry,
        }
        for index, (slip, manual_entry) in enumerate(generated, start=1)
    ]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": "ng",
        "minimum_combined_decimal_odds": "50",
        "preferred_evidence_support_score": "70",
        "fallback_evidence_support_score": "50",
        "booking_mode": "manual_sportybet_entry",
        "slips": slips,
    }
    return report, tuple(slip for slip, _ in generated)
