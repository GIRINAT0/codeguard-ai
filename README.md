# CodeGuard AI — Intelligent Code Review System

An end-to-end **Machine Learning + Static Analysis + RAG + MCP** code review platform supporting **Python, Java, and JavaScript**.

## Architecture

1. **Static Analyzer (`app/analyzer.py`)**
   - Uses Python `ast` and cross-language parsers to measure **LOC**, **Cyclomatic Complexity**, **Maintainability Index**, **unused variables**, **duplicate lines**, and **unsafe patterns** (`eval`, `exec`, SQL string concatenation, `innerHTML` XSS, `Runtime.exec`).
2. **ML Classifier (`ml/train_model.py`)**
   - Trains a Scikit-learn `RandomForestClassifier` on extracted code metrics to classify snippets as **`clean`**, **`suspicious`**, or **`buggy`**, and computes a 0–100 **Quality Score**.
3. **RAG + LLM Engine (`app/rag_engine.py`)**
   - Indexes `knowledge_base/coding_standards.md` using TF-IDF vector search to retrieve relevant security & clean-code standards.
   - Connects to **Gemini API** or **OpenAI API** via `.env` (or cleanly falls back to offline RAG synthesis when no API key is configured).
4. **Database Logging (`app/database.py`)**
   - Uses **SQLAlchemy** (defaults to local `codeguard.db` SQLite; supports **MySQL** via `DATABASE_URL`).
5. **Web Dashboard & REST API (`app/server.py` + `frontend/index.html`)**
   - `POST /api/review`, `GET /api/history`, `GET /api/health`, and interactive UI at `/`.
6. **MCP Server (`app/mcp_server.py`)**
   - JSON-RPC 2.0 stdio server exposing `review_code` and `search_coding_standards` to Cursor, Claude Desktop, or VS Code.

---

## Quick Start

1. **Train the ML model**
   ```powershell
   python ml/train_model.py
   ```
2. **(Optional) Configure API Keys**
   Copy `.env.example` to `.env` and add `GEMINI_API_KEY` or `OPENAI_API_KEY` (works offline even without keys).
3. **Run tests**
   ```powershell
   python -m unittest discover -s tests -v
   ```
4. **Start the Web App & API**
   ```powershell
   python -m app.server
   ```
   Open `http://127.0.0.1:8000` in your browser.
5. **Connect via MCP (Cursor / Claude Desktop)**
   See `mcp_config.example.json` to connect `python -m app.mcp_server`.
