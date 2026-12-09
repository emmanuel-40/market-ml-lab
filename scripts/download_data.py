"""Download OHLCV market data for the Market ML Lab project.

Usage:
    python scripts/download_data.py --symbol BTC-USD --interval 1h --period 730d
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import yfinance as yf


def download_ohlcv(symbol: str, interval: str, period: str) -> pd.DataFrame:
    """Download OHLCV candles from Yahoo Finance."""
    df = yf.download(
        symbol,
        interval=interval,
        period=period,
        auto_adjust=False,
        progress=False,
    )
    if df.empty:
        raise ValueError(f"No data returned for symbol={symbol} interval={interval} period={period}")

    # yfinance can return MultiIndex columns for single symbols; flatten them.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] for col in df.columns]

    df = df.reset_index()
    # Normalize timestamp column name across intervals.
    if "Datetime" in df.columns:
        df = df.rename(columns={"Datetime": "timestamp"})
    elif "Date" in df.columns:
        df = df.rename(columns={"Date": "timestamp"})

    df["symbol"] = symbol
    df["interval"] = interval
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Download OHLCV market data.")
    parser.add_argument("--symbol", default="BTC-USD", help="Ticker symbol (e.g. BTC-USD, AAPL)")
    parser.add_argument("--interval", default="1h", help="Candle interval (e.g. 15m, 30m, 1h, 1d)")
    parser.add_argument("--period", default="730d", help="History period (e.g. 60d, 730d, max)")
    parser.add_argument(
        "--out",
        default=None,
        help="Output CSV path. Default: data/raw/<symbol>_<interval>.csv",
    )
    args = parser.parse_args()

    df = download_ohlcv(args.symbol, args.interval, args.period)

    out_path = Path(args.out) if args.out else Path("data/raw") / f"{args.symbol.replace('/', '-')}_{args.interval}.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)

    print(f"Saved {len(df)} rows to {out_path}")
    print(df.head().to_string(index=False))


if __name__ == "__main__":
    main()
