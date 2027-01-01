from dataclasses import asdict

from adapters.reasoning import summary, summary_en
from domain.models import ScoreResult

ENGINE_NAME = "rule_based_v1"


class DictOutput:
    """Implements OutputPort for the HTTP adapter (TD-015).

    Same content as JsonOutput, returned as a dict instead of a JSON string, plus the fields a
    UI needs to explain the score visually: each rule's `max_points` and `blocks_approval`.
    Every explanation comes in two points of view, the loan officer's and the merchant's (TD-017),
    in Bahasa Indonesia and, in the `*_en` fields, in English (TD-022).
    """

    def __init__(self, scale_max: int = 100):
        self._scale_max = scale_max

    def _summary(self, language, result: ScoreResult) -> dict:
        """`language` is the summary module to use: `summary` or `summary_en`."""
        if result.score_hold:
            return language.held(result.score_hold, result.decision)
        return language.build(result.score, result.decision, result.rule_results, self._scale_max)

    def format(self, result: ScoreResult) -> dict:
        return {
            "merchant_id": result.merchant_id,
            "engine": ENGINE_NAME,
            "score": result.score,
            "decision": result.decision,
            "reason": None,
            "reason_en": None,
            "summary": self._summary(summary, result),
            "summary_en": self._summary(summary_en, result),
            "score_hold": asdict(result.score_hold) if result.score_hold else None,
            "approval_blocked_by": [
                r.rule_name for r in result.rule_results if r.blocks_approval and not r.passed
            ],
            "rules": [
                {
                    "rule": r.rule_name,
                    "applicable": r.applicable,
                    "passed": r.passed,
                    "points": r.contribution,
                    "max_points": r.max_points,
                    "blocks_approval": r.blocks_approval,
                    "explanation": {"loan_officer": r.explanation, "merchant": r.merchant_explanation},
                    "explanation_en": {"loan_officer": r.explanation_en,
                                       "merchant": r.merchant_explanation_en},
                }
                for r in result.rule_results
            ],
            "best_possible": sum(r.max_points for r in result.rule_results if r.applicable),
            "revenue_facts": asdict(result.revenue_facts) if result.revenue_facts else None,
        }

    def format_not_assessed(self, merchant_id: str, reason: str, merchant_reason: str = "",
                            reason_en: str = "", merchant_reason_en: str = "") -> dict:
        return {
            "merchant_id": merchant_id,
            "engine": ENGINE_NAME,
            "score": None,
            "decision": "not_assessed",
            "reason": reason,
            "reason_en": reason_en or reason,
            "summary": summary.not_assessed(reason, merchant_reason),
            "summary_en": summary_en.not_assessed(reason_en or reason, merchant_reason_en),
            "score_hold": None,
            "approval_blocked_by": [],
            "rules": [],
            "best_possible": 0,
            "revenue_facts": None,
        }
