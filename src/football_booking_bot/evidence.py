"""Score the support and integrity of a proposed selection."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum


EVIDENCE_WEIGHTS = {
    "squad_depth_and_role_fit": Decimal("0.30"),
    "recent_performance": Decimal("0.25"),
    "coach_tactics_and_opponent_fit": Decimal("0.20"),
    "injuries_rest_and_context": Decimal("0.15"),
    "verified_comments": Decimal("0.10"),
}
PREFERRED_EVIDENCE_SCORE = Decimal("70")
MINIMUM_EVIDENCE_SCORE = Decimal("50")
COMMENT_LOOKBACK_DAYS = 30


class IntegrityRisk(StrEnum):
    CLEAR = "clear"
    UNVERIFIED_COMMENT = "unverified_comment"
    CREDIBLE_REPORT = "credible_report"
    OFFICIAL_INVESTIGATION = "official_investigation"
    OFFICIAL_FINDING = "official_finding"


@dataclass(frozen=True)
class EvidenceSource:
    name: str
    url: str
    dimension: str
    published_at: datetime
    retrieved_at: datetime
    trust_level: int
    summary: str

    def __post_init__(self) -> None:
        for label, value in (
            ("published_at", self.published_at),
            ("retrieved_at", self.retrieved_at),
        ):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{label} must include a timezone.")
        if self.published_at > self.retrieved_at:
            raise ValueError("published_at cannot be later than retrieved_at.")
        if self.trust_level < 1 or self.trust_level > 5:
            raise ValueError("trust_level must be between 1 and 5.")
        if self.dimension not in {*EVIDENCE_WEIGHTS, "integrity_risk"}:
            raise ValueError(f"Unknown evidence dimension: {self.dimension}")


@dataclass(frozen=True)
class EvidenceProfile:
    squad_depth_and_role_fit: Decimal
    recent_performance: Decimal
    coach_tactics_and_opponent_fit: Decimal
    injuries_rest_and_context: Decimal
    verified_comments: Decimal
    integrity_risk: IntegrityRisk = IntegrityRisk.CLEAR
    sources: tuple[EvidenceSource, ...] = ()

    def __post_init__(self) -> None:
        for category in EVIDENCE_WEIGHTS:
            score = getattr(self, category)
            if score < 0 or score > 100:
                raise ValueError(f"{category} must be between 0 and 100.")
        sources_by_dimension = {
            category: [source for source in self.sources if source.dimension == category]
            for category in EVIDENCE_WEIGHTS
        }
        for category, sources in sources_by_dimension.items():
            if getattr(self, category) > 0 and not sources:
                raise ValueError(f"A source is required for scored evidence: {category}")
        comment_sources = sources_by_dimension["verified_comments"]
        if self.verified_comments > 0:
            now = datetime.now(timezone.utc)
            for source in comment_sources:
                age_seconds = (
                    now - source.published_at.astimezone(timezone.utc)
                ).total_seconds()
                if age_seconds < 0 or age_seconds > COMMENT_LOOKBACK_DAYS * 86400:
                    raise ValueError("Comment evidence is outside the 30-day window.")
                if source.trust_level < 4:
                    raise ValueError(
                        "Verified comment evidence needs a trust level of at least 4."
                    )

    @property
    def support_score(self) -> Decimal:
        return self.support_score_for(Decimal("1"))

    def support_score_for(self, squad_depth_confidence: Decimal) -> Decimal:
        score = sum(
            getattr(self, category)
            * weight
            * (
                squad_depth_confidence
                if category == "squad_depth_and_role_fit"
                else 1
            )
            for category, weight in EVIDENCE_WEIGHTS.items()
        )
        return score.quantize(Decimal("0.1"))

    def support_tier_for(self, squad_depth_confidence: Decimal) -> str:
        """Label the preferred evidence band or the permitted fallback band."""
        score = self.support_score_for(squad_depth_confidence)
        if score >= PREFERRED_EVIDENCE_SCORE:
            return "preferred"
        if score >= MINIMUM_EVIDENCE_SCORE:
            return "fallback"
        return "below_threshold"

    @property
    def qualifies(self) -> bool:
        return self.qualifies_for(Decimal("1"))

    def qualifies_for(self, squad_depth_confidence: Decimal) -> bool:
        if self.integrity_risk in {
            IntegrityRisk.CREDIBLE_REPORT,
            IntegrityRisk.OFFICIAL_INVESTIGATION,
            IntegrityRisk.OFFICIAL_FINDING,
        }:
            return False
        return self.support_tier_for(squad_depth_confidence) != "below_threshold"
