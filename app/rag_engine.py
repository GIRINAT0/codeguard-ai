"""RAG (Retrieval-Augmented Generation) engine & LLM review generator.

1. Indexes `knowledge_base/coding_standards.md` into TF-IDF vectors.
2. Retrieves the most relevant coding standards for the detected code issues.
3. Calls Gemini API or OpenAI API if configured in `.env`, or produces a clean
   RAG-grounded structured report offline when no API key is present.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import GEMINI_API_KEY, KNOWLEDGE_BASE_PATH, OPENAI_API_KEY


class CodingStandardsRAG:
    """Lightweight vector retriever over Markdown coding standards."""

    def __init__(self, kb_path: Path = KNOWLEDGE_BASE_PATH) -> None:
        self.kb_path = kb_path
        self.chunks = self._load_chunks(kb_path)
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.matrix = self.vectorizer.fit_transform(self.chunks) if self.chunks else None

    @staticmethod
    def _load_chunks(kb_path: Path) -> list[str]:
        if not kb_path.exists():
            return []
        text = kb_path.read_text(encoding="utf-8")
        sections = re.split(r"\n(?=##\s+)", text)
        return [sec.strip() for sec in sections if sec.strip() and sec.strip().startswith("##")]

    def retrieve(self, query: str, top_k: int = 3) -> list[str]:
        if not self.chunks or self.matrix is None or not query.strip():
            return []
        q_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(q_vec, self.matrix).flatten()
        ranked_indices = scores.argsort()[::-1][:top_k]
        return [self.chunks[idx] for idx in ranked_indices if scores[idx] > 0.05]


_RAG_INDEX = CodingStandardsRAG()


def retrieve_relevant_rules(analysis: dict[str, Any], top_k: int = 3) -> list[str]:
    """Build a search query from detected issues and return matching standards."""
    issue_text = " ".join(item["message"] for item in analysis.get("issues", []))
    query = (
        f"{analysis.get('language', '')} "
        f"complexity {analysis.get('cyclomatic_complexity', 1)} "
        f"{issue_text}"
    )
    rules = _RAG_INDEX.retrieve(query, top_k=top_k)
    if not rules and _RAG_INDEX.chunks:
        return _RAG_INDEX.chunks[:2]
    return rules


def search_standards(query: str, top_k: int = 3) -> list[str]:
    return _RAG_INDEX.retrieve(query, top_k=top_k)


def _build_offline_summary(
    analysis: dict[str, Any],
    classification: str,
    quality_score: int,
    retrieved_rules: list[str],
) -> dict[str, Any]:
    issues = analysis.get("issues", [])
    if not issues:
        summary = (
            f"Code classified as '{classification}' with quality score {quality_score}/100. "
            "No major security flaws or code smells were detected."
        )
        recommendations = [
            "Maintain unit test coverage and keep functions concise as the module grows."
        ]
    else:
        high_count = sum(1 for i in issues if i["severity"] == "High")
        summary = (
            f"Code classified as '{classification}' ({quality_score}/100). "
            f"Detected {len(issues)} issue(s), including {high_count} high-severity finding(s)."
        )
        recommendations = list(dict.fromkeys(i["recommendation"] for i in issues))

    return {
        "llm_mode": "offline-rag-fallback",
        "summary": summary,
        "recommendations": recommendations,
        "cited_standards": [r.splitlines()[0].replace("## ", "") for r in retrieved_rules],
    }


def _call_gemini(prompt: str) -> dict[str, Any] | None:
    if GEMINI_API_KEY.startswith("AQ."):
        url = (
            "https://aiplatform.googleapis.com/v1/publishers/google/models/"
            "gemini-2.5-flash:generateContent"
        )
    else:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-2.5-flash:generateContent"
        )

    headers = {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text)
    parsed["llm_mode"] = "gemini-vertex-express" if GEMINI_API_KEY.startswith("AQ.") else "gemini-api"
    return parsed


def _call_openai(prompt: str) -> dict[str, Any] | None:
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": "You are CodeGuard AI. Return strictly JSON."},
            {"role": "user", "content": prompt},
        ],
    }
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    parsed = json.loads(data["choices"][0]["message"]["content"])
    parsed["llm_mode"] = "openai-api"
    return parsed


def generate_rag_review(
    code: str,
    analysis: dict[str, Any],
    classification: str,
    quality_score: int,
) -> dict[str, Any]:
    """Generate a structured review report grounded in retrieved coding standards."""
    retrieved_rules = retrieve_relevant_rules(analysis)
    offline_result = _build_offline_summary(analysis, classification, quality_score, retrieved_rules)

    if not GEMINI_API_KEY and not OPENAI_API_KEY:
        return offline_result

    prompt = (
        "Review the following source code using the ML classification, static metrics, "
        "and retrieved coding standards.\n"
        f"Language: {analysis['language']}\n"
        f"ML Classification: {classification}\n"
        f"Quality Score: {quality_score}/100\n"
        f"Detected Issues: {json.dumps(analysis['issues'])}\n"
        f"Retrieved Standards:\n{chr(10).join(retrieved_rules)}\n\n"
        f"Code:\n```\n{code[:3000]}\n```\n\n"
        'Return JSON with keys: "summary" (string), "recommendations" (list of strings), '
        'and "cited_standards" (list of rule titles).'
    )

    try:
        if GEMINI_API_KEY:
            return _call_gemini(prompt) or offline_result
        return _call_openai(prompt) or offline_result
    except Exception as exc:
        offline_result["llm_warning"] = f"External LLM unavailable ({exc}); used offline RAG."
        return offline_result
