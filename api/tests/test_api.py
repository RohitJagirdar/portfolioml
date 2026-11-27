from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

SAMPLE_CSV = (Path(__file__).parents[2] / "samples" / "portfolio_example.csv").read_bytes()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _analyze(client, csv=SAMPLE_CSV, **form):
    data = {"budget": "100000", "num_picks": "5", "risk_profile": "balanced", **form}
    return client.post("/api/analyze", data=data, files={"portfolio": ("p.csv", csv, "text/csv")})


def _result(client, **form):
    resp = _analyze(client, **form)
    assert resp.status_code == 200, resp.text
    # TestClient runs background tasks before returning, so the job is already finished.
    job = client.get(f"/api/jobs/{resp.json()['job_id']}").json()
    assert job["status"] == "done", job["error"]
    return job["result"]


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_full_analysis(client):
    result = _result(client)
    held = {"RELIANCE", "TCS", "HDFCBANK", "INFY", "ITC"}

    assert {h["ticker"] for h in result["holdings"]} == held
    assert all(h["action"] in ("add", "hold", "trim", "sell") for h in result["holdings"])
    assert sum(h["weight"] for h in result["holdings"]) == pytest.approx(1, abs=0.001)

    picks = result["picks"]
    assert 0 < len(picks) <= 5
    assert not held & {p["ticker"] for p in picks}, "should only suggest stocks you don't own"
    assert [p["score"] for p in picks] == sorted((p["score"] for p in picks), reverse=True)
    for p in picks:
        assert p["score"] > 0 and isinstance(p["shares"], int)
        assert set(p["forecasts"]) == {"1m", "6m", "1y"}
        assert p["explanation"]

    assert result["invested"] <= result["budget"]
    assert result["cash_left"] == pytest.approx(result["budget"] - result["invested"])


def test_unknown_ticker_is_reported_not_fatal(client):
    csv = b"ticker,shares\nTCS,1\n"
    assert _result(client, csv=csv)["holdings"][0]["action"] is not None


def test_bad_csv_returns_400(client):
    resp = _analyze(client, csv=b"name,qty\nTCS,1\n")
    assert resp.status_code == 400
    assert "must have columns" in resp.json()["detail"]


def test_invalid_risk_profile_returns_422(client):
    assert _analyze(client, risk_profile="yolo").status_code == 422


def test_unknown_job_returns_404(client):
    assert client.get("/api/jobs/nope").status_code == 404
