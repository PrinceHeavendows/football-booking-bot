"""Load normalized fixture and evidence data from a local JSON feed."""

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from .evidence import EvidenceProfile, EvidenceSource, IntegrityRisk
from .models import Fixture, Market, Outcome, SelectionRef, SquadDepthStatus
from .strategy import SelectionAssessment


def _datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"Datetime must include timezone: {value}")
    return parsed


def load_feed(path: str | Path) -> tuple[tuple[Fixture, ...], tuple[SelectionAssessment, ...]]:
    """Load fixtures and source-backed candidate assessments from JSON."""
    with Path(path).open("r", encoding="utf-8") as feed_file:
        payload: dict[str, Any] = json.load(feed_file)

    return parse_feed(payload)


def parse_feed(
    payload: dict[str, Any],
) -> tuple[tuple[Fixture, ...], tuple[SelectionAssessment, ...]]:
    """Normalize a decoded feed payload from a file or the research service."""

    fixtures: list[Fixture] = []
    for item in payload.get("fixtures", []):
        markets = tuple(
            Market(
                id=str(market["id"]),
                name=market["name"],
                specifier=market.get("specifier"),
                active=market.get("active", True),
                outcomes=tuple(
                    Outcome(
                        id=str(outcome["id"]),
                        name=outcome["name"],
                        odds=Decimal(str(outcome["odds"])),
                        active=outcome.get("active", True),
                        odds_source_url=outcome.get("odds_source_url"),
                        odds_retrieved_at=(
                            _datetime(outcome["odds_retrieved_at"])
                            if outcome.get("odds_retrieved_at")
                            else None
                        ),
                        estimated_probability=(
                            Decimal(str(outcome["estimated_probability"]))
                            if outcome.get("estimated_probability") is not None
                            else None
                        ),
                        probability_method=outcome.get("probability_method"),
                        probability_source_url=outcome.get(
                            "probability_source_url"
                        ),
                        probability_retrieved_at=(
                            _datetime(outcome["probability_retrieved_at"])
                            if outcome.get("probability_retrieved_at")
                            else None
                        ),
                    )
                    for outcome in market.get("outcomes", [])
                ),
            )
            for market in item.get("markets", [])
        )
        fixtures.append(
            Fixture(
                id=str(item["id"]),
                competition=item["competition"],
                home_team=item["home_team"],
                away_team=item["away_team"],
                starts_at=_datetime(item["starts_at"]),
                squad_depth_status=SquadDepthStatus(
                    item.get("squad_depth", {}).get("status", "unavailable")
                ),
                squad_depth_season=item.get("squad_depth", {}).get("season"),
                squad_depth_confidence=Decimal(
                    str(item.get("squad_depth", {}).get("confidence", 0))
                ),
                active=item.get("active", True),
                markets=markets,
            )
        )

    assessments: list[SelectionAssessment] = []
    for item in payload.get("assessments", []):
        selection = SelectionRef(
            event_id=str(item["event_id"]),
            market_id=str(item["market_id"]),
            outcome_id=str(item["outcome_id"]),
            specifier=item.get("specifier"),
        )
        evidence_item = item.get("evidence")
        evidence = None
        if evidence_item is not None:
            sources = tuple(
                EvidenceSource(
                    name=source["name"],
                    url=source["url"],
                    dimension=source["dimension"],
                    published_at=_datetime(source["published_at"]),
                    retrieved_at=_datetime(source["retrieved_at"]),
                    trust_level=int(source["trust_level"]),
                    summary=source["summary"],
                )
                for source in evidence_item.get("sources", [])
            )
            evidence = EvidenceProfile(
                squad_depth_and_role_fit=Decimal(
                    str(evidence_item["squad_depth_and_role_fit"])
                ),
                recent_performance=Decimal(str(evidence_item["recent_performance"])),
                coach_tactics_and_opponent_fit=Decimal(
                    str(evidence_item["coach_tactics_and_opponent_fit"])
                ),
                injuries_rest_and_context=Decimal(
                    str(evidence_item["injuries_rest_and_context"])
                ),
                verified_comments=Decimal(str(evidence_item["verified_comments"])),
                integrity_risk=IntegrityRisk(
                    evidence_item.get("integrity_risk", IntegrityRisk.CLEAR.value)
                ),
                sources=sources,
            )
        assessments.append(
            SelectionAssessment(
                selection=selection,
                evidence=evidence,
                rationale=item.get("rationale", ""),
            )
        )

    # A research feed may carry complete market-level probabilities directly
    # on outcomes and omit the old evidence assessment layer. Include those
    # source-backed outcomes automatically so the generator does not silently
    # produce an empty report just because the legacy assessments array is empty.
    assessed_keys = {
        (
            item.selection.event_id,
            item.selection.market_id,
            item.selection.outcome_id,
            item.selection.specifier,
        )
        for item in assessments
    }
    for fixture in fixtures:
        for market in fixture.markets:
            for outcome in market.outcomes:
                key = (fixture.id, market.id, outcome.id, market.specifier)
                if outcome.estimated_probability is None or key in assessed_keys:
                    continue
                assessments.append(
                    SelectionAssessment(
                        selection=SelectionRef(
                            event_id=fixture.id,
                            market_id=market.id,
                            outcome_id=outcome.id,
                            specifier=market.specifier,
                        ),
                        rationale="Source-backed market probability from the feed.",
                    )
                )
    return tuple(fixtures), tuple(assessments)
