# Step 3 - Features and Target (time-based split)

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
| 
et_1h/3h/6h/24h | Recent price % changes |
| ol_12h/24h | Recent volatility (how jumpy returns were) |
| ma_ratio_24h/72h | Price vs recent average (trend/position) |
| hl_range | Candle range (High-Low) relative to Close |
| oc_return | Candle body move (Open->Close) |
| olume_change | Volume % change vs previous candle |

All features use only current/past candles. The target uses the next candle only as the label.

## Rows after feature warmup / cleaning
- Raw rows: **17,329**
- Usable rows (after rolling warmup + dropping last unknown target): **17,257**

## Time split (no random shuffle)
| Split | Rows | Start | End | % Up target |
|---|---:|---|---|---:|
| Train | 12,079 | 2024-12-12 23:00:00+00:00 | 2026-05-07 05:00:00+00:00 | 50.52% |
| Val   | 2,589 | 2026-05-07 06:00:00+00:00 | 2026-08-24 00:00:00+00:00 | 49.21% |
| Test  | 2,589 | 2026-08-24 01:00:00+00:00 | 2026-12-09 21:00:00+00:00 | 48.90% |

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
