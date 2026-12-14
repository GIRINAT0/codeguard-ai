"""Train the CodeGuard AI Random Forest classifier on code quality features.

Produces `ml/dataset.csv` and `ml/codeguard_model.joblib`.
Classes: clean, suspicious, buggy.
"""

from __future__ import annotations

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

FEATURE_COLUMNS = [
    "loc",
    "cyclomatic_complexity",
    "maintainability_index",
    "unused_count",
    "duplicate_lines",
    "unsafe_count",
]


def build_synthetic_dataset(seed: int = 42) -> pd.DataFrame:
    """Create a balanced, realistic dataset of software code metrics."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, float | int | str]] = []

    # 1. Clean code: low complexity, high maintainability, zero unsafe patterns
    for _ in range(150):
        loc = int(rng.integers(5, 60))
        complexity = float(rng.integers(1, 5))
        maintainability = float(np.clip(rng.normal(82, 7), 65, 100))
        rows.append({
            "loc": loc,
            "cyclomatic_complexity": complexity,
            "maintainability_index": round(maintainability, 2),
            "unused_count": 0,
            "duplicate_lines": int(rng.choice([0, 0, 0, 1])),
            "unsafe_count": 0,
            "label": "clean",
        })

    # 2. Suspicious code: moderate complexity, unused variables, duplicate code smells
    for _ in range(150):
        loc = int(rng.integers(20, 120))
        complexity = float(rng.integers(5, 11))
        maintainability = float(np.clip(rng.normal(58, 9), 35, 75))
        rows.append({
            "loc": loc,
            "cyclomatic_complexity": complexity,
            "maintainability_index": round(maintainability, 2),
            "unused_count": int(rng.integers(1, 4)),
            "duplicate_lines": int(rng.integers(1, 6)),
            "unsafe_count": int(rng.choice([0, 0, 0, 1])),
            "label": "suspicious",
        })

    # 3. Buggy / unsafe code: unsafe calls, syntax/security flaws, or extreme complexity
    for _ in range(150):
        loc = int(rng.integers(10, 160))
        complexity = float(rng.integers(4, 18))
        maintainability = float(np.clip(rng.normal(38, 12), 10, 62))
        rows.append({
            "loc": loc,
            "cyclomatic_complexity": complexity,
            "maintainability_index": round(maintainability, 2),
            "unused_count": int(rng.integers(0, 5)),
            "duplicate_lines": int(rng.integers(0, 8)),
            "unsafe_count": int(rng.integers(1, 4)),
            "label": "buggy",
        })

    return pd.DataFrame(rows)


def train_and_save(ml_dir: Path | None = None) -> dict[str, float | str]:
    target_dir = ml_dir or Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)

    df = build_synthetic_dataset()
    dataset_path = target_dir / "dataset.csv"
    df.to_csv(dataset_path, index=False)

    X = df[FEATURE_COLUMNS]
    y = df["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    model = RandomForestClassifier(
        n_estimators=150,
        max_depth=8,
        random_state=42,
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    acc = accuracy_score(y_test, preds)
    report = classification_report(y_test, preds)

    model_path = target_dir / "codeguard_model.joblib"
    joblib.dump(model, model_path)

    return {
        "accuracy": round(float(acc), 4),
        "dataset_path": str(dataset_path),
        "model_path": str(model_path),
        "report": report,
    }


if __name__ == "__main__":
    result = train_and_save()
    print(f"Model trained successfully! Test accuracy: {result['accuracy']}")
    print(result["report"])
