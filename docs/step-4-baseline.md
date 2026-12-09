# Step 4 - Baseline Model (Logistic Regression)

## What this step is
We train a simple ML model to predict 	arget_up_next_1h (will next hour close be higher?).
We compare it to naive baselines to see if it adds real signal.

## Data
- Train rows: **12,079** (2024-12-12 23:00:00+00:00 -> 2026-05-07 05:00:00+00:00)
- Val rows:   **2,589** (2026-05-07 06:00:00+00:00 -> 2026-08-24 00:00:00+00:00)
- Test rows:  **2,589** (2026-08-24 01:00:00+00:00 -> 2026-12-09 21:00:00+00:00)
- Features: ret_1h, ret_3h, ret_6h, ret_24h, vol_12h, vol_24h, ma_ratio_24h, ma_ratio_72h, hl_range, oc_return, volume_change

## Results (test set, unless noted)
| Model | Accuracy | Precision | Recall | F1 | Confusion Matrix [tn, fp], [fn, tp] |
|---|---:|---:|---:|---:|---|
| always_up | 48.90% | 48.90% | 100.00% | 65.68% | [[0, 1323], [0, 1266]] |
| always_down | 51.10% | 0.00% | 0.00% | 0.00% | [[1323, 0], [1266, 0]] |
| majority_train_class | 48.90% | 48.90% | 100.00% | 65.68% | [[0, 1323], [0, 1266]] |
| last_return_up | 48.28% | 47.11% | 47.08% | 47.10% | [[654, 669], [670, 596]] |
| logistic_regression_val | 51.68% | 50.73% | 62.56% | 56.03% | [[541, 774], [477, 797]] |
| logistic_regression_test | 50.37% | 49.41% | 62.56% | 55.21% | [[512, 811], [474, 792]] |

## Model coefficients (logistic regression)
Bigger absolute value = stronger influence. Positive = pushes toward UP prediction.

| Feature | Coefficient |
|---|---:|
| ret_24h | -0.0963 |
| oc_return | -0.0513 |
| volume_change | 0.0480 |
| ret_3h | -0.0337 |
| ma_ratio_72h | 0.0253 |
| hl_range | 0.0243 |
| ret_1h | 0.0235 |
| ma_ratio_24h | 0.0179 |
| ret_6h | -0.0152 |
| vol_12h | -0.0073 |
| vol_24h | -0.0007 |

## Plain-English interpretation
- **Accuracy ~50%** means near coin-flip for this hard short-term task.
- A model is only useful if it beats naive baselines on the **test (future)** set and stays stable after fees/slippage.
- Logistic regression is a simple, interpretable baseline. Next we can try stronger models (e.g., RandomForest/XGBoost) and better features.
- This does NOT mean the model 'understands the market'; it only shows whether this feature set has predictive signal on unseen data.

## Artifacts
- Local model saved: data/processed/baseline_logreg.joblib (gitignored)

## Next step
Try a stronger model (tree-based), tune carefully on validation only, then evaluate on test with walk-forward/backtest mindset.