"""Serialize generated slips for the CLI and Codex research workflow."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from .evidence import EvidenceProfile
from .models import BetSlip, Fixture, Market, Outcome, SlipLeg, SquadDepthStatus


def evidence_json(evidence: EvidenceProfile, squad_depth_confidence: Decimal) -> dict[str, Any]:
    support_score = evidence.support_score_for(squad_depth_confidence)
    return {
        "support_score": str(support_score),
        "support_tier": evidence.support_tier_for(squad_depth_confidence),
        "integrity_risk": evidence.integrity_risk.value,
        "components": {
            "squad_depth_and_role_fit": str(evidence.squad_depth_and_role_fit),
            "recent_performance": str(evidence.recent_performance),
            "coach_tactics_and_opponent_fit": str(
                evidence.coach_tactics_and_opponent_fit
            ),
            "injuries_rest_and_context": str(evidence.injuries_rest_and_context),
            "verified_comments": str(evidence.verified_comments),
        },
        "sources": [
            {
                "name": source.name,
                "url": source.url,
                "dimension": source.dimension,
                "published_at": source.published_at.isoformat(),
                "retrieved_at": source.retrieved_at.isoformat(),
                "trust_level": source.trust_level,
                "summary": source.summary,
            }
            for source in evidence.sources
        ],
    }


def report_slip(slip: BetSlip, slip_id: str, assessment_by_key: dict) -> dict[str, Any]:
    legs = []
    naive_joint_probability = Decimal("1")
    for leg in slip.legs:
        key = (leg.fixture.id, leg.market.id, leg.outcome.id, leg.market.specifier)
        assessment = assessment_by_key.get(key)
        evidence = assessment.evidence if assessment else None
        if leg.outcome.estimated_probability is not None:
            naive_joint_probability *= leg.outcome.estimated_probability
        legs.append(
            {
                "event_id": leg.fixture.id,
                "competition": leg.fixture.competition,
                "home_team": leg.fixture.home_team,
                "away_team": leg.fixture.away_team,
                "kickoff_at": leg.fixture.starts_at.isoformat(),
                "squad_depth": {
                    "status": leg.fixture.squad_depth_status.value,
                    "season": leg.fixture.squad_depth_season,
                    "confidence": str(leg.fixture.squad_depth_confidence),
                },
                "market_id": leg.market.id,
                "market": leg.market.name,
                "specifier": leg.market.specifier,
                "outcome_id": leg.outcome.id,
                "outcome": leg.outcome.name,
                "estimated_probability": (
                    str(leg.outcome.estimated_probability)
                    if leg.outcome.estimated_probability is not None
                    else None
                ),
                "estimated_probability_percent": (
                    str(
                        (leg.outcome.estimated_probability * 100).quantize(
                            Decimal("0.1")
                        )
                    )
                    if leg.outcome.estimated_probability is not None
                    else None
                ),
                "probability_method": leg.outcome.probability_method,
                "probability_source_url": leg.outcome.probability_source_url,
                "probability_retrieved_at": (
                    leg.outcome.probability_retrieved_at.isoformat()
                    if leg.outcome.probability_retrieved_at
                    else None
                ),
                "reference_odds": str(leg.outcome.odds),
                "reference_price_implied_probability_percent": str(
                    (Decimal("1") / leg.outcome.odds * 100).quantize(Decimal("0.1"))
                ),
                "odds_source_url": leg.outcome.odds_source_url,
                "odds_retrieved_at": (
                    leg.outcome.odds_retrieved_at.isoformat()
                    if leg.outcome.odds_retrieved_at
                    else None
                ),
                "evidence": (
                    evidence_json(evidence, leg.fixture.squad_depth_confidence)
                    if evidence
                    else None
                ),
                "rationale": assessment.rationale if assessment else "",
            }
        )
    return {
        "slip_id": slip_id,
        "combined_reference_odds": str(slip.combined_odds),
        "naive_independent_hit_probability_percent": str(
            (naive_joint_probability * 100).quantize(Decimal("0.001"))
        ),
        "legs": legs,
    }


def slip_from_report(slip_data: dict[str, Any]) -> BetSlip:
    """Rebuild the immutable slip object needed for persistent deduplication."""
    legs = []
    for item in slip_data["legs"]:
        squad_depth = item.get("squad_depth", {})
        fixture = Fixture(
            id=item["event_id"],
            competition=item["competition"],
            home_team=item["home_team"],
            away_team=item["away_team"],
            starts_at=datetime.fromisoformat(item["kickoff_at"]),
            markets=(),
            squad_depth_status=SquadDepthStatus(
                squad_depth.get("status", "unavailable")
            ),
            squad_depth_season=squad_depth.get("season"),
            squad_depth_confidence=Decimal(
                squad_depth.get("confidence", "0")
            ),
        )
        market = Market(
            id=item["market_id"],
            name=item["market"],
            specifier=item.get("specifier"),
            outcomes=(),
        )
        outcome = Outcome(
            id=item["outcome_id"],
            name=item["outcome"],
            odds=Decimal(item["reference_odds"]),
            odds_source_url=item.get("odds_source_url"),
            odds_retrieved_at=(
                datetime.fromisoformat(item["odds_retrieved_at"])
                if item.get("odds_retrieved_at")
                else None
            ),
            estimated_probability=(
                Decimal(item["estimated_probability"])
                if item.get("estimated_probability") is not None
                else None
            ),
            probability_method=item.get("probability_method"),
            probability_source_url=item.get("probability_source_url"),
            probability_retrieved_at=(
                datetime.fromisoformat(item["probability_retrieved_at"])
                if item.get("probability_retrieved_at")
                else None
            ),
        )
        legs.append(SlipLeg(fixture, market, outcome))
    return BetSlip(
        legs=tuple(legs),
        combined_odds=Decimal(slip_data["combined_reference_odds"]),
    )
