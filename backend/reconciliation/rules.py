"""Configurable matching rules for the reconciliation engine."""

from decimal import Decimal
from dataclasses import dataclass, field


@dataclass
class MatchingConfig:
    """Configuration for the matching algorithm thresholds."""
    max_time_diff_hours: int = 72
    max_amount_diff_pct: float = 5.0
    max_amount_diff_absolute: Decimal = Decimal("500")  # IDR
    min_composite_score: float = 70.0
    fuzzy_id_max_distance: int = 3
    auto_match_on_arn: bool = True

    # Suspicious thresholds
    suspicious_amount_diff_pct: float = 2.0
    suspicious_time_diff_hours: int = 72

    # Scoring weights
    weight_amount: float = 40.0
    weight_time: float = 25.0
    weight_merchant: float = 15.0
    weight_payment_method: float = 10.0
    weight_currency: float = 5.0
    weight_id_similarity: float = 5.0

    def to_dict(self) -> dict:
        return {
            "max_time_diff_hours": self.max_time_diff_hours,
            "max_amount_diff_pct": self.max_amount_diff_pct,
            "max_amount_diff_absolute": str(self.max_amount_diff_absolute),
            "min_composite_score": self.min_composite_score,
            "fuzzy_id_max_distance": self.fuzzy_id_max_distance,
            "auto_match_on_arn": self.auto_match_on_arn,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MatchingConfig":
        return cls(
            max_time_diff_hours=data.get("max_time_diff_hours", 72),
            max_amount_diff_pct=data.get("max_amount_diff_pct", 5.0),
            max_amount_diff_absolute=Decimal(data.get("max_amount_diff_absolute", "500")),
            min_composite_score=data.get("min_composite_score", 70.0),
            fuzzy_id_max_distance=data.get("fuzzy_id_max_distance", 3),
            auto_match_on_arn=data.get("auto_match_on_arn", True),
        )
