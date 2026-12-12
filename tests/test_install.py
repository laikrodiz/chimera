"""Installation and authority checks for the local package."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(
    os.environ.get(
        "TEST_CHIMERA_TOOL", Path(__file__).resolve().parents[1] / "tools/chimera.py"
    )
).resolve()


class Installation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run_tool("init", "--kind", "document")

    def run_tool(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", str(TOOL), "--root", str(self.root), *args],
            capture_output=True,
            text=True,
            cwd=self.root,
        )
        self.assertEqual(ok, result.returncode == 0, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout if ok else result.stderr)

    def test_preserve_project(self):
        (self.root / "PROJECT.md").write_text("Notes to retain.\n")
        with (self.root / "AGENTS.md").open("a") as f:
            f.write("\nDo not overwrite this instruction.\n")
        tracked = ("PROJECT.md", "AGENTS.md", "chimera.yml")
        initial = {k: (self.root / k).read_bytes() for k in tracked}
        for _ in range(2):
            self.run_tool("init", "--upgrade")
            self.assertEqual(self.run_tool("doctor")["version"], "3.4.0")
        self.assertEqual(initial, {k: (self.root / k).read_bytes() for k in tracked})

    def test_protected_project(self):
        p = self.root / "chimera.yml"
        before = p.read_text().replace("workflow: local", "workflow: github")
        p.write_text(before)
        self.run_tool("init", "--upgrade", ok=False)
        self.run_tool("status", ok=False)
        self.assertEqual(p.read_text(), before)

    def test_open_legacy_work(self):
        folder = self.root / ".chimera/local/work/TASK-007"
        folder.mkdir(parents=True)
        (folder / "start.json").write_text("{}")
        self.run_tool("init", "--upgrade", ok=False)

    def test_runtime_changes(self):
        p = self.root / ".chimera/chimera_engine/contract.py"
        with p.open("a") as f:
            f.write("\n# Local customization\n")
        self.run_tool("doctor", ok=False)
        self.run_tool("init", "--upgrade", ok=False)
        self.assertIn("Local customization", p.read_text())

    def test_installed_entry_point(self):
        cmd = [sys.executable, "-B", ".chimera/chimera.py"]
        p = subprocess.run(
            cmd + ["status"], cwd=self.root, capture_output=True, text=True, check=True
        )
        self.assertEqual(json.loads(p.stdout), {"status": "IDLE"})
        self.assertFalse((self.root / ".chimera/local").exists())
