"""Source-probability selection and single-slip composition."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, Sequence

from .evidence import EvidenceProfile
from .models import Fixture, SelectionRef
from .slips import InvalidSelection, build_slip


@dataclass(frozen=True)
class SelectionAssessment:
    selection: SelectionRef
    evidence: EvidenceProfile | None = None
    rationale: str = ""


class AssessmentProvider(Protocol):
    def assess(
        self, fixtures: Sequence[Fixture]
    ) -> Sequence[SelectionAssessment]: ...


class ProbabilityFirstStrategy:
    """Take each fixture's strongest priced forecast, then reach the odds floor.

    The strategy does not require squad-depth, narrative evidence scores, or a
    preferred market family. It ranks valid, fresh, source-backed outcomes by
    estimated probability, keeps one outcome per fixture, and adds them in that
    order until the requested combined decimal odds are reached. The resulting
    accumulator probability is not assumed to be reliable or independent.
    """

    def __init__(
        self,
        analyzer: AssessmentProvider,
        minimum_combined_odds: Decimal = Decimal("50"),
    ) -> None:
        self.analyzer = analyzer
        self.minimum_combined_odds = minimum_combined_odds

    def generate_candidates(
        self, fixtures: Sequence[Fixture]
    ) -> Sequence[Sequence[SelectionRef]]:
        fixtures_by_id = {fixture.id: fixture for fixture in fixtures}
        valid: list[tuple[Decimal, Decimal, Decimal, SelectionRef]] = []

        for assessment in self.analyzer.assess(fixtures):
            fixture = fixtures_by_id.get(assessment.selection.event_id)
            if fixture is None or not fixture.active:
                continue
            try:
                single = build_slip(fixtures, (assessment.selection,))
            except InvalidSelection:
                continue

            outcome = single.legs[0].outcome
            probability = outcome.estimated_probability
            if probability is None:
                continue
            # Probability leads. The probability-times-price term is only a
            # tie-breaker between equally likely selections.
            valid.append(
                (probability, probability * outcome.odds, outcome.odds, assessment.selection)
            )

        valid.sort(key=lambda row: (row[0], row[1], row[2]), reverse=True)
        best_per_fixture: list[tuple[Decimal, Decimal, Decimal, SelectionRef]] = []
        seen_fixtures: set[str] = set()
        for candidate in valid:
            event_id = candidate[3].event_id
            if event_id in seen_fixtures:
                continue
            seen_fixtures.add(event_id)
            best_per_fixture.append(candidate)

        chosen: list[SelectionRef] = []
        combined = Decimal("1")
        for _probability, _tie_breaker, odds, selection in best_per_fixture:
            chosen.append(selection)
            combined *= odds
            if combined >= self.minimum_combined_odds:
                return (tuple(chosen),)

        # Keep the source-backed candidates visible to the caller. The pipeline
        # still enforces the 50.0 minimum, so insufficient source data cannot be
        # misrepresented as a qualifying slip.
        return (tuple(chosen),) if chosen else ()
