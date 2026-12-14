"""Core CodeGuard AI pipeline orchestrating static analysis, ML, RAG, and DB."""

from __future__ import annotations

from typing import Any
import joblib
import pandas as pd

from app.analyzer import analyze_code
from app.config import MODEL_PATH
from app.database import save_review
from app.rag_engine import generate_rag_review
from ml.train_model import FEATURE_COLUMNS, train_and_save

_MODEL = None


def _get_model():
    global _MODEL
    if _MODEL is None:
        if not MODEL_PATH.exists():
            train_and_save(MODEL_PATH.parent)
        _MODEL = joblib.load(MODEL_PATH)
    return _MODEL


def _compute_quality_score(analysis: dict[str, Any]) -> int:
    issues = analysis["issues"]
    high = sum(1 for i in issues if i["severity"] == "High")
    medium = sum(1 for i in issues if i["severity"] == "Medium")
    low = sum(1 for i in issues if i["severity"] == "Low")

    score = analysis["maintainability_index"] - (high * 18) - (medium * 8) - (low * 4)
    if analysis["cyclomatic_complexity"] > 6:
        score -= (analysis["cyclomatic_complexity"] - 6) * 2
    return int(max(0, min(100, round(score))))


def run_code_review(code: str, language: str = "python", persist: bool = True) -> dict[str, Any]:
    """Run the full CodeGuard AI pipeline on a source snippet."""
    analysis = analyze_code(code, language)

    features_df = pd.DataFrame([{col: analysis[col] for col in FEATURE_COLUMNS}])
    model = _get_model()
    ml_label = str(model.predict(features_df)[0])
    probabilities = {
        str(cls): round(float(prob), 3)
        for cls, prob in zip(model.classes_, model.predict_proba(features_df)[0])
    }

    # Guardrail: high-severity security or syntax flaws always prevent a false "clean" label
    if analysis["unsafe_count"] > 0 and ml_label == "clean":
        ml_label = "buggy"

    quality_score = _compute_quality_score(analysis)
    rag_review = generate_rag_review(code, analysis, ml_label, quality_score)

    record_id = None
    if persist:
        record_id = save_review(
            language=analysis["language"],
            classification=ml_label,
            quality_score=quality_score,
            cyclomatic_complexity=analysis["cyclomatic_complexity"],
            issue_count=len(analysis["issues"]),
            summary=rag_review.get("summary", ""),
        )

    return {
        "review_id": record_id,
        "language": analysis["language"],
        "classification": ml_label,
        "class_probabilities": probabilities,
        "quality_score": quality_score,
        "metrics": {
            "loc": analysis["loc"],
            "cyclomatic_complexity": analysis["cyclomatic_complexity"],
            "maintainability_index": analysis["maintainability_index"],
            "unused_variables": analysis["unused_variables"],
            "duplicate_lines": analysis["duplicate_lines"],
            "unsafe_count": analysis["unsafe_count"],
        },
        "issues": analysis["issues"],
        "rag_review": rag_review,
    }
