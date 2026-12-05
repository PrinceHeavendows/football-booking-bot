"""Evidence-gated selection and disjoint slip composition."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, Sequence

from .evidence import EvidenceProfile, PREFERRED_EVIDENCE_SCORE
from .models import Fixture, SelectionRef, SquadDepthStatus, market_key
from .slips import InvalidSelection, build_slip


@dataclass(frozen=True)
class SelectionAssessment:
    selection: SelectionRef
    evidence: EvidenceProfile
    rationale: str = ""


class EvidenceAnalyzer(Protocol):
    """Supply source-backed assessments from squad-depth, stats, and reporting."""

    def assess(
        self, fixtures: Sequence[Fixture]
    ) -> Sequence[SelectionAssessment]: ...


class EvidenceDrivenStrategy:
    """Filter weak/risky picks, then form non-overlapping 50+ slips.

    The analyzer is responsible for producing source-backed evidence scores and
    considering current-season squad depth, tactical, psychological,
    statistical, and comment signals. Prefer candidates scoring at least 70;
    use a 50–69 fallback only when that fixture has no 70+ candidate. For each
    fixture, choose the highest-probability candidate within its eligible tier.
    Those selections are then consumed in evidence-tier and probability order.
    Each fixture can
    contribute only one market to a generated batch.
    """

    def __init__(
        self,
        analyzer: EvidenceAnalyzer,
        minimum_combined_odds: Decimal = Decimal("50"),
    ) -> None:
        self.analyzer = analyzer
        self.minimum_combined_odds = minimum_combined_odds

    def generate_candidates(
        self, fixtures: Sequence[Fixture]
    ) -> Sequence[Sequence[SelectionRef]]:
        by_id = {fixture.id: fixture for fixture in fixtures}
        eligible: list[tuple[int, Decimal, Decimal, Decimal, SelectionRef]] = []

        for assessment in self.analyzer.assess(fixtures):
            fixture = by_id.get(assessment.selection.event_id)
            if (
                fixture is None
                or fixture.squad_depth_status != SquadDepthStatus.CURRENT_SEASON
                or not fixture.squad_depth_season
            ):
                continue
            if not assessment.evidence.qualifies_for(
                fixture.squad_depth_confidence
            ):
                continue
            try:
                single = build_slip(fixtures, (assessment.selection,))
            except InvalidSelection:
                continue
            probability = single.legs[0].outcome.estimated_probability
            if probability is None:
                continue
            support = assessment.evidence.support_score_for(
                fixture.squad_depth_confidence
            )
            eligible.append(
                (
                    int(support >= PREFERRED_EVIDENCE_SCORE),
                    probability,
                    support,
                    single.legs[0].outcome.odds,
                    assessment.selection,
                )
            )

        eligible.sort(key=lambda row: (row[0], row[1], row[2], row[3]), reverse=True)

        highest_by_fixture: list[
            tuple[int, Decimal, Decimal, Decimal, SelectionRef]
        ] = []
        seen_fixtures: set[str] = set()
        for candidate in eligible:
            fixture_id = candidate[4].event_id
            if fixture_id not in seen_fixtures:
                highest_by_fixture.append(candidate)
                seen_fixtures.add(fixture_id)
        eligible = highest_by_fixture

        candidates: list[tuple[SelectionRef, ...]] = []
        pending: list[SelectionRef] = []
        pending_markets: set[tuple[str, str, str]] = set()
        used_markets: set[tuple[str, str, str]] = set()
        combined_odds = Decimal("1")

        for _preferred, _probability, _support_score, odds, selection in eligible:
            key = market_key(
                selection.event_id, selection.market_id, selection.specifier
            )
            if key in used_markets or key in pending_markets:
                continue

            pending.append(selection)
            pending_markets.add(key)
            combined_odds *= odds

            if combined_odds >= self.minimum_combined_odds:
                candidates.append(tuple(pending))
                used_markets.update(pending_markets)
                pending = []
                pending_markets.clear()
                combined_odds = Decimal("1")

        return tuple(candidates)
