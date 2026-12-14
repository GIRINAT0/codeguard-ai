"""End-to-end test suite for CodeGuard AI."""

from __future__ import annotations

import http.client
import json
import threading
import unittest

from app.analyzer import analyze_code
from app.database import engine
from app.mcp_server import handle_rpc_request
from app.rag_engine import search_standards
from app.reviewer import run_code_review
from app.server import create_server
from ml.train_model import train_and_save


class TestCodeGuardAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        train_result = train_and_save()
        assert float(train_result["accuracy"]) >= 0.85

    @classmethod
    def tearDownClass(cls) -> None:
        engine.dispose()

    def test_python_buggy_detection(self) -> None:
        buggy = (
            "def run(user_input):\n"
            "    unused_x = 1\n"
            "    q = f'SELECT * FROM users WHERE name = {user_input}'\n"
            "    return eval(user_input), q\n"
        )
        report = run_code_review(buggy, language="python", persist=False)
        self.assertEqual(report["classification"], "buggy")
        self.assertLess(report["quality_score"], 75)
        self.assertGreaterEqual(report["metrics"]["unsafe_count"], 2)

    def test_python_clean_detection(self) -> None:
        clean = (
            "def add(a: int, b: int) -> int:\n"
            "    \"\"\"Return sum of two integers.\"\"\"\n"
            "    return a + b\n"
        )
        report = run_code_review(clean, language="python", persist=False)
        self.assertEqual(report["classification"], "clean")
        self.assertGreaterEqual(report["quality_score"], 70)

    def test_java_and_javascript_analysis(self) -> None:
        java_code = (
            "public class Demo {\n"
            "  void run(String id) throws Exception {\n"
            "    String q = \"SELECT * FROM t WHERE id = \" + id;\n"
            "    Runtime.getRuntime().exec(q);\n"
            "  }\n"
            "}\n"
        )
        java_res = analyze_code(java_code, "java")
        self.assertGreaterEqual(java_res["unsafe_count"], 2)

        js_code = "function f(x){ document.getElementById('a').innerHTML = x; return eval(x); }"
        js_res = analyze_code(js_code, "javascript")
        self.assertGreaterEqual(js_res["unsafe_count"], 2)

    def test_rag_standards_retrieval(self) -> None:
        hits = search_standards("SQL injection parameterized query", top_k=2)
        self.assertTrue(any("SQL Injection" in h for h in hits))

    def test_mcp_rpc_tools(self) -> None:
        init_resp = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertIn("serverInfo", init_resp["result"])

        list_resp = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertIn("review_code", tool_names)

        call_resp = handle_rpc_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "review_code",
                "arguments": {"language": "python", "code": "def ok(x):\n    return x + 1\n"},
            },
        })
        payload = json.loads(call_resp["result"]["content"][0]["text"])
        self.assertEqual(payload["classification"], "clean")

    def test_http_api_end_to_end(self) -> None:
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            payload = json.dumps({"language": "python", "code": "def f(x):\n    return eval(x)\n"})
            conn.request("POST", "/api/review", body=payload, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(body["classification"], "buggy")
            self.assertIsNotNone(body["review_id"])
            conn.close()

            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/api/history")
            hist_resp = conn.getresponse()
            self.assertEqual(hist_resp.status, 200)
            hist = json.loads(hist_resp.read().decode("utf-8"))
            self.assertGreaterEqual(len(hist["items"]), 1)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
