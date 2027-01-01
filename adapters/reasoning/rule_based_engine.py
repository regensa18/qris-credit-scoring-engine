from dataclasses import replace
from datetime import date, timedelta

from domain.models import Features, MerchantProfile, RuleResult
from adapters.reasoning.rules import (
    revenue_stability, trend_direction, structural_irregularity, shock_recovery, recent_activity
)

REGISTRY = {
    module.RULE_NAME: module.evaluate
    for module in (revenue_stability, trend_direction, structural_irregularity, shock_recovery, recent_activity)
}

def sales_stopped_since(features: Features, max_days_without_sales: int) -> date | None:
    """First day without sales if the business looks closed, else None (TD-021).

    Closed = silent for longer than the limit AND longer than any earlier gap. The second part keeps
    a merchant that only sells at events from being called closed between two events.
    """
    days = features.days_since_last_transaction
    if features.last_transaction_date is None or days <= max_days_without_sales:
        return None
    if days <= features.longest_gap_before_silence:
        return None
    return features.last_transaction_date + timedelta(days=1)


class RuleBasedEngine:
    """Implements ReasoningPort: runs every rule that appears in the config."""

    def __init__(self, rules_config: dict):
        unknown = [name for name in rules_config if name not in REGISTRY]
        if unknown:
            raise ValueError(f"Aturan tidak dikenal di config: {unknown}")
        # Without the recent_activity rule nothing says how long a silence may last.
        self._max_silence = rules_config.get(recent_activity.RULE_NAME, {}).get("max_days_without_sales")
        self._rules = [(REGISTRY[name], params) for name, params in rules_config.items()]

    def evaluate(self, features: Features, profile: MerchantProfile) -> list[RuleResult]:
        if self._max_silence is not None:
            features = replace(features, sales_stopped_since=sales_stopped_since(features, self._max_silence))
        return [rule(features, params) for rule, params in self._rules]

    