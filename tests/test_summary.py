"""The whole-result summary in two points of view (TD-017)."""
from datetime import date

from adapters.reasoning import summary
from domain.models import RuleResult, ScoreHold


def _rule(name, passed, weight=15):
    return RuleResult(rule_name=name, passed=passed, contribution=weight if passed else -weight,
                      explanation="", max_points=weight)


def _silent():
    return RuleResult(rule_name="recent_activity", passed=False, contribution=0, explanation="",
                      max_points=0, blocks_approval=True)


def test_eligible():
    s = summary.build(100, "eligible", [_rule("revenue_stability", True), _rule("trend_direction", True)])
    assert s["loan_officer"] == "Skor 100 dari 100: kategori layak dipertimbangkan. Semua aturan berbobot terpenuhi."
    assert "sehat" in s["merchant"] and s["merchant"].endswith(summary.MERCHANT_CLOSING)


def test_manual_review_names_the_weak_point():
    s = summary.build(72, "manual_review", [_rule("revenue_stability", True), _rule("trend_direction", False)])
    assert "Tidak terpenuhi: tren pendapatan." in s["loan_officer"]
    assert "penjualan yang sedang turun" in s["merchant"] and "Petugas" in s["merchant"]


def test_not_eligible_lists_every_weak_point():
    s = summary.build(20, "not_eligible", [_rule("revenue_stability", False), _rule("trend_direction", False),
                                           _rule("structural_irregularity_handling", False)])
    assert "naik-turun tajam, penjualan yang sedang turun dan cukup banyak hari" in s["merchant"]
    assert "tips" in s["merchant"]


def test_high_score_held_back_by_silence_is_not_blamed_on_the_score():
    """TD-010: score 100 but manual_review, because sales stopped recently."""
    s = summary.build(100, "manual_review", [_rule("revenue_stability", True), _silent()])
    assert "syarat wajib belum terpenuhi: aktivitas transaksi terkini" in s["loan_officer"]
    # TD-020: the engine sorts into a category; it never approves, so no "persetujuan otomatis".
    assert "otomatis" not in s["loan_officer"] and "persetujuan" not in s["loan_officer"].lower()
    assert "sebelumnya baik" in s["merchant"] and "belum ada penjualan" in s["merchant"]


def test_not_assessed_falls_back_to_a_generic_merchant_text():
    assert summary.not_assessed("Kolom wajib tidak ditemukan: amount.") == {
        "loan_officer": "Kolom wajib tidak ditemukan: amount.",
        "merchant": summary.MERCHANT_NOT_ASSESSED,
    }
    assert summary.not_assessed("x", "y")["merchant"] == "y"


def test_held_score_names_the_days_and_the_date_but_no_number():
    s = summary.held(ScoreHold(days_without_sales=82, since=date(2025, 10, 11)), "manual_review")
    assert s["loan_officer"] == ("Skor ditahan: tidak ada transaksi 82 hari. Penjualan berhenti sejak "
                                 "11 Oktober. Kategori perlu dicek lebih lanjut.")
    assert "dari 100" not in s["merchant"] and s["merchant"].endswith(summary.MERCHANT_CLOSING)
