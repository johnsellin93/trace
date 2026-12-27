"""Offline installer contract tests with real MCP and a recording tunnel double."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

TRACE = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.geteuid() == 0, "Installer deliberately refuses root")
class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "approved source"
        self.root.mkdir()
        (self.root / "example.py").write_text("def hello():\n    return 42\n")
        self.tools = self.base / "bin"
        self.tools.mkdir()
        self.data = self.base / "data"
        self.env = dict(os.environ, XDG_DATA_HOME=str(self.data),
                        PATH=str(self.tools) + os.pathsep + os.environ["PATH"],
                        CONTROL_PLANE_API_KEY="test-runtime-key",
                        CONTROL_PLANE_TUNNEL_ID="tunnel_OTHER",
                        OPENAI_ADMIN_KEY="test-admin-key",
                        OPENAI_API_KEY="test-api-key")
        # No PyPI access in unit tests. Use the already-installed MCP SDK while
        # still exercising the installer, its generated executable and real RPC.
        # Fresh venv + dependency installation is covered by the manual/CI smoke.
        self.executable("python3", f"""#!/bin/bash
if [[ "$1" == "-m" && "$2" == "venv" ]]; then
    mkdir -p "$3/bin"
    cat > "$3/bin/python" <<'STUB'
#!/bin/bash
if [[ "$1" == "-m" && "$2" == "pip" ]]; then
    [[ -z "${{CONTROL_PLANE_API_KEY:-}}${{OPENAI_API_KEY:-}}${{OPENAI_ADMIN_KEY:-}}" ]] || exit 91
    exec {shlex.quote(sys.executable)} -c 'import mcp'
fi
exec {shlex.quote(sys.executable)} "$@"
STUB
    chmod 700 "$3/bin/python"
    exit 0
fi
exec {shlex.quote(sys.executable)} "$@"
""")
        self.log = self.base / "tunnel.jsonl"
        self.executable("tunnel-client", f"""#!{sys.executable}
import json, os, sys
assert os.environ.get("CONTROL_PLANE_API_KEY") == "test-runtime-key"
assert "OPENAI_ADMIN_KEY" not in os.environ
assert "OPENAI_API_KEY" not in os.environ
assert "CONTROL_PLANE_TUNNEL_ID" not in os.environ
assert "test-runtime-key" not in " ".join(sys.argv)
with open({str(self.log)!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
""")

    def executable(self, name, content):
        path = self.tools / name
        path.write_text(content)
        path.chmod(0o700)

    def invoke(self, *args, ok=True):
        p = subprocess.run(["bash", str(TRACE / "install-mcp.sh"), *args],
                           env=self.env, text=True, capture_output=True, timeout=30)
        if ok:
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        else:
            self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def test_tunnel_setup_restart_and_isolation(self):
        p = self.invoke("--root", str(self.root), "--tunnel-id", "tunnel_TEST123", "--start")
        self.assertIn("TRACE_MCP_SMOKE=PASS", p.stdout)
        self.assertIn("TRACE_TUNNEL_PROFILE_CREATED=PASS", p.stdout)
        state = self.data / "trace-mcp" / "trace-mcp"
        commands = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([cmd[0] for cmd in commands], ["init", "doctor", "run"])
        init = commands[0]
        self.assertEqual(init[init.index("--tunnel-id") + 1], "tunnel_TEST123")
        self.assertEqual(init[init.index("--mcp-command") + 1], str(state / "mcp-server"))
        self.assertEqual(init[init.index("--profile-dir") + 1], str(state / "profiles"))
        self.assertEqual(init[init.index("--control-plane-api-key-ref") + 1], "env:CONTROL_PLANE_API_KEY")
        self.assertEqual(init[init.index("--health-listen-addr") + 1], "127.0.0.1:0")
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)
        for path in (state / "stdio.json", state / "mcp-server", state / "run-tunnel", state / "tunnel-exec.py"):
            self.assertNotIn("test-runtime-key", path.read_text())
        config = json.loads((state / "stdio.json").read_text())
        self.assertEqual(config["mcpServers"]["trace"]["command"], str(state / "mcp-server"))
        self.assertEqual((self.root / "example.py").read_text(), "def hello():\n    return 42\n")
        p = subprocess.run([str(state / "run-tunnel")], env=self.env,
                           text=True, capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 0, p.stderr)
        commands = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([cmd[0] for cmd in commands], ["init", "doctor", "run", "doctor", "run"])
        self.invoke("--root", str(self.root), "--tunnel-id", "tunnel_TEST123", ok=False)
        self.assertEqual(len(self.log.read_text().splitlines()), 5)

    def test_input_rejection_before_writes(self):
        for args in (("--root", "/"), ("--root", str(TRACE)),
                     ("--root", str(self.root), "--profile", "../escape"),
                     ("--root", str(self.root), "--start"),
                     ("--root", str(self.root), "--tunnel-id", "wrong")):
            with self.subTest(args=args):
                self.invoke(*args, ok=False)
        self.assertFalse(self.data.exists())

    def test_local_setup_needs_no_tunnel(self):
        (self.tools / "tunnel-client").unlink()
        p = self.invoke("--root", str(self.root))
        self.assertIn("TRACE_MCP_LOCAL_READY=PASS", p.stdout)
        state = self.data / "trace-mcp" / "trace-mcp"
        self.assertTrue((state / "stdio.json").is_file())
        self.assertFalse((state / "run-tunnel").exists())
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
