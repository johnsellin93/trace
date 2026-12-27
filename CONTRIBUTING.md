# Contributing to Trace

Contributions to the native evidence engine, MCP adapter, installation and
documentation are welcome. Begin with a small, reproducible investigation or
a clear user-facing improvement. Keep modifications isolated from evidence
acquisition and follow the [protocol](PROTOCOL.md).

## Local development

Use an unprivileged Linux account with the prerequisites in the
[MCP guide](docs/MCP.md#before-installing).

```bash
git clone --branch feature/trace-mcp-tunnel https://github.com/johnsellin93/trace.git
cd trace
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
```

Check the native CLI, installer, test suite and real local MCP demo:

```bash
zsh -n trace
bash -n install-mcp.sh
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B examples/mcp_demo.py
.venv/bin/python -B benchmarks/context_bytes.py
```

No OpenAI key or live tunnel is required. Installer unit tests use an offline
tunnel-client double; the demo uses actual MCP stdio and temporary source files.
The CI workflow runs these checks on Linux. A real ChatGPT tunnel still needs
separate live acceptance testing when the transport or setup changes.

## Pull requests

- Explain the problem and the intended change; avoid unrelated edits.
- Include a synthetic regression fixture or a test for changed behavior.
- Keep the CLI compatible and document any MCP contract or operational changes.
- Preserve the read-only MCP interface, source-root boundary, execution limits
  and evidence provenance; explicitly flag any proposed changes to them.
- Include verification commands and results. Do not treat an evidence-text
  benchmark as a measurement of tokens or subscription usage.

For ordinary issues, include a small synthetic reproducer and runtime versions.
For security issues, follow [SECURITY.md](SECURITY.md). Do not upload proprietary
repositories, credentials, unrestricted logs or tunnel runtime keys.
