from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Decision = Literal["eligible", "manual_review", "not_eligible", "not_assessed"]


class Health(BaseModel):
    status: Literal["ok"]
    engine: str


class RuleConfig(BaseModel):
    name: str
    weight_if_passed: int | None
    weight_if_failed: int | None
    limits: dict[str, float | int]
    blocks_approval: bool   # True for rules that award no points and can only hold back approval


class ScoringConfig(BaseModel):
    scale_max: int
    eligible_threshold: int
    review_threshold: int


class RulesResponse(BaseModel):
    rules: list[RuleConfig]
    scoring: ScoringConfig


class Explanation(BaseModel):
    """The same finding in two points of view (TD-017). Fields ending in `_en` are in English,
    the others in Bahasa Indonesia (TD-022)."""
    loan_officer: str = Field(description="For the BPR loan officer: measured values and limits.")
    merchant: str = Field(description="For the merchant: plain words, no limits, a tip when a rule fails.")


class RuleOutcome(BaseModel):
    rule: str
    applicable: bool
    passed: bool
    points: int
    max_points: int
    blocks_approval: bool
    explanation: Explanation
    explanation_en: Explanation


class MonthlyRevenue(BaseModel):
    """Sales in one calendar month (TD-023)."""
    month: str = Field(description="YYYY-MM")
    revenue: float
    days_covered: int = Field(description="Days of this month between the first transaction and as_of.")
    days_in_month: int


class RevenueFacts(BaseModel):
    """Sales in rupiah, counted back from `as_of`; a "month" is 30 days (TD-020)."""
    period_days: int = Field(description="Days from the first transaction to as_of.")
    avg_month: float = Field(description="Average per 30 days over the whole period.")
    last_30_days: float = Field(description="Sales in the 30 days up to as_of.")
    avg_month_last_90_days: float = Field(description="Average per 30 days over the last 90 days.")
    avg_month_first_90_days: float = Field(description="Average per 30 days over the first 90 days.")
    change_first_to_last_90_days: float | None = Field(
        description="avg_month_last_90_days / avg_month_first_90_days - 1; null if the first 90 days had no sales.")
    monthly: list[MonthlyRevenue] = Field(
        description="Calendar months, oldest first. Months without sales are included as 0.")


class ScoreHold(BaseModel):
    """The business stopped selling, so it gets no score (TD-021)."""
    days_without_sales: int = Field(description="Days from the last sale to as_of.")
    since: date = Field(description="First day without sales.")


class AssessmentScoring(ScoringConfig):
    best_possible: int      # sum of max_points over applicable rules; the waterfall's scale


class SourceFile(BaseModel):
    """One uploaded file that the assessment is based on (TD-024)."""
    name: str
    transactions: int
    first_date: date
    last_date: date = Field(description="A file that ends well before the others can look like falling sales.")


class Assessment(BaseModel):
    merchant_id: str
    engine: str
    as_of: date
    score: int | None       # null when not assessed or when the score is held
    score_hold: ScoreHold | None
    decision: Decision
    reason: str | None
    reason_en: str | None
    summary: Explanation
    summary_en: Explanation
    approval_blocked_by: list[str]
    rules: list[RuleOutcome]
    scoring: AssessmentScoring
    revenue_facts: RevenueFacts | None   # null when not assessed
    sources: list[SourceFile]            # the files that could be read, in upload order


class ErrorResponse(BaseModel):
    detail: str
