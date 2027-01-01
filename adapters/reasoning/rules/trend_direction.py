from domain.models import Features, RuleResult
from adapters.reasoning.texts import texts

RULE_NAME = "trend_direction"
DAYS_PER_MONTH = 30

def evaluate(features: Features, params: dict) -> RuleResult:
    if features.sales_stopped_since is not None:
        # The slope only sees days with sales, so it would call a closed shop "stable" (TD-021).
        args = (features.sales_stopped_since, features.days_since_last_transaction)
        return RuleResult(
            rule_name=RULE_NAME, passed=True, contribution=0,
            **texts("trend_stopped", *args),
            applicable=False, max_points=0,
        )

    monthly_change = features.trend_slope_daily * DAYS_PER_MONTH
    limit = params["min_monthly_change"]
    passed = monthly_change >= limit
    weight = params["weight_if_passed"] if passed else params["weight_if_failed"]
    return RuleResult(
        rule_name=RULE_NAME,
        passed=passed,
        contribution=weight,
        **texts("trend_direction", passed, monthly_change, limit),
        max_points=params["weight_if_passed"],
    )
