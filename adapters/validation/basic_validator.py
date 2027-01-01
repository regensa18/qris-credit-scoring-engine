from domain.models import Transaction, ValidationResult


def _months_in_words(days: int) -> str:
    """Whole months only, so 5.8 months never reads as '6 bulan' next to a 6-month minimum."""
    months = days // 30
    return "kurang dari 1 bulan" if months < 1 else f"sekitar {months} bulan"

def _months_in_words_en(days: int) -> str:
    months = days // 30
    return "less than 1 month" if months < 1 else f"about {months} month{'' if months == 1 else 's'}"

class BasicValidator:
    def __init__(self, config: dict):
        v = config["validation"]
        self.min_months = v["minimum_observation_months"]
        self.min_transactions = v["minimum_transactions"]
        self.reject_on_duplicate_rrn = v.get("reject_on_duplicate_rrn", True)

    def validate(self, transactions: list[Transaction]) -> ValidationResult:
        if not transactions:
            return ValidationResult(
                passed=False,
                reason="Tidak ada data transaksi yang ditemukan.",
                merchant_reason="Belum ada transaksi QRIS yang bisa dinilai.",
                reason_en="No transaction data was found.",
                merchant_reason_en="There are no QRIS transactions to assess yet.",
            )

        if self.reject_on_duplicate_rrn:
            rrns = [t.rrn for t in transactions if t.rrn]
            duplicates = len(rrns) - len(set(rrns))
            if duplicates > 0:
                return ValidationResult(
                    passed=False,
                    reason=(
                        f"Ditemukan {duplicates} transaksi dengan nomor referensi (RRN) ganda. "
                        f"Data tidak dapat dinilai karena integritasnya tidak terjamin."
                    ),
                    merchant_reason=(
                        "Data transaksi Anda belum bisa dinilai karena ada transaksi yang "
                        "tercatat dua kali. Petugas akan memeriksa datanya."
                    ),
                    reason_en=(
                        f"Found {duplicates} transaction{'' if duplicates == 1 else 's'} with a duplicate "
                        f"reference number (RRN). The data cannot be assessed because it may not be reliable."
                    ),
                    merchant_reason_en=(
                        "Your transaction data cannot be assessed yet because some transactions were "
                        "recorded twice. The loan officer will check the data."
                    ),
                )

        if len(transactions) < self.min_transactions:
            return ValidationResult(
                passed=False,
                reason=(
                    f"Jumlah transaksi tidak mencukupi untuk dilakukan penilaian. "
                    f"Ditemukan {len(transactions)} transaksi, minimum yang dibutuhkan "
                    f"adalah {self.min_transactions} transaksi."
                ),
                merchant_reason=(
                    f"Transaksi QRIS Anda baru {len(transactions)} kali, sedangkan dibutuhkan "
                    f"minimal {self.min_transactions} transaksi agar usaha Anda bisa dinilai. "
                    f"Tips: ajak pembeli membayar lewat QRIS."
                ),
                reason_en=(
                    f"There are not enough transactions to assess: found {len(transactions)}, "
                    f"at least {self.min_transactions} are needed."
                ),
                merchant_reason_en=(
                    f"You have {len(transactions)} QRIS transactions so far; at least "
                    f"{self.min_transactions} are needed to assess your business. "
                    f"Tips: invite customers to pay with QRIS."
                ),
            )

        first = min(t.transaction_date for t in transactions)
        last = max(t.transaction_date for t in transactions)
        window_days = (last - first).days + 1  # inclusive of both ends
        required_days = self.min_months * 30   # approximate 30-day months

        if window_days < required_days:
            return ValidationResult(
                passed=False,
                reason=(
                    f"Riwayat transaksi tidak mencukupi untuk dilakukan penilaian. "
                    f"Periode pengamatan sekitar {window_days / 30:.1f} bulan "
                    f"({first} sampai {last}), minimum yang dibutuhkan adalah "
                    f"{self.min_months} bulan."
                ),
                merchant_reason=(
                    f"Riwayat transaksi QRIS Anda baru {_months_in_words(window_days)}, "
                    f"sedangkan dibutuhkan minimal {self.min_months} bulan. "
                    f"Silakan ajukan lagi setelah riwayatnya cukup."
                ),
                reason_en=(
                    f"The transaction history is too short to assess: about {window_days / 30:.1f} months "
                    f"({first} to {last}), at least {self.min_months} months are needed."
                ),
                merchant_reason_en=(
                    f"Your QRIS history covers {_months_in_words_en(window_days)}, but at least "
                    f"{self.min_months} months are needed. Please apply again once you have enough history."
                ),
            )

        return ValidationResult(passed=True)