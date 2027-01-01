from dataclasses import dataclass, field
from datetime import date

@dataclass
class Transaction:
    merchant_id: str
    transaction_date: date
    amount: float
    type: str
    rrn: str
    mcc: str=""
    business_type: str=""
    merchant_business_scale: str=""

@dataclass
class MerchantProfile:
    merchant_id: str
    years_operated: float
    location: str

@dataclass
class ValidationResult:
    passed: bool
    reason: str=""
    merchant_reason: str=""   # the same reason in plain words for the merchant (TD-017)
    reason_en: str=""         # both in English (TD-022)
    merchant_reason_en: str=""

@dataclass
class SourceFile:
    """One uploaded export, e.g. from one payment app (TD-024)."""
    name: str
    transactions: int
    first_date: date
    last_date: date

@dataclass
class MonthlyRevenue:
    """Sales in one calendar month (TD-023). The first and last month may be partly covered."""
    month: str                       # YYYY-MM
    revenue: float
    days_covered: int                # days of this month inside the assessment window
    days_in_month: int

@dataclass
class RevenueFacts:
    """Sales in rupiah over the assessment window, which ends at the assessment date (TD-020).

    A "month" is 30 days counted back from the assessment date, so the recent figures include
    any days without sales at the end. The 90-day figures are averages per 30 days.
    """
    period_days: int
    avg_month: float                 # whole period, per 30 days
    last_30_days: float
    avg_month_last_90_days: float
    avg_month_first_90_days: float
    change_first_to_last_90_days: float | None   # last / first - 1; None if the first 90 days had no sales
    monthly: list[MonthlyRevenue] = field(default_factory=list)   # calendar months, oldest first, zero months included

@dataclass
class Features:
    total_transactions: int
    active_days: int
    total_days_span: int
    revenue_cv: float
    trend_slope_daily: float
    weekly_pattern_strength: float
    gap_days_total: int
    longest_gap_days: int
    shock_like_drop_detected: bool
    revenue_cv_residual: float
    daily_revenue: dict[str, float] = field(default_factory=dict)
    shock_count: int = 0
    shock_days_total: int = 0
    shock_recovery_ratio: float | None = None   # None = no shock
    gap_days_outside_shocks: int = 0
    longest_gap_outside_shocks: int = 0
    unexplained_gap_days: int = 0
    longest_unexplained_gap: int = 0
    regular_closed_weekdays: list[int] = field(default_factory=list)
    days_since_last_transaction: int = 0
    revenue_facts: RevenueFacts | None = None
    last_transaction_date: date | None = None
    longest_gap_before_silence: int = 0         # longest gap between two sales, without the silence at the end
    sales_stopped_since: date | None = None     # set by the reasoning engine (TD-021); None = still trading

@dataclass
class RuleResult:
    rule_name: str
    passed: bool
    contribution: int
    explanation: str
    applicable: bool = True    # False = rule doesn't apply to this merchant (e.g. no shock)
    max_points: int = 0        # best case for this rule; 0 when not applicable
    blocks_approval: bool = False
    merchant_explanation: str = ""   # `explanation` in plain words for the merchant (TD-017)
    explanation_en: str = ""         # both in English (TD-022)
    merchant_explanation_en: str = ""
    withholds_score: bool = False    # True = no score may be given at all (TD-021)

@dataclass
class ScoreHold:
    """Why an assessed merchant gets no score: the business stopped selling (TD-021)."""
    days_without_sales: int
    since: date                      # first day without sales

@dataclass
class ScoreResult:
    merchant_id: str
    score: int | None                # None = held, see score_hold
    decision: str
    rule_results: list[RuleResult] = field(default_factory=list)
    revenue_facts: RevenueFacts | None = None
    score_hold: ScoreHold | None = None
