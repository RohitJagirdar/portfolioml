from __future__ import annotations

import io
import time


def _post_analyze(client, csv_bytes: bytes, **overrides):
    data = {
        "budget": "10000",
        "num_stocks": "5",
        "num_recommendations": "3",
        "horizons": "1m,6m,1y,5y",
        "use_llm_reasons": "false",
        "risk_profile": "balanced",
        "new_names_only": "false",  # allow existing holdings as recs in demo
        **{k: str(v) for k, v in overrides.items()},
    }
    files = {"portfolio": ("portfolio.csv", io.BytesIO(csv_bytes), "text/csv")}
    return client.post("/api/v1/analyze", data=data, files=files)


def _poll_job(client, job_id: str, max_attempts: int = 20, sleep_s: float = 0.5) -> dict:
    for _ in range(max_attempts):
        resp = client.get(f"/api/v1/jobs/{job_id}")
        assert resp.status_code == 200, resp.text
        job = resp.json()
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(sleep_s)
    raise TimeoutError(f"Job {job_id} did not complete in time")


def test_submit_returns_job_id(client, sample_csv_bytes):
    resp = _post_analyze(client, sample_csv_bytes)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "job_id" in data
    assert data["status"] == "pending"


def test_full_pipeline(client, sample_csv_bytes):
    resp = _post_analyze(client, sample_csv_bytes)
    job_id = resp.json()["job_id"]

    job = _poll_job(client, job_id)
    assert job["status"] == "completed", f"Job failed: {job.get('error')}"

    result = job["result"]
    assert result is not None

    # Structural checks
    assert "portfolio_holdings" in result
    assert "recommendations" in result
    assert "viewer_jurisdiction" in result
    assert "disclosure_snippets" in result
    assert "portfolio_listing_summary" in result

    # Disclosure must have global snippet
    snippet_ids = [s["id"] for s in result["disclosure_snippets"]]
    assert "global" in snippet_ids

    # Each recommendation must have forecasts for all horizons
    for rec in result["recommendations"]:
        assert "multi_horizon_forecasts" in rec
        for h in ["1m", "6m", "1y", "5y"]:
            assert h in rec["multi_horizon_forecasts"], f"Missing horizon {h} for {rec['ticker']}"
            forecast = rec["multi_horizon_forecasts"][h]
            assert forecast["lower"] <= forecast["median"] <= forecast["upper"]
        assert rec["action"] in ("buy", "sell", "hold", "trim", "add")
        assert "listing" in rec
        assert rec["listing"]["region_bucket"] in ("Americas", "EMEA", "APAC", "Global")


def test_invalid_csv_returns_400(client):
    bad_csv = b"name,quantity\nApple,ten\n"
    resp = _post_analyze(client, bad_csv)
    assert resp.status_code == 400
    data = resp.json()
    assert "error" in data
    assert data["error"]["code"] == "INVALID_CSV"


def test_file_too_large_returns_413(client):
    big_csv = b"ticker,shares\n" + b"AAPL,1\n" * 200_000
    resp = _post_analyze(client, big_csv)
    assert resp.status_code == 413


def test_job_not_found(client):
    resp = client.get("/api/v1/jobs/nonexistent-id-12345")
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"]["code"] == "JOB_NOT_FOUND"


def test_viewer_country_echoed(client, sample_csv_bytes):
    resp = _post_analyze(client, sample_csv_bytes, viewer_country_code="GB", viewer_country_source="manual")
    job_id = resp.json()["job_id"]
    job = _poll_job(client, job_id)
    vj = job["result"]["viewer_jurisdiction"]
    assert vj["country_code"] == "GB"
    assert vj["source"] == "manual"

    snippet_ids = [s["id"] for s in job["result"]["disclosure_snippets"]]
    assert "GB" in snippet_ids


def test_invalid_risk_profile_returns_422(client, sample_csv_bytes):
    resp = _post_analyze(client, sample_csv_bytes, risk_profile="yolo")
    assert resp.status_code == 422
