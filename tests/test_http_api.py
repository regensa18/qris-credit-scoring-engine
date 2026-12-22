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
