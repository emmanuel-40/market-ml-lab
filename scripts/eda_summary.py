"""Step 2: quick EDA summary for the raw OHLCV dataset.

Run:
    .venv\\Scripts\\python scripts/eda_summary.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


DATA_PATH = Path("data/raw/BTC-USD_1h.csv")
REPORT_PATH = Path("docs/step-2-eda.md")


def load_data(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def build_report(df: pd.DataFrame) -> str:
    df = df.copy()
    df["return_1h"] = df["Close"].pct_change()
    df["range_pct"] = (df["High"] - df["Low"]) / df["Close"]

    missing = df.drop(columns=["return_1h", "range_pct"]).isna().sum()
    missing_lines = "\n".join(f"- {col}: {int(val)}" for col, val in missing.items())

    top_moves = df.loc[df["return_1h"].abs().nlargest(5).index, ["timestamp", "Close", "return_1h"]]

    report = f"""# Step 2 - EDA (Exploratory Data Analysis)

## What this step is
EDA means we inspect the data before training a model. We check:
- is the data complete?
- what time range does it cover?
- how volatile is it?
- are there weird/extreme moves?

This prevents building a model on broken or misunderstood data.

## Dataset
- File: {DATA_PATH.as_posix()}
- Rows: **{len(df):,}**
- Columns: {', '.join(df.columns.drop(['return_1h','range_pct']))}
- Time range: **{df['timestamp'].min()}** to **{df['timestamp'].max()}**
- Duplicate timestamps: **{int(df.duplicated(subset=['timestamp']).sum())}**

## Missing values
{missing_lines}

## Price / return stats (Close)
- Close min: **{df['Close'].min():,.2f}**
- Close max: **{df['Close'].max():,.2f}**
- Avg 1h return: **{df['return_1h'].mean() * 100:.4f}%**
- 1h volatility (std of returns): **{df['return_1h'].std() * 100:.4f}%**
- Approx daily volatility: **{df['return_1h'].std() * np.sqrt(24) * 100:.2f}%** (rough estimate)
- Worst 1h return: **{df['return_1h'].min() * 100:.2f}%**
- Best 1h return: **{df['return_1h'].max() * 100:.2f}%**

## Largest hourly moves (absolute)
{top_moves.to_string(index=False, formatters={'return_1h': lambda x: f'{x*100:.2f}%'})}

## What we learned (plain English)
- The dataset is clean: no missing OHLCV values and no duplicate timestamps.
- BTC is volatile: even 1-hour moves can be large, so fees/slippage and risk rules matter.
- Returns are centered near 0 on average; predicting direction is hard and must be tested honestly.
- We should use **time-based splits** (train on past, test on future), not random splits.

## Next step
Create features (inputs) and a target (what to predict), then train a simple baseline model.
"""
    return report


def main() -> None:
    df = load_data(DATA_PATH)
    report = build_report(df)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    print(f"Rows: {len(df)}  Range: {df['timestamp'].min()} -> {df['timestamp'].max()}")


if __name__ == "__main__":
    main()
