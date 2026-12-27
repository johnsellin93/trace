# Trace MCP

**Connect ChatGPT directly to your terminal.**

Bring AI-assisted debugging to your own machine or VM.
Trace MCP lets ChatGPT investigate your codebase using
targeted, verifiable source evidence — without manually
copying and pasting entire files.


Trace is an evidence-first debugging engine for ChatGPT and MCP clients. It
runs on your own machine or VM and returns targeted source evidence with
stable IDs, source hashes and an investigation history.

Connect it through OpenAI Secure MCP Tunnel, use local MCP over stdio, or keep
the original terminal workflow. **No generic shell tool. No source modification
tool.** You decide which source directory Trace may inspect.

[Quick start](#quick-start) · [Try the demo](#try-it-without-a-tunnel) ·
[Secure MCP setup](docs/MCP.md) · [CLI reference](docs/CLI.md) ·
[Security](SECURITY.md)

> **Status:** MCP feature-branch preview. The local adapter, automated installer
> and fresh public clone have passed tests on Linux. A live end-to-end test of
> the public installer with ChatGPT through an independent tunnel is still
> pending. The legacy CLI remains available on main.

## Why Trace?

Most debugging starts with a question, not a file. Trace enables the AI to
index a relevant subtree, narrow its hypothesis, extract exact implementations,
compare versions and verify the evidence before proposing a change.

```mermaid
flowchart LR
    A["ChatGPT / MCP client"] --> B["Secure tunnel or local stdio"]
    B --> C["Trace MCP"]
    C --> D["Native Trace CLI"]
    D --> E["Approved source"]
    D --> F["Evidence IDs + source hashes"]
    F --> C
    C --> A
```

| Capability | What Trace provides |
| --- | --- |
| Discover | Function coordinates and targeted text search |
| Extract | Complete named symbols and explicit line ranges |
| Compare | File and symbol-level differences |
| Batch | Up to eight typed evidence requests in one call |
| Track | Session-scoped IDs, evidence pagination and deduplication |
| Verify | Native command manifest and SHA-256 hashes of staged inputs |
| Control | Operator-selected source root and bounded read-only tools |

The source extraction happens locally. Selected evidence is returned to the
AI client; do not expose private or sensitive source unless you are authorized
to share it.

## Quick start

### 1. Get Trace

On Linux, install Python 3.10+ with venv/pip, Bash, zsh, ripgrep, Git, awk,
sed, Perl and diff. Clone Trace outside the source directory to be inspected:

```bash
git clone --branch feature/trace-mcp-tunnel https://github.com/johnsellin93/trace.git
cd trace
```

### 2. Choose a connection

**ChatGPT through a private Secure MCP Tunnel**

Create a dedicated tunnel and restricted runtime key in
[OpenAI Platform](https://platform.openai.com/settings/organization/tunnels).
Install the official [tunnel-client](https://github.com/openai/tunnel-client/releases/latest)
in your PATH; see the [step-by-step guide](docs/MCP.md#option-a-chatgpt-via-openai-secure-mcp-tunnel).

As an unprivileged user, run:

```bash
bash install-mcp.sh --root /path/to/approved-source \
  --tunnel-id tunnel_YOUR_ID --start
```

The installer creates an isolated Python environment, discovers all nine tools,
configures a private tunnel profile and starts the client. Enter the restricted
key at the hidden local prompt. Keep the process running and register Trace in
[ChatGPT Plugins](https://chatgpt.com/plugins). Account and workspace
permissions apply. [Connection, restart and refresh instructions](docs/MCP.md).

**Local MCP, without a tunnel or OpenAI runtime key**

```bash
bash install-mcp.sh --root /path/to/approved-source
```

Use the printed stdio configuration in a compatible MCP client. The
[CLI guide](docs/CLI.md#install) covers the original terminal-only setup.

### 3. Start an investigation

> Use Trace to investigate this regression. Start a session, index the relevant
> functions, batch the evidence requests, compare the affected implementations,
> and verify what changed. Do not modify the source.

See the [investigation protocol](PROTOCOL.md) for the full evidence-first workflow.

## Try it without a tunnel

This reproducible demo creates two harmless Python files in a temporary
directory, launches the real MCP server over stdio, and exercises every tool.
No ChatGPT connection, API key or real project is needed.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python -B examples/mcp_demo.py
```

The demo compares two versions of `normalize_name`, retrieves the exact
implementation, reuses an evidence ID without returning duplicate text, and
checks the associated source hash. It also verifies that the fixture remains
unchanged and closes the investigation.

Actual output from the local demo (excerpt):

```text
source: symbol
file: ./after.py
symbol: normalize_name
lines: 1-2
def normalize_name(value: str) -> str:
    return value.strip().casefold()

trace_batch: 2 requests, identical symbol reused without inline evidence
trace_manifest: 5 unique evidence records
trace_provenance: after.py SHA-256 verified
Source integrity: unchanged
TRACE_DEMO=PASS (9/9 real MCP tools; local stdio)
```

[Demo source](examples/mcp_demo.py) · [Tool reference](docs/MCP.md#tools)

## Evidence efficiency

A synthetic ten-symbol-read benchmark compares repeatedly resending the full
accumulated CLI evidence against MCP's incremental evidence delivery:

| Workflow | Evidence text |
| --- | ---: |
| Repeated accumulated evidence | 53,790 bytes |
| MCP evidence deltas | 9,780 bytes |
| Repeated identical evidence inline | 0 bytes |

**81.82% less evidence text in this scenario.** The benchmark does not measure
model tokens, subscription usage, cost, protocol overhead or search quality.

```bash
.venv/bin/python -B benchmarks/context_bytes.py
```

## Security and scope

Trace MCP is a bounded evidence interface, not a general remote execution
service. One source root is selected at launch. Sessions remain in memory
until closed or the process restarts. Trace stages permitted ordinary text
files in disposable workspaces and never invokes the native replacement mode.

The path filters and separate temporary workspace are **not a complete secret
scanner or OS sandbox**. Use a sanitized checkout, an unprivileged account and
read-only OS permissions; keep the tunnel private and its runtime key
restricted. [Security model and limits](SECURITY.md).

## Documentation

| Guide | Purpose |
| --- | --- |
| [MCP installation and tools](docs/MCP.md) | Tunnel, local stdio, refresh, troubleshooting |
| [Original CLI manual](docs/CLI.md) | Terminal, clipboard, logs, JSON and editor workflows |
| [Investigation protocol](PROTOCOL.md) | Discovery, hypothesis, evidence and modification boundaries |
| [Contributing](CONTRIBUTING.md) | Development, verification and reporting issues |

## License

GNU Affero General Public License v3.0 — [LICENSE](LICENSE).

Copyright © 2026 John Sellin.
