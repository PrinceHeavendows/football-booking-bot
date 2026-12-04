"""Resolve strategy picks against current data before handoff."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Sequence

from .models import (
    BetSlip,
    Fixture,
    SelectionRef,
    SlipLeg,
    is_match_result_market,
    market_key,
)


class InvalidSelection(ValueError):
    """A strategy pick is no longer available in the current fixture data."""


MAX_REFERENCE_ODDS_AGE = timedelta(hours=3)
MAX_PROBABILITY_AGE = timedelta(hours=24)


def build_slip(
    fixtures: Sequence[Fixture], selections: Sequence[SelectionRef]
) -> BetSlip:
    if not selections:
        raise InvalidSelection("The strategy returned no selections.")

    fixtures_by_id = {fixture.id: fixture for fixture in fixtures}
    legs: list[SlipLeg] = []
    seen: set[tuple[str, str, str]] = set()

    for selection in selections:
        key = market_key(
            selection.event_id, selection.market_id, selection.specifier
        )
        if key in seen:
            raise InvalidSelection(f"Duplicate match + market: {key}")
        seen.add(key)

        fixture = fixtures_by_id.get(selection.event_id)
        if fixture is None or not fixture.active:
            raise InvalidSelection(f"Fixture is unavailable: {selection.event_id}")

        market = next(
            (
                market
                for market in fixture.markets
                if market.id == selection.market_id
                and market.specifier == selection.specifier
            ),
            None,
        )
        if market is None or not market.active:
            raise InvalidSelection(f"Market is unavailable: {selection.market_id}")
        if is_match_result_market(market):
            raise InvalidSelection(
                f"Match result markets are excluded: {selection.market_id}"
            )

        outcome = next(
            (item for item in market.outcomes if item.id == selection.outcome_id),
            None,
        )
        if outcome is None or not outcome.active or outcome.odds <= 1:
            raise InvalidSelection(f"Outcome is unavailable: {selection.outcome_id}")
        if outcome.estimated_probability is None:
            raise InvalidSelection(
                f"Outcome lacks a source-backed probability: {selection.outcome_id}"
            )
        if outcome.probability_retrieved_at is None:
            raise InvalidSelection(
                f"Outcome probability lacks a retrieval timestamp: {selection.outcome_id}"
            )
        now = datetime.now(timezone.utc)
        probability_age = now - outcome.probability_retrieved_at.astimezone(
            timezone.utc
        )
        if probability_age < timedelta(0) or probability_age > MAX_PROBABILITY_AGE:
            raise InvalidSelection(
                f"Outcome probability is stale: {selection.outcome_id}"
            )
        if outcome.odds_source_url is None or outcome.odds_retrieved_at is None:
            raise InvalidSelection(
                f"Public reference odds lack a source or timestamp: {selection.outcome_id}"
            )
        odds_age = now - outcome.odds_retrieved_at.astimezone(timezone.utc)
        if odds_age < timedelta(0) or odds_age > MAX_REFERENCE_ODDS_AGE:
            raise InvalidSelection(
                f"Public reference odds are stale: {selection.outcome_id}"
            )

        legs.append(SlipLeg(fixture=fixture, market=market, outcome=outcome))

    combined_odds = Decimal("1")
    for leg in legs:
        combined_odds *= leg.outcome.odds

    return BetSlip(legs=tuple(legs), combined_odds=combined_odds)


def format_for_sportybet(slip: BetSlip) -> str:
    """Prepare a slip for manual entry; this does not contact SportyBet."""
    lines = ["SportyBet entry sheet", ""]
    for index, leg in enumerate(slip.legs, start=1):
        kickoff = leg.fixture.starts_at.isoformat()
        lines.extend(
            [
                f"{index}. {leg.fixture.competition}: {leg.fixture.home_team} v {leg.fixture.away_team}",
                f"   Kickoff: {kickoff}",
                "   Current-season squad depth: "
                f"{leg.fixture.squad_depth_season or 'unavailable'} "
                f"({leg.fixture.squad_depth_confidence:.0%} confidence)",
                f"   Market: {leg.market.name}",
                f"   Selection: {leg.outcome.name}",
                f"   Estimated probability: {leg.outcome.estimated_probability:.1%}",
                f"   Probability method: {leg.outcome.probability_method}",
                f"   Probability source: {leg.outcome.probability_source_url}",
                f"   Public reference odds (confirm on SportyBet): {leg.outcome.odds}",
                f"   Odds source: {leg.outcome.odds_source_url or 'not supplied'}",
                "",
            ]
        )
    lines.append(f"Combined odds: {slip.combined_odds}")
    lines.append("Enter and verify this slip manually on SportyBet.")
    return "\n".join(lines)
