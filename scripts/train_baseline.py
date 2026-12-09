"""Step 4: train a baseline model and compare to naive baselines.

Run:
    .venv\\Scripts\\python scripts/train_baseline.py
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path("data/processed")
REPORT_PATH = Path("docs/step-4-baseline.md")
MODEL_PATH = Path("data/processed/baseline_logreg.joblib")

FEATURE_COLS = [
    "ret_1h",
    "ret_3h",
    "ret_6h",
    "ret_24h",
    "vol_12h",
    "vol_24h",
    "ma_ratio_24h",
    "ma_ratio_72h",
    "hl_range",
    "oc_return",
    "volume_change",
]
TARGET_COL = "target_up_next_1h"


def load_split(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / f"{name}.csv")


def evaluate(y_true, y_pred) -> dict:
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
    }


def fmt_pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def main() -> None:
    train = load_split("train")
    val = load_split("val")
    test = load_split("test")

    X_train, y_train = train[FEATURE_COLS], train[TARGET_COL]
    X_val, y_val = val[FEATURE_COLS], val[TARGET_COL]
    X_test, y_test = test[FEATURE_COLS], test[TARGET_COL]

    # Naive baselines (simple rules, no ML training)
    majority_class = int(y_train.mean() >= 0.5)  # most common class in train
    baselines = {
        "always_up": [1] * len(test),
        "always_down": [0] * len(test),
        "majority_train_class": [majority_class] * len(test),
        # Momentum-like naive rule: if last 1h return was positive, predict up.
        "last_return_up": (test["ret_1h"] > 0).astype(int).tolist(),
    }

    results = {}
    for name, preds in baselines.items():
        results[name] = evaluate(y_test, preds)

    # ML baseline: Logistic Regression
    model = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )
    model.fit(X_train, y_train)

    val_pred = model.predict(X_val)
    test_pred = model.predict(X_test)
    results["logistic_regression_val"] = evaluate(y_val, val_pred)
    results["logistic_regression_test"] = evaluate(y_test, test_pred)

    # Save model artifact locally (gitignored)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)

    # Coefficients (what the model leaned on)
    clf = model.named_steps["clf"]
    coefs = pd.Series(clf.coef_[0], index=FEATURE_COLS).sort_values(key=abs, ascending=False)

    lines = []
    lines.append("# Step 4 - Baseline Model (Logistic Regression)")
    lines.append("")
    lines.append("## What this step is")
    lines.append("We train a simple ML model to predict 	arget_up_next_1h (will next hour close be higher?).")
    lines.append("We compare it to naive baselines to see if it adds real signal.")
    lines.append("")
    lines.append("## Data")
    lines.append(f"- Train rows: **{len(train):,}** ({train['timestamp'].min()} -> {train['timestamp'].max()})")
    lines.append(f"- Val rows:   **{len(val):,}** ({val['timestamp'].min()} -> {val['timestamp'].max()})")
    lines.append(f"- Test rows:  **{len(test):,}** ({test['timestamp'].min()} -> {test['timestamp'].max()})")
    lines.append(f"- Features: {', '.join(FEATURE_COLS)}")
    lines.append("")
    lines.append("## Results (test set, unless noted)")
    lines.append("| Model | Accuracy | Precision | Recall | F1 | Confusion Matrix [tn, fp], [fn, tp] |")
    lines.append("|---|---:|---:|---:|---:|---|")
    for name, r in results.items():
        cm = r["confusion_matrix"]
        lines.append(
            f"| {name} | {fmt_pct(r['accuracy'])} | {fmt_pct(r['precision'])} | {fmt_pct(r['recall'])} | {fmt_pct(r['f1'])} | {cm} |"
        )
    lines.append("")
    lines.append("## Model coefficients (logistic regression)")
    lines.append("Bigger absolute value = stronger influence. Positive = pushes toward UP prediction.")
    lines.append("")
    lines.append("| Feature | Coefficient |")
    lines.append("|---|---:|")
    for feat, val_coef in coefs.items():
        lines.append(f"| {feat} | {val_coef:.4f} |")
    lines.append("")
    lines.append("## Plain-English interpretation")
    lines.append("- **Accuracy ~50%** means near coin-flip for this hard short-term task.")
    lines.append("- A model is only useful if it beats naive baselines on the **test (future)** set and stays stable after fees/slippage.")
    lines.append("- Logistic regression is a simple, interpretable baseline. Next we can try stronger models (e.g., RandomForest/XGBoost) and better features.")
    lines.append("- This does NOT mean the model 'understands the market'; it only shows whether this feature set has predictive signal on unseen data.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Local model saved: {MODEL_PATH.as_posix()} (gitignored)")
    lines.append("")
    lines.append("## Next step")
    lines.append("Try a stronger model (tree-based), tune carefully on validation only, then evaluate on test with walk-forward/backtest mindset.")
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"Wrote {REPORT_PATH}")
    print(f"Saved model to {MODEL_PATH}")
    for name, r in results.items():
        print(name, fmt_pct(r["accuracy"]), "f1", fmt_pct(r["f1"]))


if __name__ == "__main__":
    main()
