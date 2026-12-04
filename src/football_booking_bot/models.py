"""Normalized domain objects shared by the research and slip workflow."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
import re


def market_key(
    event_id: str, market_id: str, specifier: str | None
) -> tuple[str, str, str]:
    """Identify one exact market, including a line such as goals over 2.5."""
    return (event_id, market_id, specifier or "")


class SquadDepthStatus(StrEnum):
    CURRENT_SEASON = "current_season"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Outcome:
    id: str
    name: str
    odds: Decimal
    active: bool = True
    odds_source_url: str | None = None
    odds_retrieved_at: datetime | None = None
    estimated_probability: Decimal | None = None
    probability_method: str | None = None
    probability_source_url: str | None = None
    probability_retrieved_at: datetime | None = None

    def __post_init__(self) -> None:
        if (self.odds_source_url is None) != (self.odds_retrieved_at is None):
            raise ValueError("Public odds require both a source URL and retrieval time.")
        if self.odds_retrieved_at is not None and (
            self.odds_retrieved_at.tzinfo is None
            or self.odds_retrieved_at.utcoffset() is None
        ):
            raise ValueError("Odds retrieval time must include a timezone.")
        if self.estimated_probability is not None:
            if not Decimal("0") <= self.estimated_probability <= Decimal("1"):
                raise ValueError("estimated_probability must be between 0 and 1.")
            if not self.probability_method or not self.probability_source_url:
                raise ValueError(
                    "An estimated probability requires its method and source URL."
                )
            if self.probability_retrieved_at is None:
                raise ValueError(
                    "An estimated probability requires a retrieval timestamp."
                )
        elif any(
            value is not None
            for value in (
                self.probability_method,
                self.probability_source_url,
                self.probability_retrieved_at,
            )
        ):
            raise ValueError(
                "Probability method, source, and time require an estimated_probability."
            )
        if self.probability_retrieved_at is not None and (
            self.probability_retrieved_at.tzinfo is None
            or self.probability_retrieved_at.utcoffset() is None
        ):
            raise ValueError("Probability retrieval time must include a timezone.")


@dataclass(frozen=True)
class Market:
    id: str
    name: str
    specifier: str | None
    outcomes: tuple[Outcome, ...]
    active: bool = True


_RESULT_MARKET_IDS = {
    "1x2",
    "match_result",
    "match_result_1x2",
    "result_1x2",
    "full_time_1x2",
    "ft_1x2",
    "1x2_full_time",
    "match_odds",
    "full_time_result",
    "fulltime_result",
    "result",
    "final_result",
    "match_winner",
    "winner",
    "winning_team",
    "moneyline",
    "money_line",
    "double_chance",
    "draw_no_bet",
    "asian_handicap",
    "handicap_match_result",
    "three_way_result",
    "three_way_handicap",
}
_RESULT_MARKET_PHRASES = (
    "match result",
    "final result",
    "match odds",
    "full time result",
    "full-time result",
    "first half result",
    "first-half result",
    "second half result",
    "second-half result",
    "half time result",
    "half-time result",
    "half time/full time",
    "half-time/full-time",
    "ht/ft",
    "match winner",
    "winner",
    "home win",
    "away win",
    "home team win",
    "away team win",
    "winning team",
    "win to nil",
    "to win the match",
    "team to win",
    "win either half",
    "win both halves",
    "double chance",
    "draw no bet",
    "asian handicap",
    "three-way handicap",
    "3-way result",
    "moneyline",
    "money line",
    "1x2",
)


def is_match_result_market(market: Market) -> bool:
    """Return whether a market asks which team wins, draws, or loses.

    Other families remain eligible, including totals, both-teams-to-score,
    team totals, corners, cards, player props, and other source-supported lines.
    """
    normalized_id = re.sub(r"[^a-z0-9]+", "_", market.id.casefold()).strip("_")
    if normalized_id in {"1x", "x2", "12"} or normalized_id.startswith(
        "double_chance_"
    ):
        return True
    searchable = f"{market.id} {market.name}".casefold()
    searchable = re.sub(r"[_/]+", " ", searchable)
    searchable = re.sub(r"\s+", " ", searchable).strip()

    if normalized_id in _RESULT_MARKET_IDS or normalized_id.startswith(
        ("match_winner_", "match_result_", "moneyline_", "handicap_result_")
    ):
        return True
    if any(phrase in searchable for phrase in _RESULT_MARKET_PHRASES):
        return True

    outcome_ids = {
        re.sub(r"[^a-z0-9]+", "_", outcome.id.casefold()).strip("_")
        for outcome in market.outcomes
    }
    outcome_names = {
        re.sub(r"\s+", " ", outcome.name.casefold().replace("/", " or ")).strip()
        for outcome in market.outcomes
    }
    double_chance_names = {
        "home or draw",
        "draw or home",
        "draw or away",
        "away or draw",
        "home or away",
        "away or home",
    }
    if outcome_ids & {"1x", "x2", "12"} or outcome_names & double_chance_names:
        return True
    has_draw = bool(outcome_ids & {"draw", "x", "tie"}) or bool(
        outcome_names & {"draw", "tie", "x"}
    )
    has_home = bool(
        outcome_ids & {"home", "home_win", "home_team", "hometeam", "1"}
    ) or bool(
        outcome_names & {"home", "home team", "home win", "home team win", "1"}
    )
    has_away = bool(
        outcome_ids & {"away", "away_win", "away_team", "awayteam", "2"}
    ) or bool(
        outcome_names & {"away", "away team", "away win", "away team win", "2"}
    )
    return has_home and has_draw and has_away


@dataclass(frozen=True)
class Fixture:
    id: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    markets: tuple[Market, ...]
    active: bool = True
    squad_depth_status: SquadDepthStatus = SquadDepthStatus.UNAVAILABLE
    squad_depth_season: str | None = None
    squad_depth_confidence: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.squad_depth_confidence < 0 or self.squad_depth_confidence > 1:
            raise ValueError("squad_depth_confidence must be between 0 and 1.")
        if self.squad_depth_status == SquadDepthStatus.CURRENT_SEASON and not (
            self.squad_depth_season and self.squad_depth_season.strip()
        ):
            raise ValueError(
                "Current-season squad depth requires an explicit season label."
            )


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
