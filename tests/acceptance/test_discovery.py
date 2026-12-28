"""Public command help and recovery, including refusal without side effects."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v170
from chimera_engine.cli import ROUTES, build_parser
from chimera_engine.records import CHAIN


class Discovery(unittest.TestCase):
    def help_text(self, *args):
        with tempfile.TemporaryDirectory() as td:
            out = subprocess.check_output(
                [sys.executable, "-B", ROOT / "tools/chimera.py", *args, "--help"],
                cwd=td, text=True, env=dict(os.environ, HOME=td, CHIMERA_OFFLINE="1", COLUMNS="80"))
            self.assertEqual(list(Path(td).iterdir()), [])
            return out

    def test_complete_compact_index(self):
        actions = build_parser()._actions
        commands = next(a.choices for a in actions if isinstance(a, argparse._SubParsersAction))
        self.assertEqual(len(commands), 35)
        page = self.help_text()
        # The 2.15 index had over 2500 characters. Keep one usable index.
        self.assertLess(len(page), 1450)
        names = re.findall(r"(?<![\w-])[a-z]+(?:-[a-z]+)*(?![\w-])", page)
        for name in commands:
            self.assertIn(name, names)
        for flag in ("--version", "--root", "--as-of", "--help"):
            self.assertIn(flag, page)
        for term in ("provisional", "protected", "preview"):
            self.assertIn(term, page.lower())

    def test_both_plan_forms_and_real_options(self):
        page = self.help_text("plan")
        self.assertRegex(page, r"plan ROUTE TASK-ID")
        self.assertRegex(page, r"plan ROUTE --submit")
        for term in (*ROUTES, "nonblank", "secret", "--also", "--start", "--review",
                     "--max-chars", "--integration", "cli.md", "delivery", "permission"):
            self.assertIn(term, page.lower())
        self.assertEqual(self.help_text("plan", "product", "--submit"), page)
        self.assertEqual(build_parser().parse_args(["plan", "feature", "T-A"]).ids, ["T-A"])
        self.assertEqual(build_parser(submitting=True).parse_args(
            ["plan", "product", "--submit", "--integration", "both"]).ids, [])

    def test_move_discloses_limits_and_actual_states(self):
        page = " ".join(self.help_text("move").lower().split())
        for term in (*CHAIN, "cancelled", "delivery.ref", "finish", "local", "delivered", "github"):
            self.assertIn(term, page)
        self.assertRegex(page, r"(never|no[t]?|cannot|doesn't) (deploy|publish|ship)")
        self.assertNotRegex(page, r"next:?\s+move ")

    def test_guesses_do_not_invoke_real_commands(self):
        g = test_v170.Protections()
        self.addCleanup(g.doCleanups)
        g.setUp()
        def contents():
            return {f.relative_to(g.root): f.read_bytes() for f in g.root.rglob("*")
                    if f.is_file() and "__pycache__" not in f.parts}
        before = contents()
        for verb in ("deliver", "deploy", "publish", "seal"):
            self.assertIn("invalid choice", g.cli(verb, "T-A", ok=False))
            self.assertEqual(before, contents())

    def test_reconcile_empty_extra_and_required_ids(self):
        g = test_v170.Protections()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.components()
        g.focus()
        g.cli("start", "T-A")
        path = g.root / ".chimera/local/work/T-A/reasons.json"
        bad = '{"ARCH-B":"Not in scope"}'
        response = g.cli("reconcile", "T-A", stdin=bad, ok=False)
        self.assertRegex(response.lower(), r"(nothing|no .*(records?|reasons?))")
        self.assertFalse(path.exists())
        g.cli("reconcile", "T-A", stdin="{}")
        original = path.read_bytes()
        g.put("deliverables/guide.md", "Updated directory")
        response = g.cli("reconcile", "T-A", stdin=bad, ok=False)
        for item in ("ARCH-A", "F-A"):
            self.assertIn(item, response)
        self.assertEqual(path.read_bytes(), original)
        g.cli("reconcile", "T-A", stdin='{"ARCH-A":"Same page format","F-A":"Same lookup behavior"}')
        self.assertNotEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
