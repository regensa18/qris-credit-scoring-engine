import pytest
from dataclasses import replace
from datetime import date

from domain.models import Features
from adapters.reasoning.rule_based_engine import sales_stopped_since
from adapters.reasoning.rules import revenue_stability, trend_direction, shock_recovery, structural_irregularity, recent_activity

PARAMS = {"weight_if_passed": 20, "weight_if_failed": -20, "max_residual_cv": 0.30}
TREND_PARAMS = {"weight_if_passed": 15, "weight_if_failed": -15, "min_monthly_change": -0.05}
SHOCK_PARAMS = {"weight_if_passed": 10, "weight_if_failed": -10,
                "min_recovery_ratio": 0.8, "max_excusable_shocks": 2}
IRR_PARAMS = {"weight_if_passed": 15, "weight_if_failed": -15,
              "max_unexplained_gap_share": 0.10, "max_unexplained_longest_gap_days": 7}
RECENT = {"max_days_without_sales": 14}

def _features(**overrides):
    base = Features(
        total_transactions=500, active_days=180, total_days_span=190,
        revenue_cv=0.2, revenue_cv_residual=0.10, trend_slope_daily=0.0,
        gap_days_total=0, longest_gap_days=0, weekly_pattern_strength=0.1,
        shock_like_drop_detected=False, daily_revenue={},
    )
    return replace(base, **overrides)

def test_stable_merchant_passes():
    r = revenue_stability.evaluate(_features(revenue_cv_residual=0.10), PARAMS)
    assert r.passed and r.contribution == 20 and r.max_points == 20

def test_unstable_merchant_fails():
    r = revenue_stability.evaluate(_features(revenue_cv_residual=0.45), PARAMS)
    assert not r.passed and r.contribution == -20 and r.max_points == 20

def test_exactly_at_limit_passes():
    assert revenue_stability.evaluate(_features(revenue_cv_residual=0.30), PARAMS).passed

def test_explanation_is_indonesian_and_has_numbers():
    r = revenue_stability.evaluate(_features(revenue_cv_residual=0.45), PARAMS)
    assert "45%" in r.explanation and "30%" in r.explanation

def test_flat_trend_passes():
    r = trend_direction.evaluate(_features(trend_slope_daily=0.0), TREND_PARAMS)
    assert r.passed and r.contribution == 15

def test_growth_passes_without_bonus():
    r = trend_direction.evaluate(_features(trend_slope_daily=0.004), TREND_PARAMS)
    assert r.passed and r.contribution == 15      # same points as flat

def test_steep_decline_fails():
    r = trend_direction.evaluate(_features(trend_slope_daily=-0.003), TREND_PARAMS)   # -9% per month
    assert not r.passed and r.contribution == -15 and r.max_points == 15

def test_trend_explanation_has_numbers():
    r = trend_direction.evaluate(_features(trend_slope_daily=-0.003), TREND_PARAMS)
    assert "-9.0%" in r.explanation and "5%" in r.explanation

def test_no_shock_is_not_applicable():
    r = shock_recovery.evaluate(_features(shock_count=0), SHOCK_PARAMS)
    assert not r.applicable and r.contribution == 0 and r.max_points == 0

def test_full_recovery_passes():
    r = shock_recovery.evaluate(_features(shock_count=1, shock_recovery_ratio=1.0), SHOCK_PARAMS)
    assert r.applicable and r.passed and r.contribution == 10

def test_partial_recovery_fails():
    r = shock_recovery.evaluate(_features(shock_count=1, shock_recovery_ratio=0.6), SHOCK_PARAMS)
    assert not r.passed and r.contribution == -10 and "60%" in r.explanation

def test_two_shocks_allowed_three_not():
    ok = shock_recovery.evaluate(_features(shock_count=2, shock_recovery_ratio=1.0), SHOCK_PARAMS)
    bad = shock_recovery.evaluate(_features(shock_count=3, shock_recovery_ratio=1.0), SHOCK_PARAMS)
    assert ok.passed and not bad.passed

def test_ratio_exactly_at_minimum_passes():
    assert shock_recovery.evaluate(_features(shock_count=1, shock_recovery_ratio=0.8), SHOCK_PARAMS).passed

# def test_both_reasons_penalised_once():
#     r = shock_recovery.evaluate(_features(shock_count=3, shock_recovery_ratio=0.5), SHOCK_PARAMS)
#     assert r.contribution == -10 and "3 kali" in r.explanation and "50%" in r.explanation

def test_continuous_merchant_passes():
    r = structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=15, longest_unexplained_gap=3), IRR_PARAMS)
    assert r.passed and r.contribution == 15                     # 8%

def test_too_many_gap_days_fails():
    r = structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=45, longest_unexplained_gap=4), IRR_PARAMS)
    assert not r.passed and "25%" in r.explanation               # 45/180

def test_long_dead_stretch_fails():
    r = structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=10, longest_unexplained_gap=9), IRR_PARAMS)
    assert not r.passed and "9 hari" in r.explanation

def test_both_reasons_penalised_once():
    r = structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=60, longest_unexplained_gap=12), IRR_PARAMS)
    assert r.contribution == -15

def test_recent_activity_ok():
    r = recent_activity.evaluate(_features(days_since_last_transaction=3), RECENT)
    assert r.passed and not r.blocks_approval

def test_long_silence_blocks_approval():
    r = recent_activity.evaluate(_features(days_since_last_transaction=60), RECENT)
    assert not r.passed and r.blocks_approval and r.contribution == 0 and "60 hari" in r.explanation

# --- Merchant point of view (TD-017) ---------------------------------------------------------

JARGON = ("CV", "residual", "RRN", "batas", "fluktuasi", "kontinuitas")

MERCHANT_CASES = {
    "stable": lambda: revenue_stability.evaluate(_features(revenue_cv_residual=0.10), PARAMS),
    "unstable": lambda: revenue_stability.evaluate(_features(revenue_cv_residual=0.45), PARAMS),
    "growing": lambda: trend_direction.evaluate(_features(trend_slope_daily=0.004), TREND_PARAMS),
    "flat": lambda: trend_direction.evaluate(_features(trend_slope_daily=0.0), TREND_PARAMS),
    "declining": lambda: trend_direction.evaluate(_features(trend_slope_daily=-0.003), TREND_PARAMS),
    "no_shock": lambda: shock_recovery.evaluate(_features(shock_count=0), SHOCK_PARAMS),
    "recovered": lambda: shock_recovery.evaluate(_features(shock_count=1, shock_recovery_ratio=1.0), SHOCK_PARAMS),
    "not_recovered": lambda: shock_recovery.evaluate(_features(shock_count=3, shock_recovery_ratio=0.5), SHOCK_PARAMS),
    "continuous": lambda: structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=15, longest_unexplained_gap=3), IRR_PARAMS),
    "gappy": lambda: structural_irregularity.evaluate(
        _features(total_days_span=180, unexplained_gap_days=60, longest_unexplained_gap=12), IRR_PARAMS),
    "active": lambda: recent_activity.evaluate(_features(days_since_last_transaction=3), RECENT),
    "silent": lambda: recent_activity.evaluate(_features(days_since_last_transaction=60), RECENT),
}


@pytest.mark.parametrize("case", MERCHANT_CASES)
def test_every_rule_has_a_plain_merchant_explanation(case):
    r = MERCHANT_CASES[case]()
    assert r.merchant_explanation and r.merchant_explanation != r.explanation
    assert not any(word in r.merchant_explanation for word in JARGON)

@pytest.mark.parametrize("case", [c for c in MERCHANT_CASES if c not in ("no_shock",)])
def test_failed_rules_give_a_tip_and_passed_rules_do_not(case):
    r = MERCHANT_CASES[case]()
    assert ("Tips:" in r.merchant_explanation) == (not r.passed)

def test_merchant_numbers_are_everyday():
    assert "9%" in MERCHANT_CASES["declining"]().merchant_explanation
    assert "12 hari" in MERCHANT_CASES["gappy"]().merchant_explanation
    assert "60 hari" in MERCHANT_CASES["silent"]().merchant_explanation

# --- TD-021: sales stopped ---------------------------------------------------------------------

LAST_SALE = date(2025, 10, 10)
STOPPED = dict(sales_stopped_since=date(2025, 10, 11), days_since_last_transaction=82)

@pytest.mark.parametrize("silent, earlier_gap, stopped", [
    (14, 0, False), (15, 0, True), (38, 139, False), (38, 38, False), (39, 38, True),
])
def test_stopped_means_over_the_limit_and_longer_than_any_earlier_gap(silent, earlier_gap, stopped):
    f = _features(last_transaction_date=LAST_SALE, days_since_last_transaction=silent,
                  longest_gap_before_silence=earlier_gap)
    assert sales_stopped_since(f, 14) == (date(2025, 10, 11) if stopped else None)

def test_stopped_business_is_not_judged_on_an_earlier_recovery():
    r = shock_recovery.evaluate(_features(shock_count=1, shock_recovery_ratio=1.0, **STOPPED), SHOCK_PARAMS)
    assert not r.applicable and r.contribution == 0

def test_weekly_closing_days_do_not_hide_the_silence():
    f = _features(unexplained_gap_days=10, longest_unexplained_gap=4)
    assert structural_irregularity.evaluate(f, IRR_PARAMS).passed
    r = structural_irregularity.evaluate(replace(f, **STOPPED), IRR_PARAMS)
    assert not r.passed and "82 hari" in r.explanation

@pytest.mark.parametrize("rule, params", [(trend_direction, TREND_PARAMS), (shock_recovery, SHOCK_PARAMS)])
def test_stopped_texts_have_a_plain_merchant_version(rule, params):
    r = rule.evaluate(_features(**STOPPED), params)
    assert "Anda" in r.merchant_explanation and r.merchant_explanation != r.explanation
    assert not any(word in r.merchant_explanation for word in JARGON)


@pytest.mark.parametrize("monthly_change", [0.0, -0.0004, 0.0004])
def test_a_flat_trend_is_not_written_as_minus_zero(monthly_change):
    from adapters.reasoning import messages, messages_en
    for language in (messages, messages_en):
        text = language.trend_direction(True, monthly_change, -0.05)
        assert "-0" not in text and "+0" not in text and "1%" in text
