"""Static code analyzer for Python, Java, and JavaScript.

Extracts software metrics (LOC, cyclomatic complexity, maintainability index),
code smells (unused variables, duplicate lines), and unsafe coding patterns.
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any


SUPPORTED_LANGUAGES = {"python", "java", "javascript"}

_UNSAFE_REGEX_RULES: dict[str, list[tuple[str, str, str, str]]] = {
    "python": [
        (r"\beval\s*\(", "High", "Unsafe dynamic code execution via eval()", "Replace eval() with ast.literal_eval() or explicit parsing."),
        (r"\bexec\s*\(", "High", "Unsafe dynamic code execution via exec()", "Avoid exec(); refactor into explicit functions or mappings."),
        (r"\bpickle\.loads?\s*\(", "High", "Insecure deserialization with pickle", "Use JSON or validated schemas instead of untrusted pickle data."),
        (r"shell\s*=\s*True", "High", "Command injection risk via subprocess shell=True", "Pass command arguments as a list with shell=False."),
        (r"(SELECT|INSERT|UPDATE|DELETE).*(%s|\+\s*\w+|\{.*\}|f[\"'])", "High", "Potential SQL injection via string formatting", "Use parameterized queries (cursor.execute(sql, params))."),
        (r"except\s*:", "Medium", "Bare except clause swallows all exceptions", "Catch specific exception classes such as ValueError or OSError."),
    ],
    "java": [
        (r"Runtime\.getRuntime\(\)\.exec\s*\(", "High", "OS command injection risk via Runtime.exec()", "Use ProcessBuilder with fixed argument arrays and input allowlists."),
        (r"(SELECT|INSERT|UPDATE|DELETE).*\+\s*\w+", "High", "Potential SQL injection via string concatenation", "Use PreparedStatement with bound parameters (?)."),
        (r"new\s+Random\s*\(", "Medium", "Predictable PRNG java.util.Random used", "Use java.security.SecureRandom for tokens or security-sensitive values."),
        (r"catch\s*\(\s*Exception\s+\w+\s*\)\s*\{\s*\}", "Medium", "Empty catch block hides runtime failures", "Log the exception or rethrow a domain-specific exception."),
        (r"System\.out\.println\s*\(", "Low", "Debug print statement left in production code", "Use a structured logger (SLF4J / java.util.logging)."),
    ],
    "javascript": [
        (r"\beval\s*\(", "High", "Code injection risk via eval()", "Remove eval(); use JSON.parse() or structured dispatch maps."),
        (r"\.innerHTML\s*=", "High", "DOM XSS risk via direct innerHTML assignment", "Use textContent or sanitize HTML with DOMPurify before rendering."),
        (r"document\.write\s*\(", "High", "Unsafe DOM write via document.write()", "Use DOM creation methods like createElement and appendChild."),
        (r"\bvar\s+\w+", "Low", "Legacy var declaration has function scope quirks", "Prefer const (default) or let for block-scoped variables."),
        (r"==(?!=)", "Low", "Loose equality (==) can cause type-coercion bugs", "Use strict equality (===) and inequality (!==)."),
    ],
}


def _compute_maintainability_index(loc: int, complexity: float, comment_lines: int) -> float:
    """Compute a normalized 0-100 Maintainability Index approximation."""
    safe_loc = max(loc, 1)
    # Approximate Halstead volume using LOC & complexity factor for cross-language consistency
    approx_volume = max(1.0, safe_loc * (4.0 + complexity))
    comment_ratio = comment_lines / safe_loc
    raw_mi = (
        171.0
        - 5.2 * math.log(approx_volume)
        - 0.23 * complexity
        - 16.2 * math.log(safe_loc)
        + 50.0 * math.sin(math.sqrt(2.4 * comment_ratio))
    )
    normalized = max(0.0, min(100.0, raw_mi * 100.0 / 171.0))
    return round(normalized, 2)


def _count_duplicate_lines(lines: list[str], comment_prefix: str) -> int:
    normalized = [
        ln.strip()
        for ln in lines
        if ln.strip()
        and not ln.strip().startswith(comment_prefix)
        and ln.strip() not in {"{", "}", ");", "pass"}
    ]
    return max(0, len(normalized) - len(set(normalized)))


def _scan_regex_rules(code: str, language: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    lines = code.splitlines()
    for line_no, line in enumerate(lines, start=1):
        for pattern, severity, message, recommendation in _UNSAFE_REGEX_RULES[language]:
            if re.search(pattern, line, flags=re.IGNORECASE):
                issues.append({
                    "line": line_no,
                    "severity": severity,
                    "category": "security" if severity == "High" else "code_smell",
                    "message": message,
                    "recommendation": recommendation,
                })
    return issues


def _analyze_python(code: str) -> dict[str, Any]:
    lines = code.splitlines()
    loc = sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("#"))
    comment_lines = sum(1 for ln in lines if ln.strip().startswith("#"))
    duplicate_lines = _count_duplicate_lines(lines, "#")
    issues = _scan_regex_rules(code, "python")

    unused_vars: list[str] = []
    complexity = 1

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        issues.insert(0, {
            "line": exc.lineno or 1,
            "severity": "High",
            "category": "syntax_error",
            "message": f"Python SyntaxError: {exc.msg}",
            "recommendation": "Fix the syntax error before running or deploying this module.",
        })
        return {
            "loc": max(loc, 1),
            "cyclomatic_complexity": 1.0,
            "maintainability_index": 20.0,
            "unused_variables": [],
            "unused_count": 0,
            "duplicate_lines": duplicate_lines,
            "unsafe_count": len([i for i in issues if i["severity"] == "High"]),
            "issues": issues,
        }

    assigned: dict[str, int] = {}
    used: set[str] = set()
    branch_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.IfExp)

    for node in ast.walk(tree):
        if isinstance(node, branch_nodes):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += max(0, len(node.values) - 1)
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store) and not node.id.startswith("_"):
                assigned.setdefault(node.id, node.lineno)
            elif isinstance(node.ctx, ast.Load):
                used.add(node.id)

    for var_name, line_no in assigned.items():
        if var_name not in used:
            unused_vars.append(var_name)
            issues.append({
                "line": line_no,
                "severity": "Low",
                "category": "code_smell",
                "message": f"Unused variable '{var_name}'",
                "recommendation": f"Remove '{var_name}' or prefix with '_' if intentionally unused.",
            })

    if duplicate_lines > 0:
        issues.append({
            "line": 1,
            "severity": "Medium",
            "category": "code_smell",
            "message": f"Detected {duplicate_lines} duplicate statement line(s)",
            "recommendation": "Extract repeated logic into a reusable helper function.",
        })

    maintainability = _compute_maintainability_index(loc, float(complexity), comment_lines)
    if complexity >= 8:
        issues.append({
            "line": 1,
            "severity": "Medium",
            "category": "complexity",
            "message": f"High cyclomatic complexity ({complexity})",
            "recommendation": "Split nested branches into smaller single-purpose functions.",
        })

    return {
        "loc": max(loc, 1),
        "cyclomatic_complexity": float(complexity),
        "maintainability_index": maintainability,
        "unused_variables": unused_vars,
        "unused_count": len(unused_vars),
        "duplicate_lines": duplicate_lines,
        "unsafe_count": len([i for i in issues if i["severity"] == "High"]),
        "issues": issues,
    }


def _analyze_brace_language(code: str, language: str) -> dict[str, Any]:
    lines = code.splitlines()
    loc = sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("//"))
    comment_lines = sum(1 for ln in lines if ln.strip().startswith("//"))
    duplicate_lines = _count_duplicate_lines(lines, "//")
    issues = _scan_regex_rules(code, language)

    branch_tokens = re.findall(r"\b(if|else\s+if|for|while|case|catch)\b|\?\s*[^:]+\s*:|&&|\|\|", code)
    complexity = 1 + len(branch_tokens)

    # Detect unused local variables in Java / JavaScript
    if language == "javascript":
        decl_pattern = r"\b(?:let|const|var)\s+([A-Za-z_]\w*)"
    else:
        decl_pattern = r"\b(?:int|long|double|float|boolean|String|var)\s+([A-Za-z_]\w*)\s*="

    unused_vars: list[str] = []
    for line_no, line in enumerate(lines, start=1):
        for match in re.finditer(decl_pattern, line):
            name = match.group(1)
            occurrences = len(re.findall(rf"\b{re.escape(name)}\b", code))
            if occurrences <= 1 and name not in unused_vars:
                unused_vars.append(name)
                issues.append({
                    "line": line_no,
                    "severity": "Low",
                    "category": "code_smell",
                    "message": f"Unused variable '{name}'",
                    "recommendation": f"Remove unused variable '{name}' to improve readability.",
                })

    if duplicate_lines > 0:
        issues.append({
            "line": 1,
            "severity": "Medium",
            "category": "code_smell",
            "message": f"Detected {duplicate_lines} duplicate statement line(s)",
            "recommendation": "Refactor duplicated lines into a shared method/function.",
        })

    maintainability = _compute_maintainability_index(loc, float(complexity), comment_lines)
    if complexity >= 8:
        issues.append({
            "line": 1,
            "severity": "Medium",
            "category": "complexity",
            "message": f"High cyclomatic complexity ({complexity})",
            "recommendation": "Reduce branching depth using early returns or helper methods.",
        })

    return {
        "loc": max(loc, 1),
        "cyclomatic_complexity": float(complexity),
        "maintainability_index": maintainability,
        "unused_variables": unused_vars,
        "unused_count": len(unused_vars),
        "duplicate_lines": duplicate_lines,
        "unsafe_count": len([i for i in issues if i["severity"] == "High"]),
        "issues": issues,
    }


def analyze_code(code: str, language: str = "python") -> dict[str, Any]:
    """Analyze source code in Python, Java, or JavaScript and return metrics + issues."""
    lang = language.strip().lower()
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language '{language}'. Choose from: {sorted(SUPPORTED_LANGUAGES)}")
    if not code.strip():
        raise ValueError("Source code cannot be empty.")

    if lang == "python":
        result = _analyze_python(code)
    else:
        result = _analyze_brace_language(code, lang)

    result["language"] = lang
    return result
