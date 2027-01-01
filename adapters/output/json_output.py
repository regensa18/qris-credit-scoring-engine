import json
from dataclasses import asdict

from domain.models import ScoreResult

ENGINE_NAME = "rule_based_v1"

class JsonOutput:
    """Implements OutputPort. JSON with Bahasa Indonesia explanations."""

    def format(self, result: ScoreResult) -> str:
        payload = {
            "merchant_id": result.merchant_id,
            "engine": ENGINE_NAME,
            "score": result.score,
            "decision": result.decision,
            "score_hold": {
                "days_without_sales": result.score_hold.days_without_sales,
                "since": result.score_hold.since.isoformat(),
            } if result.score_hold else None,
            "approval_blocked_by": [
                r.rule_name for r in result.rule_results if r.blocks_approval and not r.passed
            ],
            "explanations": [
                {
                    "rule": r.rule_name,
                    "applicable": r.applicable,
                    "passed": r.passed,
                    "points": r.contribution,
                    "explanation": r.explanation,
                }
                for r in result.rule_results
            ],
            "revenue_facts": asdict(result.revenue_facts) if result.revenue_facts else None,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def format_not_assessed(self, merchant_id: str, reason: str, merchant_reason: str = "",
                            reason_en: str = "", merchant_reason_en: str = "") -> str:
        # The merchant and English reasons are for the HTTP response only (TD-017, TD-022).
        payload = {
            "merchant_id": merchant_id,
            "engine": ENGINE_NAME,
            "score": None,
            "decision": "not_assessed",
            "reason": reason,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)
