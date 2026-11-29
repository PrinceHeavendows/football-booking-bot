"""Generate qualified slips and prepare them for manual SportyBet entry."""

from decimal import Decimal
from datetime import datetime, timezone
from dataclasses import replace

from .booking_history import BookingHistory
from .models import BetSlip, LineupStatus, market_key
from .ports import FixtureProvider, Strategy
from .slips import build_slip, format_for_sportybet

MINIMUM_COMBINED_ODDS = Decimal("50")
MINIMUM_PREDICTED_LINEUP_CONFIDENCE = Decimal("0.60")


class SlipPipeline:
    def __init__(
        self,
        fixture_provider: FixtureProvider,
        strategy: Strategy,
        booking_history: BookingHistory,
    ) -> None:
        self.fixture_provider = fixture_provider
        self.strategy = strategy
        self.booking_history = booking_history

    def generate(self) -> tuple[tuple[BetSlip, str], ...]:
        now = datetime.now(timezone.utc)
        upcoming = tuple(
            fixture
            for fixture in self.fixture_provider.upcoming_fixtures()
            if fixture.active
            and (
                fixture.lineup_status == LineupStatus.CONFIRMED
                or (
                    fixture.lineup_status == LineupStatus.PREDICTED
                    and fixture.lineup_confidence
                    >= MINIMUM_PREDICTED_LINEUP_CONFIDENCE
                )
            )
            and fixture.starts_at.tzinfo is not None
            and fixture.starts_at > now
        )
        fixtures = tuple(
            replace(
                fixture,
                markets=tuple(
                    market
                    for market in fixture.markets
                    if not self.booking_history.is_used(
                        fixture.id, market.id, market.specifier
                    )
                ),
            )
            for fixture in upcoming
        )
        candidates = self.strategy.generate_candidates(fixtures)
        generated: list[tuple[BetSlip, str]] = []
        markets_used_this_run: set[tuple[str, str, str]] = set()

        for selections in candidates:
            slip = build_slip(fixtures, selections)
            if slip.combined_odds < MINIMUM_COMBINED_ODDS:
                continue

            market_keys = {
                market_key(leg.fixture.id, leg.market.id, leg.market.specifier)
                for leg in slip.legs
            }
            if market_keys & markets_used_this_run:
                continue
            if any(
                self.booking_history.is_used(event_id, market_id, specifier or None)
                for event_id, market_id, specifier in market_keys
            ):
                continue

            markets_used_this_run.update(market_keys)
            generated.append((slip, format_for_sportybet(slip)))

        return tuple(generated)
