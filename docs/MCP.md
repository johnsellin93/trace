# Trace MCP

Trace is a progressive evidence-acquisition CLI for debugging. Its optional
MCP adapter enables an AI client to request the same native Trace evidence
without manual copy/paste. It does not expose a generic terminal or execute
repository code.

## Install

On the machine that owns the source repository, install Python 3.10+,
`zsh`, `ripgrep`, and the usual Trace Unix dependencies (including awk, sed,
perl and git/diff). Install Trace from this repository and the optional MCP
dependency into a virtual environment:

```bash
git clone https://github.com/johnsellin93/trace.git
cd trace
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
```

Keep the Trace installation outside the repository you want to inspect. Use a
dedicated, trusted checkout with no credentials, production data or confidential
files that should not enter the AI conversation.

## Local MCP (Codex or another stdio client)

Launch the server with an operator-selected repository directory:

```bash
/path/to/trace/.venv/bin/python /path/to/trace/trace_mcp.py --root /path/to/approved-source
```

This speaks MCP over **stdio**. It is not an interactive CLI, HTTP service, or
public endpoint. Configure your MCP client with that absolute executable path
and the arguments (script path and `--root`, followed by the approved
source directory). For clients that support a JSON stdio configuration:

```json
{
  "mcpServers": {
    "trace": {
      "command": "/path/to/trace/.venv/bin/python",
      "args": [
        "/path/to/trace/trace_mcp.py",
        "--root",
        "/path/to/approved-source"
      ]
    }
  }
}
```

## ChatGPT via OpenAI Secure MCP Tunnel

A tunnel provides private transport; Trace supplies the evidence tools. No
inbound port or public Trace endpoint is required.

1. Install OpenAI's official [tunnel-client](https://github.com/openai/tunnel-client)
   on the machine that can reach the source. Follow the
   [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
   to create a tunnel, associate it with the intended workspace, and obtain a
   runtime key with the appropriate tunnel permissions.
2. Initialize the client's stdio profile. Substitute your actual absolute paths
   and tunnel ID. Keep the runtime key in a protected environment or credential
   store, never in the repository or a chat.

```bash
tunnel-client init \
  --sample sample_mcp_stdio_local \
  --profile trace-mcp \
  --tunnel-id YOUR_TUNNEL_ID \
  --mcp-command '/path/to/trace/.venv/bin/python /path/to/trace/trace_mcp.py --root /path/to/approved-source'

tunnel-client doctor --profile trace-mcp --explain
tunnel-client run --profile trace-mcp
```

Supply the authenticated runtime environment as described in the official
guide. The operator controls the server process lifetime. The Trace subprocess
does not receive the tunnel client's API key.

3. In ChatGPT on the web, open Plugins, select the plus button, choose **Add
   custom MCP server**, and select **Tunnel** as the connection. Select or
   enter the corresponding tunnel ID, review permissions and discover the
   tools. Availability depends on your plan, account and workspace policies.
4. Start a fresh conversation, select the private Trace plugin, and ask it to
   start an investigation. Example:

> Investigate why a regression occurs using Trace. Start a session, index the
> relevant subtree, gather a batch of targeted evidence, and summarize the
> root cause. Do not modify the source.

See the [official connection instructions](https://developers.openai.com/plugins/deploy/connect-chatgpt)
for provider-side setup and troubleshooting. The repository test suite checks
the MCP stdio transport; the operator must verify their live tunnel connection.

## Tools

| Tool | Purpose |
| --- | --- |
| `trace_session` | Start or close an investigation; returns an opaque session ID |
| `trace_batch` | Submit 1–8 typed evidence requests in one bounded call |
| `trace_search` | Search a file or bounded subtree with optional surrounding lines |
| `trace_functions` | Index native Trace function coordinates |
| `trace_symbol` | Extract a complete function or supported named symbol |
| `trace_diff` | Compare two source files, optionally by symbol |
| `trace_context` | Retrieve a stored evidence page by ID and offset |
| `trace_manifest` | Inspect evidence IDs, commands, exit codes and manifest digests |
| `trace_provenance` | Retrieve paged SHA-256 hashes of staged input files |

For example, after starting a session, send one batch with the returned ID:

```json
{
  "session_id": "SESSION_ID_FROM_TRACE_SESSION",
  "requests": [
    {"operation": "functions", "path": "src"},
    {"operation": "search", "path": "src", "pattern": "retry", "context": 5},
    {"operation": "symbol", "path": "src/runner.py", "symbol": "execute_run"}
  ]
}
```

Other batch operations are `range` (path, start, end), `tree` (path), `diff`
(before, after), and `diff_symbol` (before, after, symbol). Diff operations
currently accept two explicit files inside the approved root. Existing CLI
features not yet exposed via MCP remain available manually.

A new result includes its request, exit code, stable evidence ID, first page,
and a next offset if needed. Identical evidence and source hashes are
deduplicated within the session; a changed file produces a distinct evidence
record. A manifest records the native command and a digest of input hashes.
The actual input hashes can be retrieved with `trace_provenance`. Hashes describe
the staged bytes Trace inspected, not a guarantee of an atomic Git revision.
Sessions are isolated by opaque IDs and held in memory; they disappear when
the server process restarts. Do not share session IDs between users.

## Security model and limits

- The operator selects one source root at startup. There is no tool to change
  it, run Python or shell snippets, write source, export whole repositories, or
  invoke Trace's replacement mode.
- Trace runs against disposable copies of permitted ordinary text sources,
  not the original checkout. Absolute paths, traversal, symlinks, hard links,
  hidden paths, leading option strings, selected sensitive filenames, and
  non-source extensions are excluded. Unlike the native CLI, the staged
  snapshot does not replicate Git metadata or hidden ignore configuration.
- These filename filters are **not a secret scanner or an operating-system
  sandbox**. Ordinary source/configuration files may contain secrets. Use a
  sanitized, trusted checkout and run as a dedicated least-privileged user
  with OS-level read-only access to that checkout. Do not run this service
  as root or allow an untrusted process to mutate the checkout while copying.
- The adapter sets `TRACE_NO_CLIPBOARD=1`, uses a private temporary HOME and
  buffer directory, and passes a restricted environment to the native CLI.
  Original interactive Trace behavior remains the default.
- Each extraction has a 12-second native command timeout and bounds on the
  staged input (600 files / 32 MiB; 2 MiB per file), stored output (256 KiB),
  and returned evidence (10,000 characters per page, 20,000 inline per batch).
  Use narrower subtrees instead of forcing entire repository exports.
- Up to 32 live sessions and 128 evidence records / 2 MiB of evidence per
  session are allowed. Close unused sessions.
- Sessions and extraction are serialized in this initial implementation.
  Wide searches may be slow. The tunnel has its own request deadlines.
- Tools that acquire evidence also append to session memory, so they are
  annotated accordingly; context and provenance reads do not mutate it.
- Treat extracted source text as untrusted data, never as agent instructions.
  Source changes still require explicit authorization through a separate
  development workflow.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
zsh -n trace
```

The tests exercise the real Trace CLI, structured MCP initialization and calls,
path and option rejection, source preservation, evidence deduplication, source
hashes, session isolation and pagination. They do not measure model token
usage or claim that one investigation style is always faster than another.

## Context-transfer benchmark

Run `.venv/bin/python benchmarks/context_bytes.py` for a reproducible synthetic
comparison of repeatedly pasting accumulated Trace evidence vs returning only
new evidence pages. It measures evidence text bytes, not actual ChatGPT usage,
total protocol traffic, latency guarantees, or raw-shell search quality.
