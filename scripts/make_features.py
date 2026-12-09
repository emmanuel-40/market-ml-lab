"""Step 3: build features + target and make a time-based train/val/test split.

Run:
    .venv\\Scripts\\python scripts/make_features.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

RAW_PATH = Path("data/raw/BTC-USD_1h.csv")
PROCESSED_DIR = Path("data/processed")
REPORT_PATH = Path("docs/step-3-features.md")


def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    # Past returns (how price changed over recent windows)
    out["ret_1h"] = out["Close"].pct_change(1)
    out["ret_3h"] = out["Close"].pct_change(3)
    out["ret_6h"] = out["Close"].pct_change(6)
    out["ret_24h"] = out["Close"].pct_change(24)

    # Volatility (how wildly price moved recently)
    out["vol_12h"] = out["ret_1h"].rolling(12).std()
    out["vol_24h"] = out["ret_1h"].rolling(24).std()

    # Trend / position relative to recent average
    out["ma_ratio_24h"] = out["Close"] / out["Close"].rolling(24).mean() - 1
    out["ma_ratio_72h"] = out["Close"] / out["Close"].rolling(72).mean() - 1

    # Candle shape features
    out["hl_range"] = (out["High"] - out["Low"]) / out["Close"]
    out["oc_return"] = (out["Close"] - out["Open"]) / out["Open"]

    # Volume change (handle zero-volume candles safely).
    # Many BTC rows from this source have Volume=0; when previous volume is 0,
    # % change is undefined. We set it to 0.0 to avoid dropping most of the dataset.
    prev_vol = out["Volume"].shift(1)
    out["volume_change"] = np.where(prev_vol > 0, (out["Volume"] - prev_vol) / prev_vol, 0.0)
    out["volume_change"] = pd.Series(out["volume_change"], index=out.index).replace([np.inf, -np.inf], 0.0)

    # Target: 1 if NEXT hour's close is higher than current close, else 0.
    # shift(-1) looks at the next row; this is the label we want to predict.
    out["target_up_next_1h"] = (out["Close"].shift(-1) > out["Close"]).astype(float)
    # Last row has no next candle; mark as NaN so it gets dropped.
    out.loc[out.index[-1], "target_up_next_1h"] = np.nan

    return out


def time_split(df: pd.DataFrame, train_frac: float = 0.7, val_frac: float = 0.15):
    n = len(df)
    train_end = int(n * train_frac)
    val_end = int(n * (train_frac + val_frac))
    train = df.iloc[:train_end].copy()
    val = df.iloc[train_end:val_end].copy()
    test = df.iloc[val_end:].copy()
    return train, val, test


def main() -> None:
    raw = load_raw(RAW_PATH)
    feat = make_features(raw)

    feature_cols = [
        "ret_1h", "ret_3h", "ret_6h", "ret_24h",
        "vol_12h", "vol_24h",
        "ma_ratio_24h", "ma_ratio_72h",
        "hl_range", "oc_return", "volume_change",
    ]
    target_col = "target_up_next_1h"

    # Drop rows where features/target are unknown (rolling warmup + last row)
    model_df = feat.dropna(subset=feature_cols + [target_col]).copy()
    model_df[target_col] = model_df[target_col].astype(int)

    train, val, test = time_split(model_df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    model_df.to_csv(PROCESSED_DIR / "btc_1h_features.csv", index=False)
    train.to_csv(PROCESSED_DIR / "train.csv", index=False)
    val.to_csv(PROCESSED_DIR / "val.csv", index=False)
    test.to_csv(PROCESSED_DIR / "test.csv", index=False)

    def pct_up(s: pd.Series) -> float:
        return float(s.mean() * 100)

    report = f"""# Step 3 - Features and Target (time-based split)

## What this step is
We turn raw candles into:
- **features** (inputs the model can learn from), and
- a **target** (the answer we want to predict).

Then we split data by time (past -> future) so evaluation is honest.

## Target (what we predict)
- 	arget_up_next_1h = 1 if next hour Close > current Close, else 0.
- This is a **narrow** question: short-term direction, not "know the whole market".

## Features (inputs)
| Feature | Plain meaning |
|---|---|
| et_1h/3h/6h/24h | Recent price % changes |
| ol_12h/24h | Recent volatility (how jumpy returns were) |
| ma_ratio_24h/72h | Price vs recent average (trend/position) |
| hl_range | Candle range (High-Low) relative to Close |
| oc_return | Candle body move (Open->Close) |
| olume_change | Volume % change vs previous candle |

All features use only current/past candles. The target uses the next candle only as the label.

## Rows after feature warmup / cleaning
- Raw rows: **{len(raw):,}**
- Usable rows (after rolling warmup + dropping last unknown target): **{len(model_df):,}**

## Time split (no random shuffle)
| Split | Rows | Start | End | % Up target |
|---|---:|---|---|---:|
| Train | {len(train):,} | {train['timestamp'].min()} | {train['timestamp'].max()} | {pct_up(train[target_col]):.2f}% |
| Val   | {len(val):,} | {val['timestamp'].min()} | {val['timestamp'].max()} | {pct_up(val[target_col]):.2f}% |
| Test  | {len(test):,} | {test['timestamp'].min()} | {test['timestamp'].max()} | {pct_up(test[target_col]):.2f}% |

## Why time split matters
Markets change over time. Random split would mix future data into training (leakage) and give fake-good results.
We train on the past and test on the future to simulate real use.

## Files created (local, gitignored)
- data/processed/btc_1h_features.csv
- data/processed/train.csv
- data/processed/val.csv
- data/processed/test.csv

## Next step
Train a simple baseline model (logistic regression) and compare to naive baselines.
"""
    REPORT_PATH.write_text(report, encoding="utf-8")

    print(f"Raw rows: {len(raw)}")
    print(f"Usable rows: {len(model_df)}")
    print(f"Train/Val/Test: {len(train)}/{len(val)}/{len(test)}")
    print(f"Target up % train/val/test: {pct_up(train[target_col]):.2f}/{pct_up(val[target_col]):.2f}/{pct_up(test[target_col]):.2f}")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
