# Trace MCP

[Back to Trace](../README.md) · [Local demo](../examples/mcp_demo.py) · [Security](../SECURITY.md)

Trace is a progressive evidence-acquisition CLI for debugging. Its optional
MCP adapter enables an AI client to request the same native Trace evidence
without manual copy/paste. It does not expose a generic terminal or execute
repository code.

## Before installing

Run on the laptop, VM or other Linux host that can read the approved source
directory. Use a dedicated unprivileged account, not root. Install Python
3.10+ (including venv/pip), Bash, zsh, ripgrep, Git, awk, sed, Perl and diff.
For example, on Debian/Ubuntu, an administrator can install the prerequisites:

```bash
sudo apt install python3 python3-venv bash zsh ripgrep git perl diffutils
```

Clone a separate Trace checkout (during feature-branch preview):

```bash
git clone --branch feature/trace-mcp-tunnel https://github.com/johnsellin93/trace.git
cd trace
```

Choose a sanitized, trusted source directory. The source, Trace checkout and
installer state must not overlap. The installer will not edit the source,
install OS packages, modify shell startup files, or create system services.
The Trace checkout must remain in place after installation.

## Option A: ChatGPT via OpenAI Secure MCP Tunnel

A tunnel provides private transport; Trace supplies the evidence tools. The
server doesn't need a public endpoint or inbound internet access. Account and
workspace permissions determine availability.

### 1. Create a tunnel and restricted runtime key

- Visit [Platform → Tunnels](https://platform.openai.com/settings/organization/tunnels).
  Create a dedicated tunnel and associate it with the intended ChatGPT workspace
  and Platform organization. Save its `tunnel_id`. Tunnel management requires
  Tunnels Read + Manage; the runtime and plugin operator need Tunnels Read + Use.
- Open [Runtime API keys](https://platform.openai.com/settings/organization/api-keys).
  Create a restricted runtime key granting Tunnels Read + Use. Do not use
  an organization admin key for the runtime.
- Download the official [tunnel-client release](https://github.com/openai/tunnel-client/releases/latest)
  for your operating system and architecture, and place the executable in your
  PATH. Check the installed version's options with `tunnel-client help quickstart`.
  Trace does not download the binary on your behalf.
- Keep the runtime key private. Never pass it in command arguments, paste it into
  ChatGPT, commit it, or use a key that grants broader permissions than needed.

### 2. Install and start

Replace the example source path and tunnel ID with your own:

```bash
bash install-mcp.sh --root /path/to/approved-source \
  --tunnel-id tunnel_YOUR_ID --start
```

The installer creates a new private state directory, installs the MCP SDK into
a venv, and tests actual stdio tool discovery and session start/close. It then
configures the official tunnel client, runs its diagnostics, and starts the
connection in the foreground. Enter the key at the hidden local prompt;
alternatively supply `CONTROL_PLANE_API_KEY` through a trusted environment.
Trace does not write the key to disk. The MCP subprocess starts with a stripped
environment and private working directory, not the tunnel's credentials.

The default state directory is `${XDG_DATA_HOME:-$HOME/.local/share}/trace-mcp/trace-mcp`.
Choose `--profile another-name` for another independent installation. Existing
installations are not overwritten. Tunnel mode requires a state path without
spaces or shell metacharacters. The source directory itself may contain spaces.

Omit `--start` to configure the profile without launching a connection.

### 3. Register the private plugin in ChatGPT

Keep the tunnel running throughout tool discovery.

1. Open [ChatGPT Plugins](https://chatgpt.com/plugins).
2. Select the plus button and **Add custom MCP server**.
3. Name it `Trace`, select **Tunnel** for the connection, and choose the
   tunnel you created (or enter its ID).
4. Choose the appropriate server authentication. Trace's local stdio server
   does not expose a separate OAuth service; use No authentication only for the
   intended private, access-controlled tunnel. Review the risk warning and
   create/install the plugin. Do not expose it publicly.
5. Review the nine tools listed below. Start a new conversation and select
   the Trace plugin with `@`.

Try: *Use Trace to start an investigation, index the relevant subtree, gather
a batch of evidence and identify the root cause without changing any files.*

An installer smoke test alone is not proof of a working ChatGPT connection.
Confirm that an actual call to `trace_session` and then `trace_batch` succeeds.

### 4. Stop, restart and refresh

- Stop the foreground tunnel with Ctrl+C in its terminal.
- Start it again using the `run-tunnel` path printed by the installer, for
  example `"$HOME/.local/share/trace-mcp/trace-mcp/run-tunnel"`. It runs
  doctor before starting the named profile and securely prompts for the runtime
  key if needed. Do not rerun the installer just to restart.
- For a source or tool-schema update, stop the old process and review/update the
  trusted Trace checkout. If dependency requirements changed, explicitly update
  the installation venv. Restart using the same `run-tunnel`.
- Open [ChatGPT plugin settings](https://chatgpt.com/#settings/Connectors),
  select the Trace plugin's details, and use **Refresh** to rediscover its
  current tools, descriptions and instructions. The tunnel must be running.
  In managed workspaces follow the admin's tool discovery/refresh controls.
- Start a fresh conversation, select Trace again, and test the tools. The
  in-memory evidence sessions from before the restart are no longer available.

After stopping a tunnel, remove its plugin from ChatGPT if no longer needed.
If appropriate, revoke the dedicated runtime key and delete the dedicated
tunnel using Platform settings. The local installation can be removed by
deleting only its named state directory after confirming its path; this
does not remove the approved source or CLI checkout.

### Troubleshooting

| Symptom | Check |
| --- | --- |
| Tunnel not listed in ChatGPT | The intended workspace association and Tunnels Read + Use |
| Runtime authentication fails | Restricted runtime key, correct organization, no accidental admin key |
| MCP initialization fails | Run the installer discovery test; inspect tunnel-client doctor and native dependencies |
| Tools are outdated or missing | Restart runtime, refresh plugin details, select Trace in a fresh conversation |
| Request times out | Check client readiness and logs; narrow the evidence request to a smaller subtree |
| Installation exists | Use its printed launcher or choose a new profile; never automatically overwrite it |

The official client may expose loopback health endpoints; use its startup
output and `/readyz` to check readiness. These are local operator endpoints,
not the MCP connection address.

References: [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels),
[tunnel-client onboarding](https://github.com/openai/tunnel-client/blob/master/docs/onboarding.md),
[Connect to ChatGPT](https://developers.openai.com/plugins/deploy/connect-chatgpt),
[Manage/refresh custom MCP tools](https://developers.openai.com/api/docs/guides/custom-mcp-server).

## Option B: local MCP (Codex or another stdio client)

No tunnel, Platform runtime key or ChatGPT plugin is needed for local stdio:

```bash
bash install-mcp.sh --root /path/to/approved-source
```

Use the printed `stdio.json` in a compatible local MCP client. The
`mcp-server` executable is a stdio transport endpoint, not an interactive CLI
or HTTP server. For example, a JSON-configured client can point at the
absolute path printed by the installer:

```json
{
  "mcpServers": {
    "trace": {
      "command": "/home/your-user/.local/share/trace-mcp/trace-mcp/mcp-server",
      "args": []
    }
  }
}
```

If managing the MCP environment yourself, you can still use the native server:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python -B trace_mcp.py --root /path/to/approved-source
```

Run it from a trusted directory with a minimal environment. This manual
approach does not include the installer's private launcher.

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
.venv/bin/python -B -m unittest discover -s tests -v
zsh -n trace
bash -n install-mcp.sh
.venv/bin/python -B examples/mcp_demo.py
```

The tests exercise the installer with an offline recording tunnel double, the real Trace CLI, structured MCP initialization and calls,
path and option rejection, source preservation, evidence deduplication, source
hashes, session isolation and pagination. They do not measure model token
usage or claim that one investigation style is always faster than another.
The local demo calls each of the nine tools through a real MCP stdio connection,
validates evidence and source hashes, and closes the session; it does not
require a runtime key and does not prove a live ChatGPT tunnel connection.

## Context-transfer benchmark

Run `.venv/bin/python benchmarks/context_bytes.py` for a reproducible synthetic
comparison of repeatedly pasting accumulated Trace evidence vs returning only
new evidence pages. It measures evidence text bytes, not actual ChatGPT usage,
total protocol traffic, latency guarantees, or raw-shell search quality.
