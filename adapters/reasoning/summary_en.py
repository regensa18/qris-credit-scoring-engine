"""English version of `summary.py` (TD-022): same functions, same arguments, same cases."""
from adapters.reasoning.messages_en import stopped_date
from domain.models import RuleResult, ScoreHold

RULE_TITLES = {
    "revenue_stability": "steady daily sales",
    "trend_direction": "sales direction",
    "shock_recovery": "recovery after a temporary closure",
    "structural_irregularity_handling": "selling regularly",
    "recent_activity": "recent transactions",
}

MERCHANT_WEAK_POINTS = {
    "revenue_stability": "daily sales that go up and down sharply",
    "trend_direction": "falling sales",
    "shock_recovery": "sales that have not recovered since a temporary closure",
    "structural_irregularity_handling": "quite a few days without sales",
    "recent_activity": "no recent QRIS sales",
}

# The front end's English verdict words.
DECISION_LABELS = {
    "eligible": "Worth Considering",
    "manual_review": "Needs a Closer Look",
    "not_eligible": "Not Yet Eligible",
}

MERCHANT_CLOSING = "The final decision is still made by the bank."
MERCHANT_NOT_ASSESSED = ("Your transaction data cannot be assessed yet. "
                         "The loan officer will explain what is missing.")


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def build(score: int, decision: str, results: list[RuleResult], scale_max: int = 100) -> dict:
    applicable = [r for r in results if r.applicable]
    failed = [r.rule_name for r in applicable if not r.passed and not r.blocks_approval]
    blockers = [r.rule_name for r in applicable if r.blocks_approval]

    officer = f"Score {score} out of {scale_max}: {DECISION_LABELS.get(decision, decision)}."
    if failed:
        officer += " Not met: " + _join([RULE_TITLES.get(n, n) for n in failed]) + "."
    else:
        officer += " All scored checks are met."
    if blockers:
        officer += (" The business cannot be in the Eligible category yet because a required check is not met: "
                    + _join([RULE_TITLES.get(n, n) for n in blockers]) + ".")

    weak = [MERCHANT_WEAK_POINTS.get(n, n) for n in failed + blockers]
    opening = f"Your business scored {score} out of {scale_max}."
    if decision == "eligible":
        merchant = f"{opening} Your QRIS transactions show a healthy, regular business."
        if weak:
            merchant += f" There is still room to improve: {_join(weak)}."
    elif decision == "manual_review" and blockers and not failed:
        merchant = (f"{opening} Your earlier sales record is good, but we see {_join(weak)}, "
                    f"so the loan officer needs to check further.")
    elif decision == "manual_review":
        merchant = f"{opening} Your business is fairly healthy"
        merchant += (f", but some things need attention: {_join(weak)}." if weak else ".")
        merchant += " The loan officer will check further."
    else:
        merchant = f"{opening} Your QRIS transaction record is not strong enough yet"
        merchant += (f", mainly because of {_join(weak)}." if weak else ".")
        merchant += " See the tips in each section for ways to improve it."
    merchant += " " + MERCHANT_CLOSING

    return {"loan_officer": officer, "merchant": merchant}


def held(hold: ScoreHold, decision: str) -> dict:
    days, since = hold.days_without_sales, stopped_date(hold.since, hold.days_without_sales)
    return {
        "loan_officer": (f"Score on hold: no transactions for {days} days. There have been no sales since {since}. "
                         f"Category: {DECISION_LABELS.get(decision, decision)}."),
        "merchant": (f"Your business has no score yet because there have been no QRIS sales since {since}. "
                     f"The loan officer needs to confirm whether your business is still running. {MERCHANT_CLOSING}"),
    }


def not_assessed(reason: str, merchant_reason: str = "") -> dict:
    return {"loan_officer": reason, "merchant": merchant_reason or MERCHANT_NOT_ASSESSED}
