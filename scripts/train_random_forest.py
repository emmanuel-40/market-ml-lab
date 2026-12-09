"""Step 5: train a stronger tree model (Random Forest) and compare fairly.

Run:
    .venv\\Scripts\\python scripts/train_random_forest.py
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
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
REPORT_PATH = Path("docs/step-5-random-forest.md")
MODEL_PATH = Path("data/processed/random_forest.joblib")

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

    models = {}

    # Baseline from Step 4 (retrained here for fair, self-contained comparison)
    models["logistic_regression"] = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )

    # Stronger tree model. Depth/min_samples_leaf limit complexity to reduce overfitting.
    models["random_forest"] = RandomForestClassifier(
        n_estimators=300,
        max_depth=6,
        min_samples_leaf=50,
        random_state=42,
        n_jobs=-1,
    )

    rows = []
    fitted = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        fitted[name] = model
        for split_name, X, y in [("train", X_train, y_train), ("val", X_val, y_val), ("test", X_test, y_test)]:
            pred = model.predict(X)
            r = evaluate(y, pred)
            rows.append({"model": name, "split": split_name, **r})

    # Naive baseline for reference
    majority_class = int(y_train.mean() >= 0.5)
    naive_pred_test = [majority_class] * len(test)
    r = evaluate(y_test, naive_pred_test)
    rows.append({"model": "majority_train_class", "split": "test", **r})

    # Save RF model locally
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted["random_forest"], MODEL_PATH)

    # Feature importance (RF)
    rf = fitted["random_forest"]
    importances = pd.Series(rf.feature_importances_, index=FEATURE_COLS).sort_values(ascending=False)

    results_df = pd.DataFrame(rows)

    lines = []
    lines.append("# Step 5 - Random Forest (stronger model) vs Baseline")
    lines.append("")
    lines.append("## What this step is")
    lines.append("We try a stronger model (Random Forest) and compare it fairly to logistic regression.")
    lines.append("We also check train vs val vs test to see if the model is overfitting.")
    lines.append("")
    lines.append("## Plain English")
    lines.append("- **Logistic regression** learns a simple weighted formula.")
    lines.append("- **Random Forest** combines many decision trees; it can learn more complex patterns.")
    lines.append("- More complex does NOT always mean better. If it memorizes training data, it fails on future data (overfitting).")
    lines.append("")
    lines.append("## Results")
    lines.append("| Model | Split | Accuracy | Precision | Recall | F1 | Confusion Matrix [tn, fp], [fn, tp] |")
    lines.append("|---|---|---:|---:|---:|---:|---|")
    for _, row in results_df.iterrows():
        lines.append(
            f"| {row['model']} | {row['split']} | {fmt_pct(row['accuracy'])} | {fmt_pct(row['precision'])} | {fmt_pct(row['recall'])} | {fmt_pct(row['f1'])} | {row['confusion_matrix']} |"
        )
    lines.append("")
    lines.append("## Random Forest feature importances")
    lines.append("Higher = the model used this feature more when making splits (not the same as causal effect).")
    lines.append("")
    lines.append("| Feature | Importance |")
    lines.append("|---|---:|")
    for feat, val_imp in importances.items():
        lines.append(f"| {feat} | {val_imp:.4f} |")
    lines.append("")
    lines.append("## Interpretation")
    lines.append("- Compare **train vs test**: a big gap means overfitting (memorization).")
    lines.append("- Compare **test vs majority baseline**: real value only if it beats simple guesses on unseen future data.")
    lines.append("- If both models are near ~50%, this feature/target setup has weak short-term signal. That's a normal, honest result.")
    lines.append("- 'Stronger model' does not mean 'understands market'. It means more capacity to fit patterns; we must verify on future data.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Local model saved: {MODEL_PATH.as_posix()} (gitignored)")
    lines.append("")
    lines.append("## Next step")
    lines.append("Add a walk-forward/backtest-style evaluation with trading costs/slippage and a toy rule gate (paper-trading simulation). This shows real ML + trading-system thinking.")
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"Wrote {REPORT_PATH}")
    print(results_df[["model", "split", "accuracy", "f1"]].to_string(index=False))


if __name__ == "__main__":
    main()
