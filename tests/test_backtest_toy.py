"""Tests for the toy rule engine and paper-trading simulator.

These tests use synthetic candles, so they run on a fresh clone even though
the real market data is gitignored. The goal is to lock the *mechanics*:
signal timing, stops, targets, the conservative fill assumption, and the
kill switch.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import backtest_toy as toy


def make_candles(
    highs: list[float],
    lows: list[float],
    closes: list[float] | None = None,
    opens: list[float] | None = None,
) -> pd.DataFrame:
    n = len(highs)
    opens = opens or [100.0] * n
    closes = closes or list(opens)
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC"),
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
        }
    )


def test_no_signal_means_no_trades() -> None:
    df = make_candles([101, 101, 101], [99, 99, 99])
    probs = np.array([0.10, 0.10, 0.10])

    result = toy.run_backtest(df, probs, threshold=0.50)

    assert result["trade_count"] == 0
    assert result["trades"].empty
    assert result["final_equity"] == pytest.approx(toy.INITIAL_EQUITY)
    assert result["total_return"] == pytest.approx(0.0)
    assert result["max_drawdown"] == pytest.approx(0.0)
    assert result["killed"] is False


def test_signal_executes_on_next_candle_open() -> None:
    df = make_candles([100, 101], [100, 99.5])
    probs = np.array([0.90, 0.0])

    result = toy.run_backtest(df, probs, threshold=0.50)

    assert result["trade_count"] == 1
    trade = result["trades"].iloc[0]
    assert trade["timestamp"] == df.loc[1, "timestamp"]
    assert trade["entry_price"] == pytest.approx(100.0 * (1 + toy.SLIPPAGE_RATE))
    assert trade["signal_prob"] == pytest.approx(0.90)


def test_take_profit_exit_and_costs() -> None:
    df = make_candles([100, 103], [100, 99.5])
    probs = np.array([0.90, 0.0])

    result = toy.run_backtest(df, probs, threshold=0.50)
    trade = result["trades"].iloc[0]

    assert trade["exit_reason"] == "take_profit"
    expected_exit = (
        100.0
        * (1 + toy.SLIPPAGE_RATE)
        * (1 + toy.TAKE_PROFIT)
        * (1 - toy.SLIPPAGE_RATE)
    )
    assert trade["exit_price"] == pytest.approx(expected_exit)
    # Gross is positive, net is still positive, but costs shrink it.
    assert trade["gross_return"] > 0
    assert trade["net_return"] == pytest.approx(
        trade["gross_return"] - 2 * toy.FEE_RATE
    )
    assert trade["net_return"] < trade["gross_return"]


def test_stop_loss_exit() -> None:
    df = make_candles([100, 100.5], [100, 98.0])
    probs = np.array([0.90, 0.0])

    result = toy.run_backtest(df, probs, threshold=0.50)
    trade = result["trades"].iloc[0]

    assert trade["exit_reason"] == "stop_loss"
    expected_exit = (
        100.0
        * (1 + toy.SLIPPAGE_RATE)
        * (1 - toy.STOP_LOSS)
        * (1 - toy.SLIPPAGE_RATE)
    )
    assert trade["exit_price"] == pytest.approx(expected_exit)
    assert trade["net_return"] < 0


def test_conservative_stop_wins_when_both_levels_touched() -> None:
    # The candle touches both the stop and the target. We assume the worst.
    df = make_candles([100, 105], [100, 97])
    probs = np.array([0.90, 0.0])

    result = toy.run_backtest(df, probs, threshold=0.50)
    trade = result["trades"].iloc[0]

    assert trade["exit_reason"] == "stop_loss"


def test_kill_switch_stops_trading() -> None:
    df = make_candles([100] * 40, [90] * 40)
    probs = np.full(len(df), 0.90)

    result = toy.run_backtest(df, probs, threshold=0.50)

    assert result["killed"] is True
    assert result["max_drawdown"] <= -toy.MAX_DRAWDOWN
    # Without the kill switch every candle after the first would trade.
    assert result["trade_count"] < len(df) - 1


def test_threshold_selection_prefers_best_eligible_threshold() -> None:
    # Every candle hits take-profit, so a lower threshold trades more and wins.
    df = make_candles([100] * 30, [99.5] * 30)
    df["High"] = 103.0
    probs = np.tile([0.60, 0.50], 15)

    threshold, table = toy.select_threshold(df, probs)

    assert threshold == pytest.approx(0.50)
    assert table.loc[table["threshold"] == 0.50, "trades"].iloc[0] >= toy.MIN_TRADES_FOR_SELECTION


def test_threshold_selection_falls_back_when_no_threshold_has_enough_trades() -> None:
    # Only two signals exist, below the minimum-trade requirement.
    df = make_candles([100] * 5, [99.5] * 5)
    df["High"] = 103.0
    probs = np.array([0.70, 0.10, 0.10, 0.10, 0.10])

    threshold, table = toy.select_threshold(df, probs)

    # Fallback: most active threshold (the lowest one here), not a silent
    # "best" built on a single trade.
    assert threshold == pytest.approx(0.50)
    assert table.loc[table["trades"] > 0, "trades"].max() < toy.MIN_TRADES_FOR_SELECTION
