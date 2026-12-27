#!/usr/bin/env python3
"""Exercise all nine Trace MCP tools on a disposable two-file regression.
Uses the actual MCP stdio protocol; no tunnel, credentials or user source.
"""
import asyncio
import hashlib
import os
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "def normalize_name(value: str) -> str:\n    return value.strip()\n"
AFTER = "def normalize_name(value: str) -> str:\n    return value.strip().casefold()\n"
EXPECTED_TOOLS = {
    "trace_session", "trace_batch", "trace_search", "trace_functions",
    "trace_symbol", "trace_diff", "trace_context", "trace_manifest",
    "trace_provenance",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


async def investigate(client, files):
    await client.initialize()
    discovered = {t.name for t in (await client.list_tools()).tools}
    require(discovered == EXPECTED_TOOLS, f"Unexpected tools: {discovered}")
    print(f"Discovery: {len(discovered)}/9 tools")

    async def call(name, **args):
        reply = await client.call_tool(name, args)
        require(not reply.isError, f"{name} failed: {reply.content}")
        data = reply.structuredContent
        require(isinstance(data, dict), f"{name} returned no structured evidence")
        require(all("error" not in result for result in data.get("results", [])),
                f"{name} rejected an evidence request: {data}")
        return data

    opened = await call("trace_session", action="start")
    sid = opened["session_id"]
    print("trace_session: started")
    try:
        index = (await call("trace_functions", session_id=sid, path="."))["results"][0]
        require("normalize_name" in index["evidence"], "Function index missing")
        print("trace_functions: normalize_name indexed")

        search = (await call("trace_search", session_id=sid, pattern="casefold",
                             path="after.py", context=1))["results"][0]
        require("casefold" in search["evidence"], "Search result missing")
        print("trace_search: casefold found in after.py")

        symbol = (await call("trace_symbol", session_id=sid, path="after.py",
                             symbol="normalize_name"))["results"][0]
        require("return value.strip().casefold()" in symbol["evidence"], "Wrong symbol")
        print("trace_symbol: complete function extracted")
        print("--- evidence excerpt ---")
        print(symbol["evidence"])
        print("--- end excerpt ---")

        diff = (await call("trace_diff", session_id=sid, before="before.py",
                           after="after.py", symbol="normalize_name"))["results"][0]
        require("casefold" in diff["evidence"], "Symbol diff missing changed line")
        print("trace_diff: capitalization normalization changed")

        batch = await call("trace_batch", session_id=sid, requests=[
            {"operation": "symbol", "path": "after.py", "symbol": "normalize_name"},
            {"operation": "range", "path": "before.py", "start": 1, "end": 2},
        ])
        repeated, new = batch["results"]
        require(repeated["duplicate"] and not repeated["evidence"]
                and repeated["evidence_id"] == symbol["evidence_id"],
                "Repeated symbol did not deduplicate")
        require("return value.strip()" in new["evidence"], "Batch range missing")
        print("trace_batch: 2 requests, identical symbol reused without inline evidence")

        page = await call("trace_context", session_id=sid,
                          evidence_id=symbol["evidence_id"], offset=0)
        require(page["evidence"] == symbol["evidence"] and page["next_offset"] is None,
                "Stored evidence differs from original")
        print("trace_context: stored evidence restored by ID")

        manifest = await call("trace_manifest", session_id=sid)
        records = {record["evidence_id"]: record for record in manifest["evidence"]}
        require(set(records) == {x["evidence_id"] for x in (index, search, symbol, diff, new)},
                "Manifest has missing or unexpected records")
        require(all(record["command"][0] == "trace" for record in records.values()),
                "Manifest missing native command")
        print(f"trace_manifest: {len(records)} unique evidence records")

        provenance = await call("trace_provenance", session_id=sid,
                                evidence_id=symbol["evidence_id"], offset=0)
        require(provenance["input_sha256"] == {"after.py": files["after.py"]},
                "Source hash mismatch")
        print("trace_provenance: after.py SHA-256 verified")
    finally:
        closed = await call("trace_session", action="close", session_id=sid)
        require(closed["status"] == "closed", "Session did not close")
        print("trace_session: closed")


async def demo():
    with tempfile.TemporaryDirectory(prefix="trace-demo-") as directory:
        work = Path(directory)
        fixture = work / "source"
        fixture.mkdir()
        private_home = work / "home"
        private_home.mkdir()
        (fixture / "before.py").write_text(BEFORE, encoding="utf-8")
        (fixture / "after.py").write_text(AFTER, encoding="utf-8")

        def hashes():
            return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in fixture.iterdir()}

        original = hashes()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-B", str(ROOT / "trace_mcp.py"), "--root", str(fixture)],
            cwd=private_home,
            env={"PATH": os.environ.get("PATH", os.defpath),
                 "HOME": str(private_home), "LANG": "C.UTF-8"},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as client:
                await investigate(client, original)
        require(hashes() == original, "Fixture changed during investigation")
        print("Source integrity: unchanged")
        print("TRACE_DEMO=PASS (9/9 real MCP tools; local stdio)")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(demo(), timeout=60))
