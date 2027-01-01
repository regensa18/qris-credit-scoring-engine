"""English versions of the engine's texts (TD-022)."""
import inspect
import re
from dataclasses import replace
from datetime import date

import pytest

from adapters.input.csv_input import CsvInput
from adapters.reasoning import messages, messages_en, summary, summary_en
from adapters.validation.basic_validator import BasicValidator
from config.loader import load_config
from domain.errors import InvalidInputError
from domain.models import RuleResult, ScoreHold

INDONESIAN = re.compile(r"\b(yang|tidak|penjualan|usaha|hari|bulan|belum|dan|dari|Anda|sejak|transaksi|batas)\b")

# Arguments that reach every branch of each text.
CASES = {
    "revenue_stability": [(True, 0.1, 0.25), (False, 0.4, 0.25)],
    "trend_direction": [(True, 0.03, -0.05), (True, 0.0, -0.05), (False, -0.07, -0.05)],
    "trend_stopped": [(date(2025, 10, 11), 82), (date(2025, 10, 11), 90)],
    "shock_not_reopened": [()],
    "shock_not_applicable": [()],
    "shock_recovery_passed": [(1, None), (1, 1.0), (2, 0.9)],
    "shock_recovery_failed": [(3, 2, 0.6, 0.8, True, True)],
    "irregularity_passed": [(0.0, 0.1, 1, 7)],
    "irregularity_failed": [(0.2, 0.1, 82, 7, True, True)],
    "recent_activity": [(True, 0, 14), (True, 1, 14), (False, 82, 14)],
}


def _functions(module):
    return {n: str(inspect.signature(f)) for n, f in inspect.getmembers(module, inspect.isfunction)
            if not n.startswith("_") and f.__module__ == module.__name__}


def test_both_languages_have_the_same_functions():
    assert _functions(messages) == _functions(messages_en)
    assert _functions(summary) == _functions(summary_en)
    for table in ("RULE_TITLES", "MERCHANT_WEAK_POINTS", "DECISION_LABELS"):
        assert getattr(summary, table).keys() == getattr(summary_en, table).keys()


def test_cases_cover_every_text():
    assert {n for f in CASES for n in (f, f + "_merchant")} | {"stopped_date"} == set(_functions(messages_en))


@pytest.mark.parametrize("name, args", [(n, a) for n, cases in CASES.items() for a in cases])
def test_english_texts_carry_the_same_numbers_and_tips(name, args):
    for fn in (name, name + "_merchant"):
        en, idn = getattr(messages_en, fn)(*args), getattr(messages, fn)(*args)
        assert not INDONESIAN.search(en)
        assert ("Tips:" in en) == ("Tips:" in idn)
        percents = r"[+-]?\d+(?:\.\d+)?%"
        assert sorted(re.findall(percents, en)) == sorted(re.findall(percents, idn))


def test_stopped_texts():
    since = date(2025, 10, 11)
    assert messages_en.trend_stopped(since, 82) == "Not assessed: there have been no sales since 11 October."
    assert "11 October 2025." in messages_en.trend_stopped(since, 90)
    s = summary_en.held(ScoreHold(82, since), "manual_review")
    assert s["loan_officer"] == ("Score on hold: no transactions for 82 days. There have been no sales since "
                                 "11 October. Category: Needs a Closer Look.")


@pytest.mark.parametrize("score, decision, failing, blocked", [
    (100, "eligible", [], False), (83, "eligible", ["shock_recovery"], False),
    (55, "manual_review", ["trend_direction"], False), (100, "manual_review", [], True),
    (70, "manual_review", ["structural_irregularity_handling"], True),
    (20, "not_eligible", ["revenue_stability", "trend_direction"], False),
])
def test_summary_in_english(score, decision, failing, blocked):
    results = [RuleResult(n, False, -15, "", max_points=15) for n in failing]
    if blocked:
        results.append(RuleResult("recent_activity", False, 0, "", blocks_approval=True))
    s = summary_en.build(score, decision, results)
    assert s["loan_officer"].startswith(f"Score {score} out of 100: ")
    assert s["merchant"].endswith(summary_en.MERCHANT_CLOSING)
    assert not INDONESIAN.search(s["loan_officer"] + s["merchant"])


def test_validator_reasons_in_english():
    transactions, _ = CsvInput().parse("tests/fixtures/fixture_short.csv")
    validator = BasicValidator(load_config("config.json"))
    many = [replace(transactions[0], rrn=str(i), transaction_date=date(2025, 1, 1 + i % 28)) for i in range(60)]
    duplicated = [replace(t, rrn="same") for t in many]
    results = [validator.validate(t) for t in ([], transactions, many, duplicated)]
    assert len({r.reason_en for r in results}) == 4      # one of each kind of rejection
    for result in results:
        assert result.reason_en and result.merchant_reason_en
        assert not INDONESIAN.search(result.reason_en + result.merchant_reason_en)


@pytest.mark.parametrize("content, expected", [
    ("", "empty"), ("merchant_id,date,amount\n", "no transactions"), ("a,b\n1,2\n", "Required columns"),
    ("merchant_id,date,amount\nM,2025-01-01,abc\n", "Line 2"),
    ("merchant_id,date,amount\nM,2025-01-01,-1\n", "greater than 0"),
    ("merchant_id,date,amount\nM,x,1\n", "YYYY-MM-DD"),
    ("merchant_id,date,amount\nM,2025-01-01,1\nN,2025-01-01,1\n", "more than one merchant"),
    ("merchant_id,date,amount\n,2025-01-01,1\n", "no merchant_id"),
])
def test_input_errors_in_english(tmp_path, content, expected):
    f = tmp_path / "input.csv"
    f.write_text(content)
    with pytest.raises(InvalidInputError) as e:
        CsvInput().parse(str(f))
    assert expected in e.value.reason_en and str(e.value) != e.value.reason_en
