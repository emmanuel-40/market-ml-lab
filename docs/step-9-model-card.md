# Step 9 — Model Card

**Research / paper trading only. Not financial advice. No real orders are placed.**

This is a model card for the public demo model that powers the dashboard. It
follows the spirit of the standard model-card format: what the model is for,
what data it saw, how it scored, and — most importantly — why it should not be
trusted with money.

| Field | Value |
|---|---|
| Model | Logistic regression on 11 engineered features |
| Task | Binary classification: will BTC-USD close the next 1-hour candle higher? |
| Asset / timeframe | BTC-USD, 1 hour |
| Snapshot | `demo_1h` (frozen 2026-12-13) |
| Code version | `app` 0.2.0 / Step 9 |
| Status | Educational demo. Not production trading software. |

## 1. Intended use

**Primary use**

- Demonstrate a complete, reproducible research pipeline: data → features →
  model → deterministic rules → paper trades → API → dashboard.
- Provide a live API and dashboard for portfolio review and teaching.
- Show honest evaluation, including a losing result after costs.

**Intended users**

- Learners and reviewers interested in ML engineering, backend engineering,
  and quantitative research hygiene.
- The project author, as a portfolio piece and a base for further research.

**Out of scope**

- Live trading, order execution, or connecting to an exchange.
- Investment advice, price predictions, or a "buy" signal.
- Risk management for real capital.
- Other assets, exchanges, or timeframes without retraining and revalidation.
- Any decision where a wrong prediction causes financial loss.

## 2. Model details

```text
Raw candle (OHLCV)
   ↓ 11 past-only features
StandardScaler
   ↓
LogisticRegression(max_iter=1000, random_state=42)
   ↓ P(next hour up)
Rule engine: trade only if P >= 0.58, with stop, target and kill switch
```

| Item | Value |
|---|---|
| Estimator | `sklearn.linear_model.LogisticRegression` |
| Preprocessing | `StandardScaler` (fit on train only) |
| Hyperparameters | library defaults except `max_iter=1000`; no class weighting |
| Output | probability in `[0, 1]`, then a hard 0/1 label at 0.50 |
| Trading threshold | `0.58`, selected on the **validation** split only |
| Training script | `scripts/train_baseline.py` |
| Rule engine | `scripts/backtest_toy.py` |
| Snapshot exporter | `scripts/export_demo.py` |

The model is deliberately simple. The portfolio point is the system around it,
not the model's capacity.

## 3. Data

| Item | Value |
|---|---|
| Source | `yfinance`, `BTC-USD` hourly candles |
| Raw period | 2024-12-10 → 2026-12-09 |
| Raw rows | 17,329 |
| Usable rows | 17,257 after rolling warm-up and dropping the final unlabeled row |
| Features | 11: `ret_1h/3h/6h/24h`, `vol_12h/24h`, `ma_ratio_24h/72h`, `hl_range`, `oc_return`, `volume_change` |
| Label | `target_up_next_1h = 1` if next hour's close > current close |
| Leakage control | every feature uses only the current or past candles; the label uses the next candle |
| Split | chronological 70% / 15% / 15%, no shuffling |

| Split | Rows | Start (UTC) | End (UTC) |
|---|---:|---|---|
| Train | 12,079 | 2024-12-12 23:00 | 2026-05-07 05:00 |
| Validation | 2,589 | 2026-05-07 06:00 | 2026-08-24 00:00 |
| Test | 2,589 | 2026-08-24 01:00 | 2026-12-09 21:00 |

Known data quirks:

- Many source candles report `Volume = 0`. `volume_change` therefore treats a
  zero previous volume as `0.0` instead of producing an infinite value. Volume
  is a weak feature here and should not be trusted.
- Only about two years of hourly history is used. That covers a small number of
  market regimes, so results may not generalise.
- The test set was evaluated **once** for the reported result. Any further
  tuning should use walk-forward validation, not repeated test-set peeking.

## 4. Evaluation

### 4.1 Classification (test set unless stated)

| Model | Split | Accuracy | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|
| Logistic regression | train | 52.18% | 52.34% | 59.80% | 55.82% |
| Logistic regression | validation | 51.68% | 50.73% | 62.56% | 56.03% |
| Logistic regression | test | **50.37%** | 49.41% | 62.56% | 55.21% |
| Random forest | train | 59.73% | 58.80% | 67.80% | 62.98% |
| Random forest | validation | 50.83% | 50.03% | 60.83% | 54.91% |
| Random forest | test | 49.36% | 48.59% | 61.22% | 54.18% |
| Majority class | test | 48.90% | 48.90% | 100.00% | 65.68% |

Random forest (`n_estimators=300`, `max_depth=6`, `min_samples_leaf=50`)
overfits: it drops from 59.73% on train to 49.36% on test and does not beat the
logistic baseline. The test set is 48.90% "up" hours, so 50.37% accuracy is a
very small edge — well within the noise of a 2,589-row sample.

### 4.2 Threshold selection (validation only)

| Threshold | Trades | Return | Max DD | Win rate | Profit factor | Killed |
|---:|---:|---:|---:|---:|---:|---|
| 0.56 | 46 | -6.33% | -9.08% | 32.61% | 0.62 | False |
| **0.58** | **21** | **-2.02%** | **-5.53%** | **38.10%** | **0.78** | **False** |
| 0.60 | 8 | -0.11% | -2.54% | 50.00% | 0.97 | False |
| 0.62 | 5 | 0.98% | -1.25% | 60.00% | 1.44 | False |

`0.58` was chosen because it kept a meaningful number of trades relative to the
higher thresholds, which win more often but trade only a handful of times. This
is a judgement call made on validation data, not evidence of a durable edge.

### 4.3 Paper-trading backtest (test set, one run)

| Metric | Value |
|---|---:|
| Trades | 23 |
| Wins / losses | 6 / 17 |
| Win rate | 26.09% |
| Final equity | $8,960.50 |
| Total return | -10.39% |
| Buy & hold | -35.63% |
| Max drawdown | -10.39% |
| Profit factor | 0.26 |
| Average trade return | -0.47% |
| Fees paid | $436.42 |
| Kill switch | Triggered at 10% drawdown |

### 4.4 How the simulated trades work

- Signal at the **close** of candle `i`; entry at the **open** of candle `i+1`.
- Exit at that candle's close, the stop, or the target — whichever comes first.
- If both the 1% stop and the 2% target are touched inside the same candle, the
  stop is assumed first (conservative).
- Costs: 10 bps fee per side + 5 bps slippage per side.
- One position at a time, long only, no leverage.
- Trading stops permanently once equity is 10% below its peak.

### 4.5 Metric definitions

| Metric | Definition |
|---|---|
| Win rate | trades with `net_return > 0` ÷ total trades |
| Profit factor | gross profit ÷ gross loss (in dollars); `null` when there are no losses |
| Max drawdown | worst peak-to-trough decline of the strategy equity curve |
| Net return | gross return minus fees and slippage |
| Buy & hold | the same capital held in BTC over the test window |

The API recomputes all of these from the trade log and equity curve on load, and
flags any mismatch with the values stored in the snapshot.

## 5. Interpretation

The model is close to a coin flip on hourly direction. Its 50.37% test accuracy
is not enough to overcome roughly 0.3% of round-trip costs, which is why the
paper backtest loses money even though it beats buy & hold.

The 26.09% win rate with only 23 trades is a small sample: a handful of trades
would move it by several percentage points. Read it as "this is what happened
on one test window", not "this is the expected long-run win rate".

The honest conclusion is that the **engineering** works and the **edge does
not**. That is the intended lesson of the project.

## 6. Limitations and risks

- **Weak signal.** Accuracy is within ~1.5 points of the majority baseline.
- **Small test sample.** 23 trades cannot distinguish skill from luck.
- **Single market window.** ~2 years of data, one asset, one timeframe.
- **Cost sensitivity.** Fees and slippage are a large fraction of the average
  edge; small changes in assumptions move the result.
- **Threshold selection.** Choosing 0.58 on validation reuses information; the
  test result is not a fully independent confirmation of that choice.
- **No walk-forward test.** The pipeline uses a single chronological split.
- **Uncalibrated probabilities.** The threshold is applied to raw logistic
  probabilities; no calibration curve was fitted.
- **Simplified execution.** Same-candle exits, constant slippage, no order-book
  or liquidity modelling, no funding costs.
- **Volume quality.** Most source candles have zero volume.
- **Frozen snapshot.** The demo does not retrain or update automatically.
- **No drift monitoring.** A live system would need data-quality checks,
  retraining policy, and out-of-sample monitoring.

## 7. Ethical and legal notes

- This is not financial advice and must not be presented as a profitable
  strategy or a trading recommendation.
- No real orders are placed; the service is read-only and stateless.
- No personal data is collected, and there is no login or user account.
- Respect the market-data provider's terms if you redistribute data.
- If this work is shown publicly, results should be accompanied by the losing
  backtest and the limitations above, not cherry-picked wins.

## 8. Maintenance

| Concern | Current behaviour |
|---|---|
| Retraining | Manual, via `scripts/train_baseline.py` |
| Snapshot refresh | Manual, via `scripts/export_demo.py` |
| Drift detection | None |
| Integrity monitoring | Recompute-on-load + `integrity` block in the API |
| Availability | `/healthz` liveness and `/readyz` readiness probes |
| Versioning | Snapshot `generated_at` + API version + this card |

Any future improvement should be validated with walk-forward analysis on data
the model has never seen, with costs included, before it is described as an
improvement.

## 9. Reproduce

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python scripts/download_data.py
python scripts/make_features.py
python scripts/train_baseline.py
python scripts/train_random_forest.py
python scripts/backtest_toy.py
python scripts/export_demo.py

uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000> for the dashboard and `/docs` for the API.

## 10. Card changelog

| Date | Change |
|---|---|
| 2026-12-13 | Initial card for the public `demo_1h` snapshot (backend 0.2.0) |
