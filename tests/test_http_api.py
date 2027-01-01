"""End-to-end tests of the HTTP adapter (TD-013..TD-015), using the synthetic fixtures."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adapters.http.app import app

FIXTURES = Path(__file__).parent / "fixtures"
client = TestClient(app)


def assess(name: str, **form):
    path = FIXTURES / name
    with path.open("rb") as f:
        return client.post("/api/v1/assessments",
                           files={"file": (path.name, f, "text/csv")},
                           data={"as_of": "2025-12-31", **form})


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "engine": "rule_based_v1"}


def test_rules_reflect_config():
    body = client.get("/api/v1/rules").json()
    names = {rule["name"]: rule for rule in body["rules"]}
    assert names["revenue_stability"]["weight_if_passed"] == 20
    assert names["revenue_stability"]["limits"] == {"max_residual_cv": 0.25}
    assert names["recent_activity"]["blocks_approval"] is True
    assert names["trend_direction"]["blocks_approval"] is False
    assert body["scoring"] == {"scale_max": 100, "eligible_threshold": 80, "review_threshold": 50}


def test_steady_merchant_is_eligible():
    r = assess("SYN-steady-warung_sembako-UMI-1.csv")
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "eligible"
    assert body["as_of"] == "2025-12-31"
    assert body["scoring"]["best_possible"] == sum(
        rule["max_points"] for rule in body["rules"] if rule["applicable"])
    facts = body["revenue_facts"]
    assert facts["period_days"] == 365 and facts["last_30_days"] > 0
    assert len(facts["monthly"]) == 12
    assert facts["monthly"][0]["month"] == "2025-01" and facts["monthly"][0]["days_covered"] == 31


def test_declining_merchant_is_not_eligible():
    body = assess("SYN-declining-photocopy_shop-UMI-4.csv").json()
    assert body["decision"] != "eligible"
    trend = next(rule for rule in body["rules"] if rule["rule"] == "trend_direction")
    assert trend["passed"] is False


def test_score_matches_waterfall_formula():
    """The FE waterfall rebuilds the score from points; it must agree with the engine."""
    body = assess("SYN-steady-coffee_shop_7_day_shock.csv").json()
    best = body["scoring"]["best_possible"]
    total = sum(rule["points"] for rule in body["rules"] if rule["applicable"])
    assert body["score"] == round(100 * (total + best) / (2 * best))


def test_short_file_is_not_assessed_not_an_error():
    r = assess("fixture_short.csv")
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "not_assessed"
    assert body["score"] is None
    assert body["reason"]
    assert body["rules"] == []


def test_not_assessed_has_no_revenue_facts():
    body = assess("fixture_short.csv").json()
    assert body["decision"] == "not_assessed"
    assert body["revenue_facts"] is None


def test_unparseable_csv_is_not_assessed():
    r = client.post("/api/v1/assessments", files={"file": ("x.csv", b"foo,bar\n1,2\n", "text/csv")})
    assert r.status_code == 200
    assert r.json()["decision"] == "not_assessed"


def test_profile_fields_are_accepted():
    r = assess("SYN-steady-warung_sembako-UMI-1.csv", years_operated="3.5", location="residential")
    assert r.status_code == 200


def test_bad_as_of_is_400():
    path = FIXTURES / "SYN-steady-warung_sembako-UMI-1.csv"
    with path.open("rb") as f:
        r = client.post("/api/v1/assessments", files={"file": (path.name, f, "text/csv")},
                        data={"as_of": "31-12-2025"})
    assert r.status_code == 400


def test_non_csv_is_415():
    r = client.post("/api/v1/assessments", files={"file": ("photo.png", b"\x89PNG", "image/png")})
    assert r.status_code == 415


def test_missing_file_is_rejected():
    r = client.post("/api/v1/assessments", data={"as_of": "2025-12-31"})
    assert r.status_code == 422


def test_oversized_upload_is_413(monkeypatch):
    from adapters.http import settings
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 10)
    r = client.post("/api/v1/assessments",
                    files={"file": ("big.csv", b"merchant_id,date,amount\n" * 5, "text/csv")})
    assert r.status_code == 413


def _assert_two_povs(explanation):
    assert set(explanation) == {"loan_officer", "merchant"}
    assert explanation["loan_officer"] and explanation["merchant"]


def test_every_explanation_has_both_points_of_view():
    """TD-017: each rule and the summary speak to the loan officer and to the merchant."""
    for fixture in ("SYN-steady-warung_sembako-UMI-1.csv", "SYN-declining-photocopy_shop-UMI-4.csv"):
        body = assess(fixture).json()
        _assert_two_povs(body["summary"])
        _assert_two_povs(body["summary_en"])
        assert body["reason_en"] is None
        for rule in body["rules"]:
            _assert_two_povs(rule["explanation"])
            _assert_two_povs(rule["explanation_en"])
            assert rule["explanation_en"] != rule["explanation"]


def test_not_assessed_summary_uses_the_validators_plain_reason():
    body = assess("fixture_short.csv").json()
    assert body["summary"]["loan_officer"] == body["reason"]
    assert body["summary_en"]["loan_officer"] == body["reason_en"] != body["reason"]
    assert "QRIS transactions so far" in body["summary_en"]["merchant"]
    assert "Anda" in body["summary"]["merchant"]
    assert body["summary"]["merchant"] != body["reason"]


def test_unparseable_csv_gets_the_generic_merchant_text():
    from adapters.reasoning.summary import MERCHANT_NOT_ASSESSED
    r = client.post("/api/v1/assessments", files={"file": ("x.csv", b"foo,bar\n1,2\n", "text/csv")})
    assert r.json()["summary"]["merchant"] == MERCHANT_NOT_ASSESSED


def test_stopped_business_has_a_held_score():
    body = assess("SYN-seasonal-fried_chicken_5_days_shock.csv").json()
    assert body["score"] is None and body["decision"] == "manual_review" and body["reason"] is None
    assert body["score_hold"] == {"days_without_sales": 82, "since": "2025-10-11"}
    assert body["summary"]["loan_officer"].startswith("Skor ditahan: tidak ada transaksi 82 hari.")
    assert "11 Oktober" in body["summary"]["merchant"]
    assert body["revenue_facts"]["last_30_days"] == 0


# --- several files, e.g. one per payment app (TD-024) ---
def split(name: str, n: int = 2) -> list[bytes]:
    """A fixture dealt out over n files, each with the header."""
    header, *rows = (FIXTURES / name).read_text(encoding="utf-8").splitlines()
    return ["\n".join([header, *rows[i::n]]).encode() for i in range(n)]


def assess_files(*contents: bytes, as_of="2025-12-31"):
    files = [("file", (f"app-{i}.csv", c, "text/csv")) for i, c in enumerate(contents, start=1)]
    return client.post("/api/v1/assessments", files=files, data={"as_of": as_of})


def test_two_files_give_the_same_result_as_one():
    name = "SYN-declining-photocopy_shop-UMI-4.csv"
    one, two = assess(name).json(), assess_files(*split(name)).json()
    sources = two.pop("sources")
    assert [s["name"] for s in sources] == ["app-1.csv", "app-2.csv"]
    assert sources[0]["first_date"] == "2025-01-01" and sources[1]["last_date"] == "2025-12-31"
    assert sum(s["transactions"] for s in sources) == one.pop("sources")[0]["transactions"]
    assert two == one


def test_a_payment_in_two_files_is_not_counted_twice():
    a, b = split("SYN-steady-warung_sembako-UMI-1.csv")
    first_payment = a.splitlines()[1]
    body = assess_files(a, b + b"\n" + first_payment).json()
    assert body["decision"] == "not_assessed"
    assert "RRN" in body["reason"]
    assert len(body["sources"]) == 2


def test_files_of_different_merchants_are_refused():
    body = assess_files(split("SYN-steady-warung_sembako-UMI-1.csv")[0],
                        split("SYN-declining-photocopy_shop-UMI-4.csv")[0]).json()
    assert body["decision"] == "not_assessed"
    assert "bukan milik usaha yang sama" in body["reason"]
    assert "different merchants" in body["reason_en"]


def test_an_unreadable_file_is_named():
    body = assess_files(split("SYN-steady-warung_sembako-UMI-1.csv")[0], b"foo,bar\n1,2\n").json()
    assert body["decision"] == "not_assessed"
    assert body["reason"].startswith("File app-2.csv: ")
    assert body["reason_en"].startswith("File app-2.csv: ")


def test_size_limit_counts_all_files(monkeypatch):
    a, b = split("SYN-steady-warung_sembako-UMI-1.csv")
    monkeypatch.setattr("adapters.http.settings.MAX_UPLOAD_BYTES", len(a) + 10)
    assert assess_files(a).status_code == 200
    assert assess_files(a, b).status_code == 413
