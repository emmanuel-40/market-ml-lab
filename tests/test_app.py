"""Smoke tests for the FastAPI demo service.

The app serves a precomputed JSON snapshot, so these tests check the contract:
health, summary, the full demo document, and the HTML dashboard.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_summary_contract() -> None:
    response = client.get("/api/summary")
    assert response.status_code == 200
    body = response.json()

    assert body["meta"]["symbol"] == "BTC-USD"
    assert body["meta"]["timeframe"] == "1h"

    stats = body["stats"]
    assert stats["trades"] > 0
    assert stats["wins"] + stats["losses"] == stats["trades"]
    assert 0 <= stats["win_rate"] <= 1
    assert stats["buy_hold_return"] <= 1


def test_demo_document_is_consistent() -> None:
    response = client.get("/api/demo")
    assert response.status_code == 200
    body = response.json()

    candles = body["candles"]
    equity = body["equity"]

    assert len(candles) == len(equity)
    assert candles == sorted(candles, key=lambda candle: candle["time"])
    assert all(candle["low"] <= candle["high"] for candle in candles)
    assert len(body["trades"]) == body["stats"]["trades"]
    assert len(body["trades"]) > 0


def test_dashboard_is_served() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Market ML Lab" in response.text
