"""API contract tests for the versioned run registry."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def default_run() -> str:
    payload = client.get("/api/v1/runs").json()
    assert payload["runs"], "the demo snapshot must be available"
    return payload["default_run"]


def test_liveness_and_readiness() -> None:
    assert client.get("/healthz").json() == {"status": "ok"}

    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_health_reports_registry() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["snapshots"] >= 1
    assert body["default_run"]
    assert body["version"].startswith("0.2")


def test_run_list_contract() -> None:
    payload = client.get("/api/v1/runs").json()

    assert payload["default_run"]
    assert payload["generated_at"]
    assert payload["runs"]

    run = payload["runs"][0]
    stats = run["stats"]
    assert stats["wins"] + stats["losses"] == stats["trades"]
    assert 0 <= stats["win_rate"] <= 1
    assert isinstance(run["integrity_ok"], bool)


def test_run_detail_is_consistent() -> None:
    run_id = default_run()
    response = client.get(f"/api/v1/runs/{run_id}")
    assert response.status_code == 200

    body = response.json()
    assert body["run_id"] == run_id
    assert len(body["candles"]) == len(body["equity"])
    assert len(body["trades"]) == body["stats"]["trades"]
    assert body["integrity"]["ok"] is True
    assert body["etag"].startswith('W/"')


def test_trades_pagination_and_filters() -> None:
    run_id = default_run()
    total = client.get(f"/api/v1/runs/{run_id}/summary").json()["stats"]["trades"]

    page = client.get(
        f"/api/v1/runs/{run_id}/trades", params={"limit": 5, "offset": 0}
    ).json()
    assert page["total"] == total
    assert len(page["items"]) == min(5, total)
    assert page["has_more"] is (total > 5)

    wins = client.get(
        f"/api/v1/runs/{run_id}/trades", params={"result": "win", "limit": 100}
    ).json()
    assert wins["total"] == client.get(f"/api/v1/runs/{run_id}/summary").json()["stats"]["wins"]
    assert all(item["net_return"] > 0 for item in wins["items"])

    losses = client.get(
        f"/api/v1/runs/{run_id}/trades", params={"result": "loss", "limit": 100}
    ).json()
    assert losses["total"] == client.get(f"/api/v1/runs/{run_id}/summary").json()["stats"]["losses"]
    assert all(item["net_return"] <= 0 for item in losses["items"])


def test_conditional_get_returns_304() -> None:
    run_id = default_run()
    url = f"/api/v1/runs/{run_id}"

    first = client.get(url)
    etag = first.headers["etag"]
    assert etag

    second = client.get(url, headers={"If-None-Match": etag})
    assert second.status_code == 304
    assert second.headers["etag"] == etag

    summary = client.get(f"/api/v1/runs/{run_id}/summary")
    cached = client.get(
        f"/api/v1/runs/{run_id}/summary",
        headers={"If-None-Match": summary.headers["etag"]},
    )
    assert cached.status_code == 304


def test_unknown_run_is_a_clean_404() -> None:
    response = client.get("/api/v1/runs/does-not-exist")
    assert response.status_code == 404

    body = response.json()
    assert body["code"] == "snapshot_not_found"
    assert body["request_id"]


def test_invalid_run_id_is_rejected() -> None:
    response = client.get("/api/v1/runs/bad!name")
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_legacy_endpoints_keep_working() -> None:
    run_id = default_run()

    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["demo_exists"] is True

    summary = client.get("/api/summary").json()
    assert summary["stats"]["trades"] > 0

    demo = client.get("/api/demo").json()
    assert demo["run_id"] == run_id

    trades = client.get("/api/trades").json()
    assert len(trades) == summary["stats"]["trades"]


def test_dashboard_is_served_with_security_headers() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Market ML Lab" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in response.headers["content-security-policy"]
