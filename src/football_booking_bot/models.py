"""Normalized domain objects shared by the research and slip workflow."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


def market_key(
    event_id: str, market_id: str, specifier: str | None
) -> tuple[str, str, str]:
    """Identify one exact market, including a line such as goals over 2.5."""
    return (event_id, market_id, specifier or "")


class LineupStatus(StrEnum):
    CONFIRMED = "confirmed"
    PREDICTED = "predicted"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Outcome:
    id: str
    name: str
    odds: Decimal
    active: bool = True
    odds_source_url: str | None = None
    odds_retrieved_at: datetime | None = None

    def __post_init__(self) -> None:
        if (self.odds_source_url is None) != (self.odds_retrieved_at is None):
            raise ValueError("Public odds require both a source URL and retrieval time.")
        if self.odds_retrieved_at is not None and (
            self.odds_retrieved_at.tzinfo is None
            or self.odds_retrieved_at.utcoffset() is None
        ):
            raise ValueError("Odds retrieval time must include a timezone.")


@dataclass(frozen=True)
class Market:
    id: str
    name: str
    specifier: str | None
    outcomes: tuple[Outcome, ...]
    active: bool = True


@dataclass(frozen=True)
class Fixture:
    id: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    markets: tuple[Market, ...]
    active: bool = True
    lineup_status: LineupStatus = LineupStatus.UNAVAILABLE
    lineup_confidence: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.lineup_confidence < 0 or self.lineup_confidence > 1:
            raise ValueError("lineup_confidence must be between 0 and 1.")
        if self.lineup_status == LineupStatus.CONFIRMED and self.lineup_confidence == 0:
            object.__setattr__(self, "lineup_confidence", Decimal("1"))


@dataclass(frozen=True)
class SelectionRef:
    """Stable identifiers from the public market-data source."""

    event_id: str
    market_id: str
    outcome_id: str
    specifier: str | None = None


@dataclass(frozen=True)
class SlipLeg:
    fixture: Fixture
    market: Market
    outcome: Outcome


@dataclass(frozen=True)
class BetSlip:
    legs: tuple[SlipLeg, ...]
    combined_odds: Decimal
