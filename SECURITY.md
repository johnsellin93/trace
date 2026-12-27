# Security

Trace MCP is a bounded evidence interface, not a remote administration tool.

## Trust boundaries

- Run Trace as a dedicated unprivileged user against a sanitized, trusted
  source checkout. Give that user read-only OS access to the approved source
  whenever possible.
- Keep the Trace checkout and installation state separate from the source.
  Review the checkout before launching it. Do not allow an untrusted process
  to modify the source while the adapter is copying it.
- A session ID is an opaque investigation handle, not a user authentication
  credential. Use a private, access-controlled connection and do not share
  session IDs across users.
- Tunnel transport keeps the server off a public inbound endpoint. It does
  not eliminate the trust you place in the connected AI client: requested
  evidence is transmitted to that client. Only expose source you may share.
- Use a dedicated tunnel and a restricted runtime key. Keep publishing
  credentials, organization admin keys and production secrets out of the
  MCP process and its source directory.

## What the MCP adapter restricts

The tool surface exposes typed evidence requests, not arbitrary terminal
commands, source writes or a source-root selector. The native CLI is invoked
with explicit arguments against temporary copies, a restricted environment,
no clipboard and a private buffer directory. The adapter rejects traversal,
absolute and hidden paths, symlinks, hard links and selected sensitive names.

Input, output, session and execution limits keep evidence extraction bounded.
Hashes describe the staged inputs, not an atomic snapshot of changing source
or a deployed release. For current limits, see the
[MCP guide](docs/MCP.md#security-model-and-limits).

These restrictions are defense in depth, **not an OS sandbox, secret scanner,
multi-user authentication system or security certification**. Ordinary source
can contain credentials or prompt-injection text. The operator must choose
appropriate OS permissions, connection access and source content.

The legacy CLI has separate behavior and intentionally includes modification
commands for authorized users. Those commands are not available through Trace MCP.

## Reporting vulnerabilities

Use the repository's [Security page](https://github.com/johnsellin93/trace/security)
to report privately if private vulnerability reporting is enabled. Otherwise
contact the maintainer privately before publishing exploit details. Do not
include actual runtime keys, credentials, customer source or personal data in
a public issue.

Useful reports include the affected commit, runtime versions, minimal synthetic
fixture, exact reproduction steps and expected versus observed behavior.
