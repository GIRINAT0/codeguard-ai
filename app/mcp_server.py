"""Model Context Protocol (MCP) stdio server for CodeGuard AI.

Exposes two MCP tools over JSON-RPC 2.0 (stdin/stdout) so IDEs and AI assistants
like Cursor, Claude Desktop, or VS Code can run CodeGuard AI directly:
  - review_code(code, language)
  - search_coding_standards(query)
"""

from __future__ import annotations

import json
import sys
from typing import Any

from app.rag_engine import search_standards
from app.reviewer import run_code_review

SERVER_INFO = {"name": "codeguard-ai-mcp", "version": "1.0.0"}

TOOLS = [
    {
        "name": "review_code",
        "description": "Analyze Python, Java, or JavaScript code for bugs, smells, complexity, and quality score.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Source code to review"},
                "language": {
                    "type": "string",
                    "enum": ["python", "java", "javascript"],
                    "default": "python",
                },
            },
            "required": ["code"],
        },
    },
    {
        "name": "search_coding_standards",
        "description": "Search the CodeGuard AI RAG knowledge base for security and clean-code rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords (e.g. 'SQL injection', 'eval')"}
            },
            "required": ["query"],
        },
    },
]


def handle_rpc_request(request: dict[str, Any]) -> dict[str, Any] | None:
    req_id = request.get("id")
    method = request.get("method", "")
    params = request.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "review_code":
                output = run_code_review(
                    code=str(args.get("code", "")),
                    language=str(args.get("language", "python")),
                    persist=False,
                )
            elif name == "search_coding_standards":
                output = {"matches": search_standards(str(args.get("query", "")), top_k=3)}
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                }

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(output, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Unsupported method: {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
