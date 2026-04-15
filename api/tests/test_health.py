from __future__ import annotations


def test_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_ready(client):
    resp = client.get("/api/v1/ready")
    # Should be 200 or 503 — just check it returns a valid shape
    assert resp.status_code in (200, 503)
    data = resp.json()
    assert "ready" in data
    assert "checks" in data
    assert "data_dir" in data["checks"]
    assert "listing_cache" in data["checks"]
