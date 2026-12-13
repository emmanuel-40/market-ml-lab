"""Export a frozen demo snapshot for the web app (public repo).

This runs the public toy strategy (logistic regression + toy rules) once,
then writes a compact JSON file that the FastAPI app serves.

Why precompute?
- Free hosting tiers are small and sleep. Serving a static JSON snapshot is
  fast, cheap, and reproducible.
- The dashboard is a demo of the *system*, not a live trading service.

Run:
    .venv\\Scripts\\python scripts/export_demo.py
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import backtest_toy as toy  # noqa: E402

OUT_PATH = ROOT / "app" / "data" / "demo_1h.json"


def unix(ts) -> int:
    stamp = pd.Timestamp(ts)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return int(stamp.timestamp())


def iso(ts) -> str:
    stamp = pd.Timestamp(ts)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.isoformat()


def r(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def ratio(value: float, digits: int = 4) -> float | None:
    """JSON-safe ratio: Infinity is not valid JSON for browsers."""
    value = float(value)
    return round(value, digits) if math.isfinite(value) else None


def main() -> None:
    train = toy.load_split("train")
    val = toy.load_split("val")
    test = toy.load_split("test")

    model = toy.train_model(train)
    val_probs = toy.predict_up_probability(model, val)
    test_probs = toy.predict_up_probability(model, test)
    threshold, _ = toy.select_threshold(val, val_probs)
    result = toy.run_backtest(test, test_probs, threshold)

    trades = result["trades"]
    wins = int((trades["net_return"] > 0).sum()) if not trades.empty else 0
    losses = int(len(trades) - wins)

    candles = [
        {
            "time": unix(row.timestamp),
            "open": r(row.Open, 2),
            "high": r(row.High, 2),
            "low": r(row.Low, 2),
            "close": r(row.Close, 2),
            "volume": r(row.Volume, 0),
        }
        for row in test.itertuples(index=False)
    ]

    equity = [
        {
            "time": unix(test.loc[i, "timestamp"]),
            "strategy": r(result["equity_series"][i], 2),
            "buy_hold": r(result["buy_hold_equity"].iloc[i], 2),
        }
        for i in range(len(test))
    ]

    trade_rows = []
    for row in trades.itertuples(index=False):
        trade_rows.append(
            {
                "entry_time": iso(row.timestamp),
                "exit_time": iso(row.exit_timestamp),
                "signal_prob": r(row.signal_prob, 4),
                "threshold": r(row.threshold, 2),
                "entry_price": r(row.entry_price, 2),
                "exit_price": r(row.exit_price, 2),
                "exit_reason": row.exit_reason,
                "net_return": r(row.net_return, 6),
                "equity_after": r(row.equity_after, 2),
            }
        )

    payload = {
        "meta": {
            "title": "Toy ML Strategy - Public Demo",
            "symbol": "BTC-USD",
            "timeframe": "1h",
            "source": "yfinance",
            "test_start": iso(test["timestamp"].iloc[0]),
            "test_end": iso(test["timestamp"].iloc[-1]),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "disclaimer": (
                "Research / paper trading only. Not financial advice. "
                "No real orders are placed."
            ),
            "note": (
                "Public demo uses a simple logistic-regression signal with toy "
                "rules. The real strategy is private."
            ),
        },
        "stats": {
            "initial_equity": toy.INITIAL_EQUITY,
            "final_equity": r(result["final_equity"], 2),
            "total_return": r(result["total_return"], 6),
            "buy_hold_return": r(result["buy_hold_return"], 6),
            "max_drawdown": r(result["max_drawdown"], 6),
            "trades": int(result["trade_count"]),
            "wins": wins,
            "losses": losses,
            "win_rate": r(result["win_rate"], 6),
            "profit_factor": ratio(result["profit_factor"]),
            "avg_trade_return": r(result["avg_trade_return"], 6),
            "fees_paid": r(result["fees_paid"], 2),
            "killed": bool(result["killed"]),
            "threshold": r(threshold, 2),
            "fee_rate": toy.FEE_RATE,
            "slippage_rate": toy.SLIPPAGE_RATE,
        },
        "candles": candles,
        "trades": trade_rows,
        "equity": equity,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))

    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Wrote {OUT_PATH} ({size_kb:.1f} KB)")
    print(
        f"threshold={threshold:.2f} trades={result['trade_count']} "
        f"wins={wins} losses={losses} return={result['total_return'] * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
