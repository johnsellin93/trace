#!/usr/bin/env bash
# User-scoped Trace MCP setup. No sudo, system services or source writes.
set +x
set -euo pipefail
umask 077

usage() {
    cat <<'EOF'
Usage: bash install-mcp.sh --root /approved/source
       bash install-mcp.sh --root /approved/source --tunnel-id tunnel_... [--profile NAME] [--start]

Creates a new private installation and tests real MCP tool discovery.
Without --tunnel-id, configures local stdio only.
With --tunnel-id, initializes an existing OpenAI tunnel's private profile.
--start runs doctor and starts the tunnel in the foreground.
Use a new --profile for a second installation. Existing profiles are never overwritten.
EOF
}

die() { printf 'Trace MCP: %s\n' "$*" >&2; exit 1; }

ROOT=
PROFILE=trace-mcp
TUNNEL_ID=
START=0
while (( $# )); do
    case "$1" in
        --root|--profile|--tunnel-id)
            (( $# >= 2 )) || die "Missing value for $1"
            case "$1" in
                --root) ROOT=$2 ;;
                --profile) PROFILE=$2 ;;
                --tunnel-id) TUNNEL_ID=$2 ;;
            esac
            shift 2 ;;
        --start) START=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown argument: $1" ;;
    esac
done

(( EUID != 0 )) || die "Run as a dedicated unprivileged user, not root"
[[ -n "$ROOT" ]] || die "--root is required"
[[ "$PROFILE" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}$ ]] || die "Invalid profile name"
[[ -z "$TUNNEL_ID" || "$TUNNEL_ID" =~ ^tunnel_[a-zA-Z0-9]+$ ]] || die "Invalid tunnel ID"
(( ! START )) || [[ -n "$TUNNEL_ID" ]] || die "--start requires --tunnel-id"

# Never let package installation or the native MCP subprocess inherit these keys.
RUNTIME_KEY=${CONTROL_PLANE_API_KEY-}
unset CONTROL_PLANE_API_KEY OPENAI_API_KEY OPENAI_ADMIN_KEY
# RUNTIME_KEY is a shell-local value, even if a variable by that name was exported.
export -n RUNTIME_KEY

for tool in python3 zsh rg awk sed perl git diff; do
    command -v "$tool" >/dev/null || die "Missing dependency: $tool"
done
PYTHON=$(command -v python3)
TRACE_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
STATE_BASE=${XDG_DATA_HOME:-"$HOME/.local/share"}/trace-mcp

# Canonicalize paths and reject overlapping trust boundaries before writing.
PATHS=$("$PYTHON" -I - "$ROOT" "$TRACE_DIR" "$STATE_BASE" "$PROFILE" <<'PY'
import os
from pathlib import Path
import sys

if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ is required")
root = Path(sys.argv[1]).resolve(strict=True)
trace = Path(sys.argv[2]).resolve(strict=True)
state = Path(sys.argv[3]).resolve() / sys.argv[4]
def overlap(a, b):
    return a == b or a in b.parents or b in a.parents

if not root.is_dir() or root in (Path("/"), Path.home().resolve()):
    raise SystemExit("Choose a dedicated source directory, not / or HOME")
if not os.access(root, os.R_OK | os.X_OK):
    raise SystemExit("Source directory is not readable")
if overlap(root, trace) or overlap(root, state) or overlap(trace, state):
    raise SystemExit("Source, Trace checkout and installation must be separate")
if any(any(ord(c) < 32 for c in str(p)) for p in (root, state, trace)):
    raise SystemExit("Paths with control characters are unsupported")
print(root)
print(state)
PY
) || die "Invalid source or installation path"
ROOT=${PATHS%%$'\n'*}
STATE=${PATHS#*$'\n'}

TC=
if [[ -n "$TUNNEL_ID" ]]; then
    TC=$(command -v tunnel-client) || die "Install the official tunnel-client first: https://github.com/openai/tunnel-client/releases/latest"
    # The upstream stdio command parser receives a string, not an argv array.
    # Restrict the launcher path to unambiguous characters rather than guessing its quoting.
    [[ "$STATE" =~ ^/[a-zA-Z0-9_./-]+$ ]] || die "Tunnel mode requires a state path without spaces or shell metacharacters"
fi

for f in trace trace_mcp.py requirements-mcp.txt; do
    [[ -f "$TRACE_DIR/$f" ]] || die "Missing $TRACE_DIR/$f"
done
mkdir -p -- "$(dirname -- "$STATE")"
mkdir -m 700 -- "$STATE" || die "Installation already exists or cannot be created: $STATE"
trap 'printf "Installation incomplete; inspect %s or choose a new --profile.\n" "$STATE" >&2' ERR

mkdir -m 700 -- "$STATE/runtime" "$STATE/profiles"
"$PYTHON" -m venv "$STATE/venv"
VPY="$STATE/venv/bin/python"
"$VPY" -m pip install -r "$TRACE_DIR/requirements-mcp.txt"

# Separate HOME and cwd prevent loading an unrelated .env or shell startup.
# Preserve a trusted tool PATH for zsh and ripgrep, but discard all secrets.
{
    printf '#!/usr/bin/env bash\nset -euo pipefail\ncd -- %q\n' "$STATE/runtime"
    printf 'exec env -i HOME=%q PATH=%q LANG=C.UTF-8 %q -I -B %q --root %q\n' \
        "$STATE/runtime" "$PATH" "$VPY" "$TRACE_DIR/trace_mcp.py" "$ROOT"
} > "$STATE/mcp-server"
chmod 700 "$STATE/mcp-server"

# Local real JSON-RPC discovery + a session lifecycle, without reading user source.
"$VPY" -I -B - "$STATE/mcp-server" <<'PY'
import asyncio
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def smoke():
    async with stdio_client(StdioServerParameters(command=sys.argv[1])) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            expected = {"trace_session", "trace_batch", "trace_search", "trace_functions",
                        "trace_symbol", "trace_diff", "trace_context", "trace_manifest",
                        "trace_provenance"}
            names = {t.name for t in (await session.list_tools()).tools}
            if names != expected:
                raise RuntimeError(f"Unexpected tool discovery: {names}")
            opened = await session.call_tool("trace_session", {"action": "start"})
            if opened.isError:
                raise RuntimeError("Session initialization failed")
            sid = opened.structuredContent["session_id"]
            closed = await session.call_tool("trace_session", {"action": "close", "session_id": sid})
            if closed.isError:
                raise RuntimeError("Session close failed")
            print("TRACE_MCP_SMOKE=PASS (9 tools, session start/close)")
asyncio.run(asyncio.wait_for(smoke(), timeout=20))
PY

"$VPY" -I -B - "$STATE/mcp-server" "$STATE/stdio.json" <<'PY'
import json
from pathlib import Path
import sys
Path(sys.argv[2]).write_text(json.dumps({"mcpServers": {"trace": {
    "command": sys.argv[1], "args": []}}}, indent=2) + "\n")
PY

printf 'TRACE_MCP_LOCAL_READY=PASS\nLocal client config: %s/stdio.json\n' "$STATE"

if [[ -n "$TUNNEL_ID" ]]; then
    # execve passes the runtime key in the environment, never command arguments.
    # Ignore ambient tunnel overrides and use the explicitly selected profile.
    cat > "$STATE/tunnel-exec.py" <<'PY'
import os
import sys

allowed = ("PATH", "LANG", "CONTROL_PLANE_API_KEY", "HTTPS_PROXY", "HTTP_PROXY",
           "NO_PROXY", "https_proxy", "http_proxy", "no_proxy", "SSL_CERT_FILE",
           "SSL_CERT_DIR")
env = {name: os.environ[name] for name in allowed if name in os.environ}
env["HOME"] = sys.argv[1]
os.chdir(sys.argv[1])
os.execve(sys.argv[2], sys.argv[2:], env)
PY

    # If not supplied via the environment, request the key on the local TTY.
    if [[ -z "$RUNTIME_KEY" ]]; then
        printf 'Restricted tunnel runtime API key (hidden): ' >/dev/tty
        IFS= read -rs RUNTIME_KEY </dev/tty || die "Runtime key input failed"
        printf '\n' >/dev/tty
    fi
    [[ -n "$RUNTIME_KEY" ]] || die "Runtime key is empty"
    export CONTROL_PLANE_API_KEY="$RUNTIME_KEY"
    unset RUNTIME_KEY
    "$VPY" -I -B "$STATE/tunnel-exec.py" "$STATE/runtime" "$TC" init \
        --sample sample_mcp_stdio_local \
        --profile-dir "$STATE/profiles" --profile "$PROFILE" \
        --tunnel-id "$TUNNEL_ID" \
        --control-plane-api-key-ref env:CONTROL_PLANE_API_KEY \
        --health-listen-addr 127.0.0.1:0 \
        --mcp-command "$STATE/mcp-server"

    {
        printf '#!/usr/bin/env bash\nset +x\nset -euo pipefail\n'
        cat <<'EOF'
if [[ -z "${CONTROL_PLANE_API_KEY:-}" ]]; then
    printf 'Restricted tunnel runtime API key (hidden): ' >/dev/tty
    IFS= read -rs CONTROL_PLANE_API_KEY </dev/tty
    printf '\n' >/dev/tty
fi
[[ -n "$CONTROL_PLANE_API_KEY" ]] || exit 1
export CONTROL_PLANE_API_KEY
EOF
        printf '%q -I -B %q %q %q doctor --profile-dir %q --profile %q --explain\n' \
            "$VPY" "$STATE/tunnel-exec.py" "$STATE/runtime" "$TC" "$STATE/profiles" "$PROFILE"
        printf 'exec %q -I -B %q %q %q run --profile-dir %q --profile %q\n' \
            "$VPY" "$STATE/tunnel-exec.py" "$STATE/runtime" "$TC" "$STATE/profiles" "$PROFILE"
    } > "$STATE/run-tunnel"
    chmod 700 "$STATE/run-tunnel"
    printf 'TRACE_TUNNEL_PROFILE_CREATED=PASS\nStart or restart: %q\n' "$STATE/run-tunnel"
    printf 'Connect in ChatGPT: https://chatgpt.com/plugins\n'
    trap - ERR
    if (( START )); then
        exec "$STATE/run-tunnel"
    fi
    unset CONTROL_PLANE_API_KEY
fi
trap - ERR
printf 'Setup complete. Live ChatGPT discovery still needs to be verified.\n'
