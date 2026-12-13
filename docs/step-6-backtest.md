# Step 6 - Toy Rule Engine + Paper-Trading Backtest

**Research / paper trading only. Not financial advice. No real trades.**

## What this step is
We turn model probabilities into a simulated trading loop with toy risk rules.
This demonstrates the architecture: **model suggests, rules decide**.

## Toy rules (demo only)
- Long-only. Enter when P(up) >= threshold.
- Hold for one candle, exit at close.
- Stop-loss: 1.00%; take-profit: 2.00%.
- Max drawdown kill switch: 10.00%.
- Fees: 10 bps per side; slippage: 5 bps per side.
- One position at a time. Initial equity: $10,000.00.

## Threshold selection (validation only)
We try thresholds on validation, then use the chosen threshold once on test.

| Threshold | Trades | Final equity | Total return | Max DD | Win rate | Profit factor | Killed |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0.50 | 33 | $8,981.55 | -10.18% | -10.18% | 21.21% | 0.07 | True |
| 0.52 | 42 | $8,954.74 | -10.45% | -10.45% | 23.81% | 0.14 | True |
| 0.54 | 32 | $8,949.49 | -10.51% | -10.51% | 12.50% | 0.07 | True |
| 0.56 | 46 | $9,367.41 | -6.33% | -9.08% | 32.61% | 0.62 | False |
| 0.58 | 21 | $9,797.94 | -2.02% | -5.53% | 38.10% | 0.78 | False |
| 0.60 | 8 | $9,989.00 | -0.11% | -2.54% | 50.00% | 0.97 | False |
| 0.62 | 5 | $10,097.76 | 0.98% | -1.25% | 60.00% | 1.44 | False |
| 0.65 | 2 | $10,076.36 | 0.76% | -0.97% | 50.00% | 1.79 | False |
| 0.70 | 1 | $10,174.90 | 1.75% | 0.00% | 100.00% | inf | False |

**Chosen threshold:** `0.58`

## Test results (future data, one run)

| Metric | Value |
|---|---:|
| Trades | 23 |
| Final equity | $8,960.50 |
| Total return | -10.39% |
| Buy & hold (raw) | -35.63% |
| Max drawdown | -10.39% |
| Win rate | 26.09% |
| Profit factor | 0.26 |
| Avg trade return | -0.47% |
| Fees paid | $436.42 |
| Kill switch triggered | True |

![Equity curve](images/step-6-equity-curve.png)

## Audit log
Saved `data/processed/toy_trades_test.csv` (gitignored). Sample:

| Timestamp | P(up) | Entry | Exit | Reason | Net return | Equity after |
|---|---:|---:|---:|---|---:|---:|
| 2026-08-28 17:00:00+00:00 | 0.580 | 77,825.60 | 77,862.29 | close | -0.15% | $9,984.71 |
| 2026-09-15 19:00:00+00:00 | 0.593 | 75,974.76 | 76,086.63 | close | -0.05% | $9,979.45 |
| 2026-09-23 15:00:00+00:00 | 0.582 | 84,563.62 | 83,959.88 | close | -0.91% | $9,888.24 |
| 2026-10-08 16:00:00+00:00 | 0.588 | 80,977.02 | 80,845.95 | close | -0.36% | $9,852.46 |
| 2026-10-29 21:00:00+00:00 | 0.623 | 78,617.90 | 78,845.57 | close | 0.09% | $9,861.28 |

## Honest interpretation
- This is a **toy demo**, not a profitable strategy.
- The model is near coin-flip on 1h direction; fees/slippage can erase small edges.
- The real value is the **system**: rule gating, risk limits, audit logs, and reproducible evaluation.
- If the strategy underperforms buy & hold or has no trades, that is still a useful, honest result.

## Skills demonstrated
Model serving logic, rule-based risk controls, backtesting with costs, equity/drawdown metrics, audit logging, and paper-trading simulation.

## Next step
Expose the model + toy rules through a FastAPI service, then add a simple dashboard and walk-forward evaluation.