"""English versions of every text in `messages.py` (TD-022).

Same function names and arguments as `messages.py`, so `texts.py` can look both up by name; a test
checks that they stay in step. The same writing rules apply: the loan officer gets measured values
and limits, the merchant gets plain words, no limits, and a tip when a rule fails (TD-017).
"""
from datetime import date, timedelta

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def _per_year(monthly_change: float) -> float:
    return (1 + monthly_change) ** 12 - 1

def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"

def stopped_date(since: date, days: int) -> str:
    as_of = since + timedelta(days=days - 1)
    text = f"{since.day} {MONTHS[since.month - 1]}"
    return text if since.year == as_of.year else f"{text} {since.year}"


# --- Loan officer ---

def revenue_stability(passed: bool, cv: float, limit: float) -> str:
    if passed:
        return (f"Daily sales are steady: they vary by about {cv:.0%} beyond the trend and the "
                f"day-of-week pattern (limit {limit:.0%}).")
    return (f"Daily sales are not steady enough: they vary by about {cv:.0%} beyond the trend and the "
            f"day-of-week pattern, above the limit of {limit:.0%}.")

def trend_direction(passed: bool, monthly_change: float, limit: float) -> str:
    if passed and abs(_per_year(monthly_change)) < 0.01:
        return (f"Sales are almost unchanged: less than 1% per year "
                f"(the limit is a fall of {abs(limit):.0%} per month).")
    if passed:
        return (f"The sales trend is within normal limits: about {_per_year(monthly_change):+.0%} per year "
                f"({monthly_change:+.1%} per month; the limit is a fall of {abs(limit):.0%} per month).")
    return (f"Sales are falling: about {_per_year(monthly_change):+.0%} per year "
            f"({monthly_change:+.1%} per month), worse than the limit of a {abs(limit):.0%} fall per month.")

def trend_stopped(since: date, days: int) -> str:
    return f"Not assessed: there have been no sales since {stopped_date(since, days)}."

def shock_not_reopened() -> str:
    return "The business does not appear to have reopened, so its recovery cannot be assessed yet."

def shock_not_applicable() -> str:
    return "No temporary closure was detected, so recovery is not assessed."

def shock_recovery_passed(shock_count: int, ratio: float | None) -> str:
    if ratio is None:
        return f"{_count(shock_count, 'temporary closure')} detected, within normal limits."
    level = "their earlier level or higher" if ratio >= 1 else f"about {ratio:.0%} of their earlier level"
    return (f"The business recovered after {_count(shock_count, 'temporary closure')}: "
            f"sales returned to {level}.")

def shock_recovery_failed(shock_count, max_shocks, ratio, min_ratio, too_many, low_recovery) -> str:
    parts = []
    if too_many:
        parts.append(f"the business closed temporarily {_count(shock_count, 'time')} (limit {max_shocks})")
    if low_recovery:
        parts.append(f"sales after closing are only about {ratio:.0%} of their earlier level "
                     f"(minimum {min_ratio:.0%})")
    return "Recovery is not sufficient: " + "; ".join(parts) + "."

def irregularity_passed(share, limit, longest, max_longest) -> str:
    return (f"The business sells regularly: {share:.0%} of days have no sales without a clear reason "
            f"(limit {limit:.0%}), and the longest gap is {_count(longest, 'day')} (limit {max_longest} days).")

def irregularity_failed(share, limit, longest, max_longest, share_bad, longest_bad) -> str:
    parts = []
    if share_bad:
        parts.append(f"{share:.0%} of days have no sales without a clear reason, above the limit of {limit:.0%}")
    if longest_bad:
        parts.append(f"the longest gap without sales is {_count(longest, 'day')}, "
                     f"above the limit of {max_longest} days")
    return "The business does not sell regularly enough: " + "; ".join(parts) + "."

def recent_activity(passed: bool, days: int, limit: int) -> str:
    if passed:
        when = "on the assessment date" if days == 0 else f"{_count(days, 'day')} ago"
        return f"The business is still trading: the last transaction was {when} (limit {limit} days)."
    return (f"No transactions in the last {_count(days, 'day')} (limit {limit} days). The business cannot be in "
            f"the Eligible category yet; check whether it is still running.")


# --- Merchant ---

def revenue_stability_merchant(passed: bool, cv: float, limit: float) -> str:
    if passed:
        return "Your daily sales are fairly steady, with normal ups and downs. This is a plus."
    return ("Your sales go up and down quite sharply from day to day. "
            "Tips: keep regular opening hours and enough stock so that sales are more even.")

def trend_direction_merchant(passed: bool, monthly_change: float, limit: float) -> str:
    if passed and monthly_change >= 0.01:
        return f"Your sales are growing, by about {monthly_change:.0%} a month. Keep it up!"
    if passed:
        return "Your sales are fairly stable from month to month. This is a plus."
    return (f"Your sales are falling, by about {abs(monthly_change):.0%} a month "
            f"(roughly {abs(_per_year(monthly_change)):.0%} in a year). "
            f"Tips: find out why, for example fewer customers or a new competitor, "
            f"then try to win customers back.")

def trend_stopped_merchant(since: date, days: int) -> str:
    return (f"There have been no QRIS sales since {stopped_date(since, days)}, "
            f"so we cannot yet tell whether your sales are rising or falling.")

def shock_not_reopened_merchant() -> str:
    return ("Your business does not appear to have reopened, so this part cannot be assessed yet. "
            "If you are open again, please tell the loan officer.")

def shock_not_applicable_merchant() -> str:
    return ("We did not see a temporary closure (for example because of illness or renovation), "
            "so this part is not assessed.")

def shock_recovery_passed_merchant(shock_count: int, ratio: float | None) -> str:
    if ratio is None:
        return f"Your business closed temporarily {_count(shock_count, 'time')}, which is still normal."
    return (f"Your business closed temporarily {_count(shock_count, 'time')}, but sales returned to normal "
            f"afterwards. This shows that your business is resilient.")

def shock_recovery_failed_merchant(shock_count, max_shocks, ratio, min_ratio, too_many, low_recovery) -> str:
    parts = []
    if too_many:
        parts.append(f"Your business has closed temporarily quite often ({_count(shock_count, 'time')}).")
    if low_recovery:
        parts.append(f"After closing, your sales are back to only about {ratio:.0%} of their usual level.")
    return (" ".join(parts) + " Tips: tell customers when you will close and when you reopen, "
            "for example on WhatsApp, so that they come back sooner.")

def irregularity_passed_merchant(share, limit, longest, max_longest) -> str:
    return "Your business is open regularly, with almost no unexpected days without sales. This is a plus."

def irregularity_failed_merchant(share, limit, longest, max_longest, share_bad, longest_bad) -> str:
    parts = []
    if share_bad:
        parts.append("There are often no sales on days when you are usually open.")
    if longest_bad:
        parts.append(f"At one point there were no sales for {_count(longest, 'day')} in a row.")
    return (" ".join(parts) + " Tips: try to stay open on your usual days, and ask customers "
            "to pay with QRIS so that your sales are recorded.")

def recent_activity_merchant(passed: bool, days: int, limit: int) -> str:
    if passed:
        when = "today" if days == 0 else f"{_count(days, 'day')} ago"
        return f"Your business is still active: your last QRIS sale was {when}."
    return (f"There have been no QRIS sales in the last {_count(days, 'day')}, so the loan officer needs to "
            f"confirm that your business is still running. Tips: ask customers to keep paying with QRIS.")
