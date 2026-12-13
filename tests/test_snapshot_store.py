"""Snapshot registry tests: validation, computed stats, caching, failures."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.snapshots import (
    SnapshotInvalid,
    SnapshotNotFound,
    SnapshotStore,
    compute_stats,
)

BASE_TIME = 1_700_000_000


def iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def document(net_returns: list[float]) -> dict:
    initial = 10_000.0
    equity = [initial]
    for net in net_returns:
        equity.append(equity[-1] * (1 + net))

    candles = [
        {
            "time": BASE_TIME + 3600 * index,
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "volume": 10.0,
        }
        for index in range(len(equity))
    ]
    equity_points = [
        {
            "time": candle["time"],
            "strategy": value,
            "buy_hold": initial * (1 + 0.005 * index),
        }
        for index, (candle, value) in enumerate(zip(candles, equity))
    ]
    trades = [
        {
            "entry_time": iso(candles[index]["time"]),
            "exit_time": iso(candles[index + 1]["time"]),
            "signal_prob": None,
            "threshold": None,
            "entry_price": 100.0,
            "exit_price": 100.0 * (1 + net),
            "exit_reason": "close",
            "net_return": net,
            "equity_after": equity[index + 1],
        }
        for index, net in enumerate(net_returns)
    ]

    wins = sum(1 for net in net_returns if net > 0)
    count = len(net_returns)
    peak = equity[0]
    drawdown = 0.0
    for value in equity:
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)

    gross_profit = sum(
        equity[index + 1] - equity[index]
        for index in range(count)
        if equity[index + 1] > equity[index]
    )
    gross_loss = -sum(
        equity[index + 1] - equity[index]
        for index in range(count)
        if equity[index + 1] < equity[index]
    )

    return {
        "meta": {
            "title": "Test run",
            "symbol": "BTC-USD",
            "timeframe": "1h",
            "source": "synthetic",
            "test_start": "2026-01-01T00:00:00+00:00",
            "test_end": "2026-01-02T00:00:00+00:00",
            "generated_at": "2026-01-03T00:00:00+00:00",
            "disclaimer": "test",
            "note": "test",
        },
        "stats": {
            "initial_equity": initial,
            "final_equity": equity[-1],
            "total_return": equity[-1] / initial - 1,
            "buy_hold_return": equity_points[-1]["buy_hold"] / initial - 1,
            "max_drawdown": drawdown,
            "trades": count,
            "wins": wins,
            "losses": count - wins,
            "win_rate": wins / count if count else 0,
            "profit_factor": (
                round(gross_profit / gross_loss, 4) if gross_loss > 0 else None
            ),
            "avg_trade_return": (
                sum(net_returns) / count if count else 0
            ),
            "fees_paid": 0.0,
            "killed": False,
            "threshold": None,
            "fee_rate": 0.001,
            "slippage_rate": 0.0005,
        },
        "candles": candles,
        "trades": trades,
        "equity": equity_points,
    }


def write_snapshot(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def touch(path: Path, offset: int) -> None:
    stamp = BASE_TIME + offset
    os.utime(path, (stamp, stamp))


def test_compute_stats_uses_series_and_trades(tmp_path: Path) -> None:
    store = SnapshotStore(tmp_path)
    write_snapshot(tmp_path / "two.json", document([0.05, -0.10]))

    detail = store.get("two")

    assert detail.stats.trades == 2
    assert detail.stats.wins == 1
    assert detail.stats.losses == 1
    assert detail.stats.win_rate == pytest.approx(0.5)
    assert detail.stats.max_drawdown == pytest.approx(-0.10)
    assert detail.stats.profit_factor == pytest.approx(500 / 1050, abs=1e-4)
    assert detail.integrity.ok is True


def test_integrity_flags_tampered_stats(tmp_path: Path) -> None:
    payload = document([-0.10])
    payload["stats"]["wins"] = 1
    payload["stats"]["losses"] = 0
    payload["stats"]["win_rate"] = 1.0

    store = SnapshotStore(tmp_path)
    write_snapshot(tmp_path / "tampered.json", payload)

    detail = store.get("tampered")

    assert detail.stats.win_rate == 0.0
    assert detail.integrity.ok is False
    assert "win_rate" in detail.integrity.differences


def test_cache_reloads_when_file_changes(tmp_path: Path) -> None:
    path = tmp_path / "live.json"
    store = SnapshotStore(tmp_path)

    write_snapshot(path, document([0.05]))
    first = store.get("live")
    assert first.stats.win_rate == 1.0

    write_snapshot(path, document([-0.05, -0.05]))
    touch(path, 60)
    second = store.get("live")

    assert second.stats.win_rate == 0.0
    assert second.stats.trades == 2


def test_invalid_snapshot_is_rejected_not_served(tmp_path: Path) -> None:
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")

    store = SnapshotStore(tmp_path)

    with pytest.raises(SnapshotInvalid):
        store.get("broken")

    assert store.list_runs() == []


def test_missing_run_raises(tmp_path: Path) -> None:
    store = SnapshotStore(tmp_path)
    with pytest.raises(SnapshotNotFound):
        store.get("missing")


def test_default_run_prefers_configured_then_newest(tmp_path: Path) -> None:
    older = tmp_path / "older.json"
    newer = tmp_path / "newer.json"
    write_snapshot(older, document([0.01]))
    write_snapshot(newer, document([-0.01]))
    touch(older, 0)
    touch(newer, 120)

    assert SnapshotStore(tmp_path).default_run_id() == "newer"
    assert SnapshotStore(tmp_path, default_run="older").default_run_id() == "older"


def test_invalid_default_does_not_poison_registry(tmp_path: Path) -> None:
    good = tmp_path / "good.json"
    broken = tmp_path / "zzz-broken.json"
    write_snapshot(good, document([0.01]))
    broken.write_text("{not json", encoding="utf-8")
    touch(good, 0)
    touch(broken, 60)

    app = create_app(Settings(snapshot_dir=tmp_path, log_level="CRITICAL"))
    client = TestClient(app)

    listing = client.get("/api/v1/runs").json()
    assert [run["run_id"] for run in listing["runs"]] == ["good"]
    assert listing["default_run"] == "good"

    health = client.get("/api/v1/health").json()
    assert health["status"] == "ok"
    assert health["default_run"] == "good"

    assert client.get("/api/v1/runs/zzz-broken").status_code == 503


def test_empty_registry_degrades_cleanly(tmp_path: Path) -> None:
    app = create_app(Settings(snapshot_dir=tmp_path, log_level="CRITICAL"))
    client = TestClient(app)

    assert client.get("/readyz").status_code == 503
    assert client.get("/api/v1/runs").json()["runs"] == []
    assert client.get("/api/v1/health").json()["status"] == "degraded"
    assert client.get("/api/v1/runs/missing").status_code == 404
