"""One-paragraph summary of an assessment, for the loan officer and for the merchant (TD-017).

The per-rule texts live in `messages.py`; this module only puts the result as a whole into words.
Both points of view are Bahasa Indonesia. The merchant text never promises or refuses credit.
"""
from adapters.reasoning.messages import stopped_date
from domain.models import RuleResult, ScoreHold

# How the loan officer names each rule.
RULE_TITLES = {
    "revenue_stability": "stabilitas pendapatan",
    "trend_direction": "tren pendapatan",
    "shock_recovery": "pemulihan setelah penutupan sementara",
    "structural_irregularity_handling": "kontinuitas usaha",
    "recent_activity": "aktivitas transaksi terkini",
}

# How the merchant hears the same weak point.
MERCHANT_WEAK_POINTS = {
    "revenue_stability": "penjualan harian yang naik-turun tajam",
    "trend_direction": "penjualan yang sedang turun",
    "shock_recovery": "penjualan yang belum pulih setelah tutup sementara",
    "structural_irregularity_handling": "cukup banyak hari tanpa penjualan",
    "recent_activity": "belum ada penjualan lewat QRIS baru-baru ini",
}

# The FE's verdict words. The engine sorts a merchant into a category; the officer decides (TD-020).
DECISION_LABELS = {
    "eligible": "kategori layak dipertimbangkan",
    "manual_review": "kategori perlu dicek lebih lanjut",
    "not_eligible": "kategori belum layak",
}

MERCHANT_CLOSING = "Keputusan akhir tetap di pihak bank."
MERCHANT_NOT_ASSESSED = ("Data transaksi Anda belum bisa dinilai. "
                         "Petugas akan menjelaskan apa yang perlu dilengkapi.")


def _join(items: list[str]) -> str:
    """'a', 'a dan b', 'a, b dan c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " dan " + items[-1]


def build(score: int, decision: str, results: list[RuleResult], scale_max: int = 100) -> dict:
    applicable = [r for r in results if r.applicable]
    failed = [r.rule_name for r in applicable if not r.passed and not r.blocks_approval]
    blockers = [r.rule_name for r in applicable if r.blocks_approval]

    officer = f"Skor {score} dari {scale_max}: {DECISION_LABELS.get(decision, decision)}."
    if failed:
        officer += " Tidak terpenuhi: " + _join([RULE_TITLES.get(n, n) for n in failed]) + "."
    else:
        officer += " Semua aturan berbobot terpenuhi."
    if blockers:
        officer += (" Belum bisa masuk kategori layak karena syarat wajib belum terpenuhi: "
                    + _join([RULE_TITLES.get(n, n) for n in blockers]) + ".")

    weak = [MERCHANT_WEAK_POINTS.get(n, n) for n in failed + blockers]
    opening = f"Skor usaha Anda {score} dari {scale_max}."
    if decision == "eligible":
        merchant = f"{opening} Catatan transaksi QRIS Anda menunjukkan usaha yang sehat dan teratur."
        if weak:
            merchant += f" Satu hal yang masih bisa diperbaiki: {_join(weak)}."
    elif decision == "manual_review" and blockers and not failed:
        # TD-010: a high score held back only because sales stopped recently.
        merchant = (f"{opening} Catatan penjualan Anda sebelumnya baik, tetapi {_join(weak)}, "
                    f"jadi petugas perlu memeriksa lebih lanjut.")
    elif decision == "manual_review":
        merchant = f"{opening} Usaha Anda cukup sehat"
        merchant += (f", tetapi ada yang perlu diperhatikan: {_join(weak)}." if weak else ".")
        merchant += " Petugas akan memeriksa lebih lanjut."
    else:
        merchant = f"{opening} Catatan transaksi QRIS Anda belum cukup kuat saat ini"
        merchant += (f", terutama karena {_join(weak)}." if weak else ".")
        merchant += " Lihat tips di setiap bagian untuk memperbaikinya."
    merchant += " " + MERCHANT_CLOSING

    return {"loan_officer": officer, "merchant": merchant}


def held(hold: ScoreHold, decision: str) -> dict:
    """The business stopped selling, so there is no score to report (TD-021)."""
    days, since = hold.days_without_sales, stopped_date(hold.since, hold.days_without_sales)
    label = DECISION_LABELS.get(decision, decision)
    return {
        "loan_officer": (f"Skor ditahan: tidak ada transaksi {days} hari. Penjualan berhenti sejak {since}. "
                         f"{label[0].upper()}{label[1:]}."),
        "merchant": (f"Usaha Anda belum diberi skor karena belum ada penjualan lewat QRIS sejak {since}. "
                     f"Petugas perlu memastikan apakah usaha Anda masih berjalan. {MERCHANT_CLOSING}"),
    }


def not_assessed(reason: str, merchant_reason: str = "") -> dict:
    """The loan officer keeps the precise reason; the merchant gets plain words or a generic line."""
    return {"loan_officer": reason, "merchant": merchant_reason or MERCHANT_NOT_ASSESSED}
