import datetime

from domain.errors import InvalidInputError
from domain.models import ScoreHold, ScoreResult
from domain.scoring import compute_score, decide

def assess_merchant(source, *, input_port, validator, extractor, engine, 
                    output, scoring_cfg, as_of: datetime.date | None = None):
    try:
        transactions, profile = input_port.parse(source)
    except InvalidInputError as e:
        return output.format_not_assessed("UNKNOWN", str(e), reason_en=e.reason_en)

    validation = validator.validate(transactions)
    if not validation.passed:
        return output.format_not_assessed(profile.merchant_id, validation.reason,
                                          validation.merchant_reason, validation.reason_en,
                                          validation.merchant_reason_en)

    features = extractor.extract(transactions, as_of)
    results = engine.evaluate(features, profile)

    if any(r.withholds_score for r in results):
        # The business stopped selling: a score would describe a shop that no longer trades (TD-021).
        score, decision = None, "manual_review"
        hold = ScoreHold(days_without_sales=features.days_since_last_transaction,
                         since=features.last_transaction_date + datetime.timedelta(days=1))
    else:
        score = compute_score(results, scoring_cfg["scale_max"])
        decision = decide(score, scoring_cfg["eligible_threshold"], scoring_cfg["review_threshold"], results)
        hold = None

    return output.format(ScoreResult(
        merchant_id=profile.merchant_id, score=score,
        decision=decision, rule_results=results, revenue_facts=features.revenue_facts,
        score_hold=hold,
    ))
