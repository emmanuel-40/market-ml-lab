# Step 1 - Data download (done)

## Goal
Get historical market candles (OHLCV) so we can analyze the market and train a baseline model later.

## What was added
- equirements.txt - Python libraries we need (data, ML, notebooks, API later).
- scripts/download_data.py - script that downloads OHLCV candles and saves them to data/raw/.

## OHLCV (plain English)
Each candle row contains:
- Open: price at start of candle
- High: highest price during candle
- Low: lowest price during candle
- Close: price at end of candle
- Volume: how much traded

## How to run locally
`ash
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
python scripts/download_data.py --symbol BTC-USD --interval 1h --period 730d
`

Output is saved as data/raw/BTC-USD_1h.csv (ignored by git).

## Why this is important for AI/ML
- This is the raw data foundation.
- We will use **closed candles** later to avoid lookahead bias (using future info by accident).
- Next step: EDA notebook (explore data, returns, volatility, missing values).
