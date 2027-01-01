import json, datetime
from main import build_pipeline
from domain.assess import assess_merchant

START_DATE = datetime.date(2025, 1, 1)     # the start_date you passed to the generator
DAYS = 365                                  # the days you passed to the generator
AS_OF = START_DATE + datetime.timedelta(days=DAYS - 1)    # last day of the generated period

FIXTURES = "tests/fixtures/"
STEADY = FIXTURES + "SYN-steady-warung_sembako-UMI-1.csv"
SHOCK_FULL_RECOVERY = FIXTURES + "SYN-steady-warung_sembako_18_days_shock.csv"    # 18-day shock, full recovery
SEASONAL_OK = FIXTURES + "SYN-growing-coffee_shop-UME-3.csv"     # full year, no closure
ENDED = FIXTURES + "SYN-seasonal-fried_chicken_5_days_shock.csv"           # stops on 2025-10-10
TOO_SHORT = FIXTURES + "fixture_short.csv"
DECLINING = FIXTURES + "SYN-declining-photocopy_shop-UMI-4.csv"
EVENT_BASED = FIXTURES + "SYN-event_based-bazaar_vendor-UMI-7.csv"
VOLATILE = FIXTURES + "SYN-volatile-fried_chicken_stall-UKE-5.csv"
GROWING = FIXTURES + "SYN-growing-coffee_shop-UME-3.csv"
PARTIAL_SHOCK = FIXTURES + "SYN-steady-coffee_shop_7_day_shock.csv"

def run(path, as_of=None):
    return json.loads(assess_merchant(path, as_of=as_of, **build_pipeline()))

def rule(out, name):
    return next(e for e in out["explanations"] if e["rule"] == name)

def test_steady_merchant_is_scored_with_explanations():
    out = run(STEADY)                                   # as_of=None -> last transaction date
    assert out["decision"] == "eligible"
    assert 0 <= out["score"] <= 100
    assert out["approval_blocked_by"] == []
    assert all(e["explanation"] for e in out["explanations"])
    assert not rule(out, "shock_recovery")["applicable"]


def test_seasonal_full_year_merchant_is_eligible():
    out = run(SEASONAL_OK, as_of=AS_OF)                 # file ends on AS_OF, so 0 days silent
    assert out["decision"] == "eligible"
    assert out["approval_blocked_by"] == []

def test_shocked_merchant_with_full_recovery_matches_steady_decision():
    steady = run(STEADY)
    shocked = run(SHOCK_FULL_RECOVERY)
    assert rule(shocked, "shock_recovery")["applicable"]
    assert rule(shocked, "shock_recovery")["passed"]
    assert shocked["decision"] == steady["decision"]

def test_ended_business_is_not_auto_approved_when_as_of_is_given():
    out = run(ENDED, as_of=AS_OF)
    assert "recent_activity" in out["approval_blocked_by"]
    assert out["decision"] in ("manual_review", "not_eligible")
    assert not rule(out, "recent_activity")["passed"]
    assert "82 hari" in rule(out, "recent_activity")["explanation"]    # 2025-10-10 -> 2025-12-31


def test_same_ended_business_is_not_blocked_without_as_of():
    out = run(ENDED)                                    # as_of=None -> 0 days silent
    assert out["approval_blocked_by"] == []
    assert rule(out, "recent_activity")["passed"]


def test_as_of_before_last_transaction_does_not_crash():
    out = run(STEADY, as_of=datetime.date(2000, 1, 1))  # nonsense date: treated as 0 days silent
    assert out["decision"] != "not_assessed"

def test_too_short_history_is_not_assessed():
    out = run(TOO_SHORT)
    assert out["decision"] == "not_assessed"
    assert out["score"] is None
    assert out["reason"]

def test_volatile_merchant_fails_stability_and_is_not_auto_approved():
    out = run(VOLATILE)
    assert not rule(out, "revenue_stability")["passed"]
    assert out["decision"] != "eligible"


def test_declining_merchant_fails_trend_and_is_not_auto_approved():
    out = run(DECLINING)
    assert not rule(out, "trend_direction")["passed"]
    assert out["decision"] != "eligible"


def test_event_based_merchant_fails_gap_rule_and_is_not_auto_approved():
    out = run(EVENT_BASED)
    assert out["decision"] != "not_assessed"        # it should be scored, not rejected by the validator
    assert not rule(out, "structural_irregularity_handling")["passed"]
    assert out["decision"] != "eligible"

def test_growing_merchant_is_eligible_without_extra_credit():
    out = run(GROWING)
    assert out["decision"] == "eligible"
    assert rule(out, "trend_direction")["points"] == rule(out, "revenue_stability")["points"] - 5   # 15 vs 20: growth earns no bonus

def test_partial_recovery_costs_points_but_is_not_a_rejection():
    out = run(PARTIAL_SHOCK)
    r = rule(out, "shock_recovery")
    assert r["applicable"] and not r["passed"]
    assert out["decision"] == "eligible"


# --- TD-020: the series runs to as_of; a steep decline costs 30 points; facts in rupiah ---

def test_silence_at_the_end_counts_as_a_gap():
    """The ended business: 82 silent days must show in the continuity rule, not 'longest gap 0'."""
    out = run(ENDED, as_of=AS_OF)
    gap = rule(out, "structural_irregularity_handling")
    assert not gap["passed"]
    assert "82 hari" in gap["explanation"]
    assert out["score"] is None                 # held (TD-021)
    assert out["decision"] == "manual_review"


def test_ended_business_recent_sales_are_zero():
    facts = run(ENDED, as_of=AS_OF)["revenue_facts"]
    assert facts["last_30_days"] == 0
    assert facts["period_days"] == DAYS
    assert facts["avg_month_last_90_days"] < facts["avg_month_first_90_days"] * 0.2


def test_steep_decline_scores_below_choppy_sales():
    """Option A: losing about half the sales in a year weighs more than day-to-day swings."""
    declining, volatile = run(DECLINING, as_of=AS_OF), run(VOLATILE, as_of=AS_OF)
    assert rule(declining, "trend_direction")["points"] == -30
    assert declining["score"] < volatile["score"]
    assert declining["decision"] == "manual_review"


def test_declining_trend_text_gives_the_yearly_fall():
    text = rule(run(DECLINING, as_of=AS_OF), "trend_direction")["explanation"]
    assert "per tahun" in text and "per bulan" in text


def test_declining_recent_month_is_below_the_average():
    facts = run(DECLINING, as_of=AS_OF)["revenue_facts"]
    assert facts["avg_month_last_90_days"] < facts["avg_month"] < facts["avg_month_first_90_days"]
    assert facts["change_first_to_last_90_days"] < -0.4


def test_event_based_merchant_fails_gap_rule_with_as_of():
    out = run(EVENT_BASED, as_of=AS_OF)
    assert not rule(out, "structural_irregularity_handling")["passed"]
    assert out["score"] == 70 and out["score_hold"] is None     # 38 days is normal for it (TD-021)


# --- TD-021: a business that stopped selling gets no score ---

def test_stopped_business_score_is_held():
    out = run(ENDED, as_of=AS_OF)
    assert out["score"] is None and out["decision"] == "manual_review"
    assert out["score_hold"] == {"days_without_sales": 82, "since": "2025-10-11"}
    trend, shock = rule(out, "trend_direction"), rule(out, "shock_recovery")
    assert trend["explanation"] == "Tidak dinilai: penjualan berhenti sejak 11 Oktober."
    assert shock["explanation"] == "Usaha belum terlihat buka kembali, jadi pemulihan belum bisa dinilai."
    assert not trend["applicable"] and trend["points"] == 0
    assert not shock["applicable"] and shock["points"] == 0


def test_stopped_date_names_the_year_when_assessed_in_a_later_year():
    out = run(ENDED, as_of=datetime.date(2026, 1, 5))
    assert "sejak 11 Oktober 2025." in rule(out, "trend_direction")["explanation"]


def test_score_is_not_held_up_to_the_limit():
    last_sale = datetime.date(2025, 10, 10)
    at_limit = run(ENDED, as_of=last_sale + datetime.timedelta(days=14))
    assert at_limit["score"] is not None and at_limit["score_hold"] is None
    over = run(ENDED, as_of=last_sale + datetime.timedelta(days=15))
    assert over["score"] is None and over["score_hold"]["days_without_sales"] == 15


def test_score_is_not_held_without_as_of():
    out = run(ENDED)
    assert out["score"] is not None and out["score_hold"] is None
