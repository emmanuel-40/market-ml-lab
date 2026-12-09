# Step 5 - Random Forest (stronger model) vs Baseline

## What this step is
We try a stronger model (Random Forest) and compare it fairly to logistic regression.
We also check train vs val vs test to see if the model is overfitting.

## Plain English
- **Logistic regression** learns a simple weighted formula.
- **Random Forest** combines many decision trees; it can learn more complex patterns.
- More complex does NOT always mean better. If it memorizes training data, it fails on future data (overfitting).

## Results
| Model | Split | Accuracy | Precision | Recall | F1 | Confusion Matrix [tn, fp], [fn, tp] |
|---|---|---:|---:|---:|---:|---|
| logistic_regression | train | 52.18% | 52.34% | 59.80% | 55.82% | [[2654, 3323], [2453, 3649]] |
| logistic_regression | val | 51.68% | 50.73% | 62.56% | 56.03% | [[541, 774], [477, 797]] |
| logistic_regression | test | 50.37% | 49.41% | 62.56% | 55.21% | [[512, 811], [474, 792]] |
| random_forest | train | 59.73% | 58.80% | 67.80% | 62.98% | [[3078, 2899], [1965, 4137]] |
| random_forest | val | 50.83% | 50.03% | 60.83% | 54.91% | [[541, 774], [499, 775]] |
| random_forest | test | 49.36% | 48.59% | 61.22% | 54.18% | [[503, 820], [491, 775]] |
| majority_train_class | test | 48.90% | 48.90% | 100.00% | 65.68% | [[0, 1323], [0, 1266]] |

## Random Forest feature importances
Higher = the model used this feature more when making splits (not the same as causal effect).

| Feature | Importance |
|---|---:|
| ret_3h | 0.1235 |
| ret_24h | 0.1136 |
| ret_6h | 0.1084 |
| ma_ratio_72h | 0.1002 |
| ma_ratio_24h | 0.0971 |
| hl_range | 0.0971 |
| ret_1h | 0.0940 |
| oc_return | 0.0817 |
| vol_24h | 0.0726 |
| vol_12h | 0.0718 |
| volume_change | 0.0401 |

## Interpretation
- Compare **train vs test**: a big gap means overfitting (memorization).
- Compare **test vs majority baseline**: real value only if it beats simple guesses on unseen future data.
- If both models are near ~50%, this feature/target setup has weak short-term signal. That's a normal, honest result.
- 'Stronger model' does not mean 'understands market'. It means more capacity to fit patterns; we must verify on future data.

## Artifacts
- Local model saved: data/processed/random_forest.joblib (gitignored)

## Next step
Add a walk-forward/backtest-style evaluation with trading costs/slippage and a toy rule gate (paper-trading simulation). This shows real ML + trading-system thinking.