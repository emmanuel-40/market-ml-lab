"""Step 6: toy rule engine + backtest/paper simulator.

This is a RESEARCH / PAPER-TRADING demo. It is not financial advice and
it does not place real trades.

What it does:
1. Trains the same simple model on the training split.
2. Gets probabilities on validation and test.
3. Chooses a confidence threshold on validation only.
4. Runs a toy long-only rule engine on the test split.
5. Simulates trades with fees, slippage, stop-loss, take-profit, and a
   max-drawdown kill switch.
6. Writes an audit log (trades CSV) and a markdown report + equity chart.

Run:
    .venv\\Scripts\\python scripts/backtest_toy.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path("data/processed")
DOCS_DIR = Path("docs")
IMAGES_DIR = DOCS_DIR / "images"
REPORT_PATH = DOCS_DIR / "step-6-backtest.md"
CHART_PATH = IMAGES_DIR / "step-6-equity-curve.png"
TRADES_PATH = DATA_DIR / "toy_trades_test.csv"

FEATURE_COLS = [
    "ret_1h",
    "ret_3h",
    "ret_6h",
    "ret_24h",
    "vol_12h",
    "vol_24h",
    "ma_ratio_24h",
    "ma_ratio_72h",
    "hl_range",
    "oc_return",
    "volume_change",
]
TARGET_COL = "target_up_next_1h"

# Toy strategy settings (demo only)
INITIAL_EQUITY = 10_000.0
FEE_RATE = 0.001          # 10 bps per side
SLIPPAGE_RATE = 0.0005    # 5 bps per side
STOP_LOSS = 0.01          # 1%
TAKE_PROFIT = 0.02        # 2%
MAX_DRAWDOWN = 0.10       # 10% kill switch
THRESHOLDS = [0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.65, 0.70]
MIN_TRADES_FOR_SELECTION = 10


def load_split(name: str) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{name}.csv")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df.sort_values("timestamp").reset_index(drop=True)


def train_model(train: pd.DataFrame) -> Pipeline:
    model = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )
    model.fit(train[FEATURE_COLS], train[TARGET_COL])
    return model


def predict_up_probability(model: Pipeline, df: pd.DataFrame) -> np.ndarray:
    # predict_proba returns [P(down), P(up)]; we want P(up).
    return model.predict_proba(df[FEATURE_COLS])[:, 1]


def run_backtest(df: pd.DataFrame, probabilities: np.ndarray, threshold: float) -> dict:
    """Simple long-only 1-hour trade simulator with toy risk rules.

    Signal timing:
    - probability[i] is the model signal at close of candle i.
    - We act at the OPEN of candle i+1 (the next candle).
    - We exit at that candle's close, stop-loss, or take-profit.
    """
    df = df.reset_index(drop=True)
    equity = INITIAL_EQUITY
    peak_equity = equity
    killed = False
    trades: list[dict] = []
    equity_series: list[float] = [equity]

    for i in range(1, len(df)):
        # Max-drawdown kill switch: stop trading permanently if breached.
        if equity <= peak_equity * (1 - MAX_DRAWDOWN):
            killed = True

        if killed:
            equity_series.append(equity)
            continue

        signal_prob = float(probabilities[i - 1])
        if signal_prob >= threshold:
            entry_time = df.loc[i, "timestamp"]
            raw_entry = float(df.loc[i, "Open"])
            entry_price = raw_entry * (1 + SLIPPAGE_RATE)

            stop_price = entry_price * (1 - STOP_LOSS)
            take_price = entry_price * (1 + TAKE_PROFIT)
            low = float(df.loc[i, "Low"])
            high = float(df.loc[i, "High"])
            raw_exit = float(df.loc[i, "Close"])
            exit_reason = "close"

            # Conservative: if both stop and take could trigger, assume stop first.
            if low <= stop_price:
                raw_exit = stop_price
                exit_reason = "stop_loss"
            elif high >= take_price:
                raw_exit = take_price
                exit_reason = "take_profit"

            exit_price = raw_exit * (1 - SLIPPAGE_RATE)
            gross_return = (exit_price / entry_price) - 1
            net_return = gross_return - (2 * FEE_RATE)

            equity_before = equity
            equity *= 1 + net_return
            peak_equity = max(peak_equity, equity)

            trades.append(
                {
                    "timestamp": entry_time,
                    "exit_timestamp": df.loc[i, "timestamp"],
                    "signal_prob": signal_prob,
                    "threshold": threshold,
                    "entry_price": entry_price,
                    "exit_price": exit_price,
                    "exit_reason": exit_reason,
                    "gross_return": gross_return,
                    "net_return": net_return,
                    "equity_before": equity_before,
                    "equity_after": equity,
                }
            )

        equity_series.append(equity)

    equity_arr = np.array(equity_series, dtype=float)
    running_max = np.maximum.accumulate(equity_arr)
    drawdowns = (equity_arr - running_max) / running_max

    trades_df = pd.DataFrame(trades)
    trade_count = len(trades_df)
    if trade_count > 0:
        wins = trades_df["net_return"] > 0
        win_rate = float(wins.mean())
        dollar_pnl = trades_df["equity_before"] * trades_df["net_return"]
        gross_profit = float(dollar_pnl[dollar_pnl > 0].sum())
        gross_loss = float(abs(dollar_pnl[dollar_pnl < 0].sum()))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
        avg_trade_return = float(trades_df["net_return"].mean())
        fees_paid = float((trades_df["equity_before"] * 2 * FEE_RATE).sum())
    else:
        win_rate = 0.0
        profit_factor = 0.0
        avg_trade_return = 0.0
        fees_paid = 0.0

    final_equity = float(equity_arr[-1])
    total_return = (final_equity / INITIAL_EQUITY) - 1
    max_drawdown = float(drawdowns.min()) if len(drawdowns) else 0.0

    buy_hold_return = float((df["Close"].iloc[-1] / df["Open"].iloc[0]) - 1)
    buy_hold_equity = INITIAL_EQUITY * (df["Close"] / df["Open"].iloc[0])

    return {
        "trades": trades_df,
        "equity_series": equity_arr,
        "buy_hold_equity": buy_hold_equity,
        "killed": killed,
        "trade_count": trade_count,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "avg_trade_return": avg_trade_return,
        "fees_paid": fees_paid,
        "final_equity": final_equity,
        "total_return": total_return,
        "max_drawdown": max_drawdown,
        "buy_hold_return": buy_hold_return,
    }


def select_threshold(val_df: pd.DataFrame, val_probs: np.ndarray) -> tuple[float, pd.DataFrame]:
    rows = []
    for threshold in THRESHOLDS:
        result = run_backtest(val_df, val_probs, threshold)
        rows.append(
            {
                "threshold": threshold,
                "trades": result["trade_count"],
                "final_equity": result["final_equity"],
                "total_return": result["total_return"],
                "max_drawdown": result["max_drawdown"],
                "win_rate": result["win_rate"],
                "profit_factor": result["profit_factor"],
                "killed": result["killed"],
            }
        )

    table = pd.DataFrame(rows)
    eligible = table[table["trades"] >= MIN_TRADES_FOR_SELECTION]
    if not eligible.empty:
        best = eligible.sort_values("final_equity", ascending=False).iloc[0]
    else:
        # If nothing reaches the minimum, prefer the most active threshold.
        best = table.sort_values("trades", ascending=False).iloc[0]

    return float(best["threshold"]), table


def fmt_pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def fmt_money(x: float) -> str:
    return f"${x:,.2f}"


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    train = load_split("train")
    val = load_split("val")
    test = load_split("test")

    model = train_model(train)
    val_probs = predict_up_probability(model, val)
    test_probs = predict_up_probability(model, test)

    best_threshold, threshold_table = select_threshold(val, val_probs)
    test_result = run_backtest(test, test_probs, best_threshold)

    # Save audit log
    if not test_result["trades"].empty:
        test_result["trades"].to_csv(TRADES_PATH, index=False)

    # Equity chart
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(test["timestamp"], test_result["equity_series"], label="Toy strategy", linewidth=2)
    ax.plot(
        test["timestamp"],
        test_result["buy_hold_equity"],
        label="Buy & hold (raw)",
        linewidth=1.5,
        alpha=0.8,
    )
    ax.set_title("Step 6 - Toy paper-trading equity (test period)")
    ax.set_ylabel("Equity ($)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(CHART_PATH, dpi=150)
    plt.close(fig)

    # Report
    lines: list[str] = []
    lines.append("# Step 6 - Toy Rule Engine + Paper-Trading Backtest")
    lines.append("")
    lines.append("**Research / paper trading only. Not financial advice. No real trades.**")
    lines.append("")
    lines.append("## What this step is")
    lines.append("We turn model probabilities into a simulated trading loop with toy risk rules.")
    lines.append("This demonstrates the architecture: **model suggests, rules decide**.")
    lines.append("")
    lines.append("## Toy rules (demo only)")
    lines.append(f"- Long-only. Enter when P(up) >= threshold.")
    lines.append(f"- Hold for one candle, exit at close.")
    lines.append(f"- Stop-loss: {fmt_pct(STOP_LOSS)}; take-profit: {fmt_pct(TAKE_PROFIT)}.")
    lines.append(f"- Max drawdown kill switch: {fmt_pct(MAX_DRAWDOWN)}.")
    lines.append(f"- Fees: {FEE_RATE * 10000:.0f} bps per side; slippage: {SLIPPAGE_RATE * 10000:.0f} bps per side.")
    lines.append(f"- One position at a time. Initial equity: {fmt_money(INITIAL_EQUITY)}.")
    lines.append("")
    lines.append("## Threshold selection (validation only)")
    lines.append("We try thresholds on validation, then use the chosen threshold once on test.")
    lines.append("")
    lines.append("| Threshold | Trades | Final equity | Total return | Max DD | Win rate | Profit factor | Killed |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---|")
    for _, row in threshold_table.iterrows():
        lines.append(
            f"| {row['threshold']:.2f} | {int(row['trades'])} | {fmt_money(row['final_equity'])} | "
            f"{fmt_pct(row['total_return'])} | {fmt_pct(row['max_drawdown'])} | {fmt_pct(row['win_rate'])} | "
            f"{row['profit_factor']:.2f} | {bool(row['killed'])} |"
        )
    lines.append("")
    lines.append(f"**Chosen threshold:** `{best_threshold:.2f}`")
    lines.append("")
    lines.append("## Test results (future data, one run)")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Trades | {test_result['trade_count']} |")
    lines.append(f"| Final equity | {fmt_money(test_result['final_equity'])} |")
    lines.append(f"| Total return | {fmt_pct(test_result['total_return'])} |")
    lines.append(f"| Buy & hold (raw) | {fmt_pct(test_result['buy_hold_return'])} |")
    lines.append(f"| Max drawdown | {fmt_pct(test_result['max_drawdown'])} |")
    lines.append(f"| Win rate | {fmt_pct(test_result['win_rate'])} |")
    lines.append(f"| Profit factor | {test_result['profit_factor']:.2f} |")
    lines.append(f"| Avg trade return | {fmt_pct(test_result['avg_trade_return'])} |")
    lines.append(f"| Fees paid | {fmt_money(test_result['fees_paid'])} |")
    lines.append(f"| Kill switch triggered | {test_result['killed']} |")
    lines.append("")
    lines.append(f"![Equity curve](images/{CHART_PATH.name})")
    lines.append("")
    lines.append("## Audit log")
    if test_result["trades"].empty:
        lines.append("No trades met the rule. The rule engine protected capital by staying out. That is a valid outcome.")
    else:
        lines.append(f"Saved `{TRADES_PATH.as_posix()}` (gitignored). Sample:")
        lines.append("")
        sample = test_result["trades"].head(5).copy()
        sample["timestamp"] = sample["timestamp"].astype(str)
        lines.append("| Timestamp | P(up) | Entry | Exit | Reason | Net return | Equity after |")
        lines.append("|---|---:|---:|---:|---|---:|---:|")
        for _, row in sample.iterrows():
            lines.append(
                f"| {row['timestamp']} | {row['signal_prob']:.3f} | {row['entry_price']:,.2f} | "
                f"{row['exit_price']:,.2f} | {row['exit_reason']} | {fmt_pct(row['net_return'])} | "
                f"{fmt_money(row['equity_after'])} |"
            )
    lines.append("")
    lines.append("## Honest interpretation")
    lines.append("- This is a **toy demo**, not a profitable strategy.")
    lines.append("- The model is near coin-flip on 1h direction; fees/slippage can erase small edges.")
    lines.append("- The real value is the **system**: rule gating, risk limits, audit logs, and reproducible evaluation.")
    lines.append("- If the strategy underperforms buy & hold or has no trades, that is still a useful, honest result.")
    lines.append("")
    lines.append("## Skills demonstrated")
    lines.append("Model serving logic, rule-based risk controls, backtesting with costs, equity/drawdown metrics, audit logging, and paper-trading simulation.")
    lines.append("")
    lines.append("## Next step")
    lines.append("Expose the model + toy rules through a FastAPI service, then add a simple dashboard and walk-forward evaluation.")
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"Wrote {REPORT_PATH}")
    print(f"Wrote {CHART_PATH}")
    if not test_result["trades"].empty:
        print(f"Wrote {TRADES_PATH}")
    print(
        f"Chosen threshold: {best_threshold:.2f} | "
        f"trades: {test_result['trade_count']} | "
        f"return: {fmt_pct(test_result['total_return'])} | "
        f"max DD: {fmt_pct(test_result['max_drawdown'])} | "
        f"kill: {test_result['killed']}"
    )


if __name__ == "__main__":
    main()
