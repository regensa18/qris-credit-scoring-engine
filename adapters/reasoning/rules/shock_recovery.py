from domain.models import Features, RuleResult
from adapters.reasoning import messages

RULE_NAME = "shock_recovery"

def evaluate(features: Features, params: dict) -> RuleResult:
    if features.shock_count == 0:
        return RuleResult(
            rule_name=RULE_NAME, passed=True, contribution=0,
            explanation=messages.shock_not_applicable(),
            merchant_explanation=messages.shock_not_applicable_merchant(),
            applicable=False, max_points=0,
        )

    max_shocks = params["max_excusable_shocks"]
    min_ratio = params["min_recovery_ratio"]
    ratio = features.shock_recovery_ratio

    too_many = features.shock_count > max_shocks
    low_recovery = ratio is not None and ratio < min_ratio
    passed = not (too_many or low_recovery)

    if passed:
        weight = params["weight_if_passed"]
        text = messages.shock_recovery_passed(features.shock_count, ratio)
        merchant = messages.shock_recovery_passed_merchant(features.shock_count, ratio)
    else:
        weight = params["weight_if_failed"]
        args = (features.shock_count, max_shocks, ratio, min_ratio, too_many, low_recovery)
        text = messages.shock_recovery_failed(*args)
        merchant = messages.shock_recovery_failed_merchant(*args)

    return RuleResult(
        rule_name=RULE_NAME, passed=passed, contribution=weight,
        explanation=text, merchant_explanation=merchant, max_points=params["weight_if_passed"],
    )
