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
    """The same finding in two points of view, both in Bahasa Indonesia (TD-017)."""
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


class AssessmentScoring(ScoringConfig):
    best_possible: int      # sum of max_points over applicable rules; the waterfall's scale


class Assessment(BaseModel):
    merchant_id: str
    engine: str
    as_of: date
    score: int | None
    decision: Decision
    reason: str | None
    summary: Explanation
    approval_blocked_by: list[str]
    rules: list[RuleOutcome]
    scoring: AssessmentScoring


class ErrorResponse(BaseModel):
    detail: str
