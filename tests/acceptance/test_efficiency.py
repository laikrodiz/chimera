"""Behavioral constraints for command and context costs. No wall-clock assertions."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tests")]
from chimera_engine.records import ChimeraError, Project, load_yaml
import test_v160


class Efficiency(unittest.TestCase):
    def setUp(self):
        self.g = test_v160.Gates()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def test_isolation_and_yaml_semantics(self):
        examples = ["scope: [x, y]\nref: &text [abc]\ncopy: *text\n",
                    'title: "résumé – €"\nnumber: 12\nallow: false\n', "date: 2042-10-12\nflag: off\n"]
        for text in examples:
            decoded = load_yaml(text, "fixture")
            self.assertEqual(decoded, yaml.safe_load(text))
            decoded.clear()
            self.assertEqual(load_yaml(text, "fixture"), yaml.safe_load(text))
        for bad in ("outer:\n  x: 1\n  x: 2", "check: a\ncheck: b", "a: [1, 2", "x: !!python/object:test {}"):
            with self.assertRaises(ChimeraError):
                load_yaml(bad, "bad fixture")

    def test_unchanged_size_and_timestamp_cannot_hide_new_code_or_rules(self):
        g = self.g
        def replace(path, before, after):
            stat = path.stat()
            self.assertIn(before, path.read_bytes())
            path.write_bytes(path.read_bytes().replace(before, after))
            self.assertEqual(stat.st_size, path.stat().st_size)
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))

        version = g.cli("--version").strip()
        replace(g.root / ".chimera/chimera_engine/__init__.py", version.encode(), b"9" * len(version))
        self.assertEqual(g.cli("--version").strip(), "9" * len(version))
        path = g.root / Project(g.root).get("F-A").path
        self.assertIn("Current service", g.cli("context", "T-A"))
        replace(path, b"Current service", b"Altered service")
        self.assertIn("Altered service", g.cli("context", "T-A"))

    def test_context_and_review_still_include_all_obligations(self):
        g = self.g
        g.record("RULE-X", type="rule", status="active", authority="Owner", source="Policy",
                 paths=["deliverables/**"])
        with (g.root / "knowledge/RULE-X.md").open("a") as out:
            out.write("All disputes go to the board. No local override, even on a holiday.\n")
        g.change("knowledge/T-A.md", out_of_scope=["No new authority."], skills=["knowledge/maintain"])
        g.plan()
        for text in (g.cli("brief", "T-A", "--role", "engineer"), str(g.inspect("plan"))):
            for part in ("All disputes go to the board.", "even on a holiday", "No new authority.",
                         "knowledge/maintain", "no-placeholders"):
                self.assertIn(part, text)
        self.assertIn("CONTEXT OVERFLOW", g.cli("context", "T-A", "--max-chars", "8", ok=False))

    def test_lightweight_version_does_not_load_workflow(self):
        # A non-timing check for an actual avoided operation in installed and source launches.
        for tool in (self.g.tool, ROOT / "tools/chimera.py", ROOT / ".chimera/chimera.py"):
            process = subprocess.run([sys.executable, "-B", "-X", "importtime", str(tool), "--version"],
                                     check=True, text=True, capture_output=True)
            self.assertNotIn("chimera_engine.local_work", process.stderr)
            self.assertNotIn("chimera_engine.parallel_run", process.stderr)
            self.assertEqual(process.stdout.strip(), self.g.cli("--version").strip())


if __name__ == "__main__":
    unittest.main()
