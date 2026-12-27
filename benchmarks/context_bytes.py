#!/usr/bin/env python3
"""Illustrative repeatable measurement: cumulative resend vs evidence deltas.

Not a model token benchmark, and not a comparison of code-search quality.
"""
import json
from pathlib import Path
import tempfile
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trace_mcp import TraceEngine, EvidenceRequest

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp)
        for i in range(10):
            (source / f"module_{i}.py").write_text(
                f"def investigate_{i}(value):\n"
                + "    value += 1\n" * 50 + "    return value\n"
            )
        engine = TraceEngine(source, ROOT / "trace")
        sid = engine.session("start")["session_id"]
        cumulative = manual = delta = 0
        start = time.monotonic()
        for i in range(10):
            request = EvidenceRequest(operation="symbol", path=f"module_{i}.py", symbol=f"investigate_{i}")
            item = engine.batch(sid, [request])["results"][0]
            if "error" in item or item["next_offset"] is not None:
                raise RuntimeError(item)
            size = len(item["evidence"].encode())
            cumulative += size
            manual += cumulative
            delta += size
        # A retry of the previous extraction returns its existing evidence ID.
        repeat = engine.batch(sid, [request])["results"][0]
        if not repeat["duplicate"] or repeat["evidence"]:
            raise RuntimeError("Repeat did not deduplicate")
        print(json.dumps({
            "scenario": "10 independent symbol reads; compare cumulative evidence resend with only newly acquired evidence",
            "rounds": 10,
            "manual_cumulative_evidence_bytes": manual,
            "mcp_delta_evidence_bytes": delta,
            "evidence_byte_reduction_percent": round(100 * (1-delta/manual), 2),
            "repeat_inline_evidence_bytes": len(repeat["evidence"].encode()),
            "elapsed_seconds": round(time.monotonic()-start, 3),
            "qualification": "Synthetic fixture; evidence text only, excludes protocol overhead, model tokens and reasoning."
        }, indent=2))


if __name__ == "__main__":
    main()
