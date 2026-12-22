from domain.models import ScoreResult

ENGINE_NAME = "rule_based_v1"


class DictOutput:
    """Implements OutputPort for the HTTP adapter (TD-015).

    Same content as JsonOutput, returned as a dict instead of a JSON string, plus the fields a
    UI needs to explain the score visually: each rule's `max_points` and `blocks_approval`.
    """

    def format(self, result: ScoreResult) -> dict:
        return {
            "merchant_id": result.merchant_id,
            "engine": ENGINE_NAME,
            "score": result.score,
            "decision": result.decision,
            "reason": None,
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
                    "explanation": r.explanation,
                }
                for r in result.rule_results
            ],
            "best_possible": sum(r.max_points for r in result.rule_results if r.applicable),
        }

    def format_not_assessed(self, merchant_id: str, reason: str) -> dict:
        return {
            "merchant_id": merchant_id,
            "engine": ENGINE_NAME,
            "score": None,
            "decision": "not_assessed",
            "reason": reason,
            "approval_blocked_by": [],
            "rules": [],
            "best_possible": 0,
        }
