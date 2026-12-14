# CodeGuard AI — A-to-Z Reverse Engineering & Learning Guide

Welcome! This guide breaks down every single layer of **CodeGuard AI** from start to finish: the **models**, **Python modules**, **RAG ("rack") vector pipeline**, **MCP server**, and **where to configure MCP in VS Code**.

---

## 1. The 6-Layer Architecture (A to Z)

1. **Entry Point (`frontend/index.html` or VS Code MCP)**
   - Browser users submit code to `POST /api/review`.
   - IDE/AI users invoke `review_code` or `search_coding_standards` via MCP.
2. **Transport Layer (`app/server.py` & `app/mcp_server.py`)**
   - `server.py`: Python `ThreadingHTTPServer` serving the UI and JSON REST endpoints (`/api/review`, `/api/history`, `/api/health`).
   - `mcp_server.py`: JSON-RPC 2.0 `stdio` server reading line-by-line from `stdin` and writing tool responses to `stdout`.
3. **Static AST & Pattern Analyzer (`app/analyzer.py`)**
   - **Python:** Uses Python's built-in `ast` module to walk the syntax tree (`If`, `For`, `While`, `ExceptHandler`, `BoolOp`, `Name`) and compute:
     - `loc` (Lines of Code)
     - `cyclomatic_complexity`
     - `maintainability_index` (0–100 scale)
     - `unused_variables` (assigned `ast.Store` names never read in `ast.Load`)
     - `duplicate_lines`
     - `unsafe_count` (`eval()`, `exec()`, `pickle.loads()`, `shell=True`, SQL f-string/concatenation, bare `except:`)
   - **Java & JavaScript:** Uses branch-token counting + regex security rules (`Runtime.getRuntime().exec`, SQL `+`, `.innerHTML =`, `document.write()`, `eval()`).
4. **Machine Learning Classifier (`ml/train_model.py` → `ml/codeguard_model.joblib`)**
   - **Algorithm:** `RandomForestClassifier(n_estimators=150, max_depth=8, random_state=42)` from `scikit-learn`.
   - **Training Data (`ml/dataset.csv`):** 450 synthetic feature rows (150 `clean`, 150 `suspicious`, 150 `buggy`), split 80/20 stratified.
   - **Input Features (6 numbers):** `loc`, `cyclomatic_complexity`, `maintainability_index`, `unused_count`, `duplicate_lines`, `unsafe_count`.
   - **Measured Test Accuracy:** `0.9667` (97% on 90 test rows).
   - **Safety Guardrail (`app/reviewer.py`):** If `unsafe_count > 0` and the ML model predicts `clean`, `reviewer.py` overrides it to `buggy`.
5. **RAG ("Rack") + LLM Layer (`app/rag_engine.py` + `knowledge_base/coding_standards.md`)**
   - **Vector Indexing (RAG):** Splits `coding_standards.md` into 8 rule sections and embeds them with `TfidfVectorizer(stop_words="english")`.
   - **Retrieval:** Computes `cosine_similarity` between the detected issues and the 8 rule chunks, fetching the top-3 matching standards.
   - **Generation:** Reads `GEMINI_API_KEY` (or `OPENAI_API_KEY`) from `.env` via `app/config.py`. Supports `AQ.` Vertex AI Express Mode keys (`aiplatform.googleapis.com`) and `AIza...` AI Studio keys (`generativelanguage.googleapis.com`), or uses `offline-rag-fallback` if offline.
6. **Database Persistence (`app/database.py`)**
   - SQLAlchemy ORM (`ReviewRecord` table) saving `language`, `classification`, `quality_score`, `cyclomatic_complexity`, `issue_count`, and `summary` into `codeguard.db` (SQLite) or MySQL (`DATABASE_URL`).

---

## 2. Where to Apply MCP in VS Code

Create `.vscode/mcp.json` inside your workspace root (`C:\Users\mohan\.gemini\antigravity\scratch\codeguard-ai\.vscode\mcp.json`):

```json
{
  "servers": {
    "codeguard-ai": {
      "type": "stdio",
      "command": "C:\\Users\\mohan\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe",
      "args": ["-m", "app.mcp_server"],
      "cwd": "${workspaceFolder}"
    }
  }
}
```

### How VS Code Connects to Your Python MCP Code
1. Open the `codeguard-ai` folder in VS Code.
2. Open `.vscode/mcp.json` — VS Code shows a **"Start"** lens button above `"codeguard-ai"`.
3. When started, VS Code spawns `python -m app.mcp_server` and sends:
   - `initialize` → receives `capabilities: { tools: {} }`
   - `tools/list` → discovers `review_code` and `search_coding_standards`
   - `tools/call` → runs `run_code_review(...)` or `search_standards(...)` whenever you ask VS Code Chat (Agent Mode) to review a file!
