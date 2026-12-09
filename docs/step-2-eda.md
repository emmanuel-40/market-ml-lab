# Step 2 - EDA (Exploratory Data Analysis)

## What this step is
EDA means we inspect the data before training a model. We check:
- is the data complete?
- what time range does it cover?
- how volatile is it?
- are there weird/extreme moves?

This prevents building a model on broken or misunderstood data.

## Dataset
- File: data/raw/BTC-USD_1h.csv
- Rows: **17,329**
- Columns: timestamp, Adj Close, Close, High, Low, Open, Volume, symbol, interval
- Time range: **2024-12-10 00:00:00+00:00** to **2026-12-09 22:00:00+00:00**
- Duplicate timestamps: **0**

## Missing values
- timestamp: 0
- Adj Close: 0
- Close: 0
- High: 0
- Low: 0
- Open: 0
- Volume: 0
- symbol: 0
- interval: 0

## Price / return stats (Close)
- Close min: **41,257.02**
- Close max: **126,149.02**
- Avg 1h return: **-0.0026%**
- 1h volatility (std of returns): **0.4989%**
- Approx daily volatility: **2.44%** (rough estimate)
- Worst 1h return: **-13.07%**
- Best 1h return: **5.08%**

## Largest hourly moves (absolute)
                timestamp        Close return_1h
2025-11-21 10:00:00+00:00 82639.757812   -13.07%
2026-12-03 09:00:00+00:00 52895.261719    -5.20%
2025-04-09 17:00:00+00:00 82134.929688     5.08%
2026-06-25 13:00:00+00:00 58052.000000    -5.04%
2026-12-05 12:00:00+00:00 41257.019531    -4.98%

## What we learned (plain English)
- The dataset is clean: no missing OHLCV values and no duplicate timestamps.
- BTC is volatile: even 1-hour moves can be large, so fees/slippage and risk rules matter.
- Returns are centered near 0 on average; predicting direction is hard and must be tested honestly.
- We should use **time-based splits** (train on past, test on future), not random splits.

## Next step
Create features (inputs) and a target (what to predict), then train a simple baseline model.
