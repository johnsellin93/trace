import asyncio
import hashlib
from pathlib import Path
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from trace_mcp import TraceEngine, EvidenceRequest

TRACE_DIR = Path(__file__).resolve().parents[1]


class TraceMCPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.source = "def hello(name):\n    return 'Hello ' + name\n\ndef other():\n    return 42\n"
        (self.root / "app.py").write_text(self.source)
        (self.root / "old.py").write_text(self.source.replace("Hello", "Hi"))
        (self.root / ".env").write_text("PRIVATE_TOKEN=never_expose\n")
        (self.root / "secrets.json").write_text("never_expose")
        outside = Path(self.temp.name) / "outside.py"
        outside.write_text("never_expose")
        (self.root / "escape.py").symlink_to(outside)
        self.engine = TraceEngine(self.root, TRACE_DIR / "trace")
        self.sid = self.engine.session("start")["session_id"]

    def request(self, **args):
        return self.engine.batch(self.sid, [EvidenceRequest(**args)])["results"][0]

    def test_native_symbol_and_provenance(self):
        item = self.request(operation="symbol", path="app.py", symbol="hello")
        self.assertIn("def hello(name):", item["evidence"])
        self.assertIn("return 'Hello ' + name", item["evidence"])
        self.assertNotIn("def other()", item["evidence"])
        self.assertIn("lines: 1-2", item["evidence"])
        digest = hashlib.sha256(self.source.encode()).hexdigest()
        self.assertEqual(self.engine.provenance(self.sid, item["evidence_id"])["input_sha256"], {"app.py": digest})
        self.assertEqual((self.root / "app.py").read_text(), self.source)

    def test_index_search_range_diff_and_tree(self):
        for req, expected in [
            (dict(operation="functions", path="."), "hello"),
            (dict(operation="search", pattern="Hello", path="."), "Hello"),
            (dict(operation="range", path="app.py", start=1, end=2), "def hello"),
            (dict(operation="diff", before="old.py", after="app.py"), "Hello"),
            (dict(operation="diff_symbol", before="old.py", after="app.py", symbol="hello"), "Hello"),
            (dict(operation="tree", path="."), "app.py"),
        ]:
            with self.subTest(req=req):
                item = self.request(**req)
                self.assertNotIn("error", item, item)
                self.assertIn(expected, item["evidence"])
                self.assertNotIn("never_expose", item["evidence"])
                self.assertNotIn("escape.py", item["evidence"])

    def test_duplicate_and_isolation(self):
        req = dict(operation="symbol", path="app.py", symbol="hello")
        first, second = self.request(**req), self.request(**req)
        self.assertEqual(first["evidence_id"], second["evidence_id"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["evidence"], "")
        self.assertEqual(len(self.engine.manifest(self.sid)["evidence"]), 1)
        second_sid = self.engine.session("start")["session_id"]
        with self.assertRaises(ValueError):
            self.engine.context(second_sid, first["evidence_id"])
        self.engine.session("close", self.sid)
        with self.assertRaises(ValueError):
            self.engine.manifest(self.sid)

    def test_path_and_option_rejection(self):
        for path in ["../outside.py", "/etc/passwd", ".env", "escape.py", "secrets.json", "-foo.py"]:
            with self.subTest(path=path):
                self.assertIn("error", self.request(operation="symbol", path=path, symbol="hello"))
        self.assertIn("error", self.request(operation="search", pattern="--files", path="."))
        self.assertIn("error", self.request(operation="range", path="app.py", start=1, end=1001))
        self.assertIn("error", self.request(operation="search", pattern="--pre=sh", path="."))
        item = self.request(operation="search", pattern="never_expose", path=".")
        self.assertNotIn("never_expose", item.get("evidence", "").split("=============================================================")[-1])

    def test_pagination_and_changed_evidence(self):
        (self.root / "long.py").write_text("def long_func():\n" + "    x = '123456789012345678901234567890'\n" * 400)
        item = self.request(operation="symbol", path="long.py", symbol="long_func")
        self.assertIsNotNone(item["next_offset"])
        collected = item["evidence"]
        offset = item["next_offset"]
        while offset is not None:
            page = self.engine.context(self.sid, item["evidence_id"], offset)
            collected += page["evidence"]
            offset = page["next_offset"]
        self.assertEqual(len(collected), item["total_chars"])
        (self.root / "long.py").write_text("def long_func():\n    return 1\n")
        revised = self.request(operation="symbol", path="long.py", symbol="long_func")
        self.assertFalse(revised["duplicate"])
        self.assertNotEqual(item["evidence_id"], revised["evidence_id"])

    def test_mcp_stdio_roundtrip(self):
        async def run():
            import sys
            params = StdioServerParameters(command=sys.executable, args=[str(TRACE_DIR / "trace_mcp.py"), "--root", str(self.root)])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    self.assertIn("trace_batch", names)
                    self.assertNotIn("shell", names)
                    started = await session.call_tool("trace_session", {"action": "start"})
                    self.assertFalse(started.isError)
                    sid = started.structuredContent["session_id"]
                    result = await session.call_tool("trace_symbol", {"session_id": sid, "path": "app.py", "symbol": "hello"})
                    self.assertFalse(result.isError)
                    self.assertIn("def hello", result.structuredContent["results"][0]["evidence"])
        asyncio.run(run())


class TraceMCPDemoTests(unittest.TestCase):
    def test_public_demo_exercises_all_tools(self):
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "-B", str(TRACE_DIR / "examples/mcp_demo.py")],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("TRACE_DEMO=PASS (9/9 real MCP tools; local stdio)", result.stdout)


if __name__ == "__main__":
    unittest.main()
