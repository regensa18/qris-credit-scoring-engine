from datetime import date, timedelta

def revenue_stability(passed: bool, cv: float, limit: float) -> str:
    if passed:
        return (f"Pendapatan harian stabil: fluktuasi di luar pola tren dan hari "
                f"dalam seminggu sekitar {cv:.0%} (batas {limit:.0%}).")
    return (f"Pendapatan harian kurang stabil: fluktuasi di luar pola tren dan hari "
            f"dalam seminggu sekitar {cv:.0%}, melebihi batas {limit:.0%}.")

def _per_year(monthly_change: float) -> float:
    """A monthly rate compounded over 12 months: -7% a month is about -58% a year."""
    return (1 + monthly_change) ** 12 - 1


def trend_direction(passed: bool, monthly_change: float, limit: float) -> str:
    # The yearly figure comes first: "turun 58% setahun" is what an officer weighs (TD-020).
    if passed and abs(_per_year(monthly_change)) < 0.01:   # not "-0% per tahun"
        return (f"Tren pendapatan hampir tidak berubah: kurang dari 1% per tahun "
                f"(batas penurunan {abs(limit):.0%} per bulan).")
    if passed:
        return (f"Tren pendapatan dalam batas wajar: setara sekitar {_per_year(monthly_change):+.0%} "
                f"per tahun ({monthly_change:+.1%} per bulan; batas penurunan {abs(limit):.0%} per bulan).")
    return (f"Tren pendapatan menurun: setara sekitar {_per_year(monthly_change):+.0%} per tahun "
            f"({monthly_change:+.1%} per bulan), lebih buruk dari batas penurunan "
            f"{abs(limit):.0%} per bulan.")

MONTHS = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
          "September", "Oktober", "November", "Desember")

def stopped_date(since: date, days: int) -> str:
    """'11 Oktober', with the year only if the assessment falls in a later year (TD-021)."""
    as_of = since + timedelta(days=days - 1)
    text = f"{since.day} {MONTHS[since.month - 1]}"
    return text if since.year == as_of.year else f"{text} {since.year}"

def trend_stopped(since: date, days: int) -> str:
    return f"Tidak dinilai: penjualan berhenti sejak {stopped_date(since, days)}."

def shock_not_reopened() -> str:
    return "Usaha belum terlihat buka kembali, jadi pemulihan belum bisa dinilai."

def shock_not_applicable() -> str:
    return "Tidak ada penutupan sementara yang terdeteksi; penilaian pemulihan usaha tidak diterapkan."

def shock_recovery_passed(shock_count: int, ratio: float | None) -> str:
    if ratio is None:
        return f"Terdeteksi {shock_count} penutupan sementara, dalam batas wajar."
    level = "level semula atau lebih" if ratio >= 1 else f"sekitar {ratio:.0%} dari level semula"
    return (f"Usaha pulih setelah {shock_count} penutupan sementara: "
            f"penjualan kembali ke {level}.")

def shock_recovery_failed(shock_count, max_shocks, ratio, min_ratio, too_many, low_recovery) -> str:
    parts = []
    if too_many:
        parts.append(f"usaha tutup sementara berulang kali ({shock_count} kali, batas {max_shocks} kali)")
    if low_recovery:
        parts.append(f"penjualan setelah penutupan hanya sekitar {ratio:.0%} dari level sebelumnya "
                     f"(minimum {min_ratio:.0%})")
    return "Pemulihan usaha kurang memadai: " + "; ".join(parts) + "."

def irregularity_passed(share, limit, longest, max_longest) -> str:
    return (f"Kontinuitas usaha baik: hari tanpa penjualan yang tidak terjelaskan {share:.0%} "
            f"(batas {limit:.0%}), jeda terpanjang {longest} hari (batas {max_longest} hari).")

def irregularity_failed(share, limit, longest, max_longest, share_bad, longest_bad) -> str:
    parts = []
    if share_bad:
        parts.append(f"hari tanpa penjualan yang tidak terjelaskan {share:.0%}, melebihi batas {limit:.0%}")
    if longest_bad:
        parts.append(f"jeda tanpa penjualan terpanjang {longest} hari, melebihi batas {max_longest} hari")
    return "Kontinuitas usaha kurang memadai: " + "; ".join(parts) + "."

def recent_activity(passed: bool, days: int, limit: int) -> str:
    if passed:
        return f"Usaha masih aktif: transaksi terakhir {days} hari yang lalu (batas {limit} hari)."
    return (f"Tidak ada transaksi selama {days} hari terakhir (batas {limit} hari); "
            f"belum bisa masuk kategori layak, perlu dicek apakah usaha masih berjalan.")


# ---------------------------------------------------------------------------------------------
# Merchant point of view (TD-017). The same findings as above, for the business owner: "Anda"
# voice, no jargon, no limits or thresholds, at most a rounded everyday number, and a practical
# tip whenever a rule fails. These never promise or refuse credit.
# ---------------------------------------------------------------------------------------------

def revenue_stability_merchant(passed: bool, cv: float, limit: float) -> str:
    if passed:
        return "Penjualan harian Anda cukup stabil: naik-turunnya masih wajar. Ini nilai plus."
    return ("Penjualan harian Anda naik-turun cukup tajam dari hari ke hari. "
            "Tips: buka dengan jam yang tetap dan jaga stok agar penjualan lebih teratur.")

def trend_direction_merchant(passed: bool, monthly_change: float, limit: float) -> str:
    if passed and monthly_change >= 0.01:
        return f"Penjualan Anda cenderung naik, sekitar {monthly_change:.0%} per bulan. Pertahankan!"
    if passed:
        return "Penjualan Anda relatif stabil dari bulan ke bulan. Ini nilai plus."
    return (f"Penjualan Anda cenderung turun, sekitar {abs(monthly_change):.0%} per bulan "
            f"(kira-kira {abs(_per_year(monthly_change)):.0%} dalam setahun). "
            f"Tips: cari tahu penyebabnya, misalnya pelanggan berkurang atau ada pesaing baru, "
            f"lalu coba tarik pelanggan kembali.")

def trend_stopped_merchant(since: date, days: int) -> str:
    return (f"Belum ada penjualan lewat QRIS sejak {stopped_date(since, days)}, "
            f"jadi naik atau turunnya penjualan Anda belum bisa dinilai.")

def shock_not_reopened_merchant() -> str:
    return ("Usaha Anda belum terlihat buka kembali, jadi bagian ini belum bisa dinilai. "
            "Jika sudah buka, sampaikan kepada petugas.")

def shock_not_applicable_merchant() -> str:
    return ("Tidak terlihat masa tutup sementara (misalnya karena sakit atau renovasi), "
            "jadi bagian ini tidak dinilai.")

def shock_recovery_passed_merchant(shock_count: int, ratio: float | None) -> str:
    if ratio is None:
        return f"Usaha Anda sempat tutup sementara {shock_count} kali, dan ini masih wajar."
    return (f"Usaha Anda sempat tutup sementara {shock_count} kali, tetapi penjualan kembali "
            f"normal setelahnya. Ini menunjukkan usaha Anda tangguh.")

def shock_recovery_failed_merchant(shock_count, max_shocks, ratio, min_ratio, too_many, low_recovery) -> str:
    parts = []
    if too_many:
        parts.append(f"Usaha Anda cukup sering tutup sementara ({shock_count} kali).")
    if low_recovery:
        parts.append(f"Setelah tutup, penjualan Anda baru kembali sekitar {ratio:.0%} dari biasanya.")
    return (" ".join(parts) + " Tips: kabari pelanggan saat akan tutup dan saat buka kembali, "
            "misalnya lewat WhatsApp, agar mereka cepat kembali.")

def irregularity_passed_merchant(share, limit, longest, max_longest) -> str:
    return "Usaha Anda buka dengan teratur; hampir tidak ada hari kosong yang tidak terduga. Ini nilai plus."

def irregularity_failed_merchant(share, limit, longest, max_longest, share_bad, longest_bad) -> str:
    parts = []
    if share_bad:
        parts.append("Cukup sering tidak ada penjualan di hari yang biasanya Anda buka.")
    if longest_bad:
        parts.append(f"Pernah tidak ada penjualan selama {longest} hari berturut-turut.")
    return (" ".join(parts) + " Tips: usahakan tetap buka di hari-hari biasa, dan minta pembeli "
            "membayar lewat QRIS agar penjualan Anda tercatat.")

def recent_activity_merchant(passed: bool, days: int, limit: int) -> str:
    if passed:
        when = "hari ini" if days == 0 else f"{days} hari yang lalu"
        return f"Usaha Anda masih aktif: penjualan terakhir lewat QRIS {when}."
    return (f"Belum ada penjualan lewat QRIS selama {days} hari terakhir, jadi petugas perlu "
            f"memastikan usaha Anda masih berjalan. Tips: minta pembeli tetap membayar lewat QRIS.")
