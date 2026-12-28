"""Verify the boundary between private command inputs and the whole reviewed request."""
import json
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v2110
from chimera_engine.policy import Policy
from chimera_engine.records import ChimeraError
from chimera_engine.verify import run_check


class Snapshots(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        self.base = dict(command=[sys.executable, "-B", "tests/run.py"], reusable=True,
                         covers=["src/**"], snapshot=["src", "tests"])

    def test_selected_inputs_and_output_do_not_escape(self):
        g = self.g
        g.put("report.md", "one")
        g.put("src/config", "good")
        g.software()
        g.change("knowledge/T-A.md", owns=["src/**", "report.md"])
        g.put("tests/verify-a.py", g.script +
            "assert not any(Path(n).exists() for n in ('report.md', '.git', 'knowledge', '.chimera'))\n"
            "assert Path('src/config').read_text()=='good'\n"
            "Path('out.txt').write_text('private')\n")
        checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
        checks["verify-a"].update(reusable=True, snapshot=["src", "tests"], covers=["src/**"])
        checks["report"] = dict(command=[sys.executable, "-c", "assert open('report.md').read().strip() in ('one','two')"],
                                covers=["report.md"], reusable=False)
        g.change("chimera.yml", checks=checks, always=["report"])
        g.focus()
        g.cli("start", "T-A")
        g.put("src/a.py", "value=1")
        g.cli("check", "T-A")
        self.assertFalse((g.root / "out.txt").exists())
        g.put("report.md", "two")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 1)
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")
        g.put("src/other", "new")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 2)
        (g.root / "src/a.py").chmod(0o755)
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 3)
        g.put("src/config", "bad")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.check()["state"], "failing")
        g.put("src/config", "good")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 5)

    def test_unselected_edit_requires_a_new_verdict(self):
        g = self.g
        g.put("report.md", "one")
        g.setup_check(snapshot=["src", "tests"], reviewed=True)
        for text in ("one", "two"):
            g.put("report.md", text)
            self.assertIn("review result", g.cli("finish", "T-A", ok=False))
            info = g.inspect("result")
            g.witness("from pathlib import Path\nassert Path('src/a.py').read_text()=='value=1'\n"
                      f"assert Path('report.md').read_text()=={text!r}", rev=info["revision"])
            g.decide("result", who="Verifier Bob", info=info)
            self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
            self.assertEqual(g.calls(), 1)
            if text == "one":
                g.put("report.md", "two")
                g.cli("move", "T-A", "delivered", ok=False)
        g.cli("move", "T-A", "delivered")

    def test_reject_ambiguous_partial_or_external_selection(self):
        def policy(**changes):
            Policy(dict(version=1, workflow="local", checks={"run": dict(self.base, **changes)}))

        policy()
        for value in (None, [], "src", [None], ["."], [".."], ["src/**"], ["src/"], ["src", "src"],
                      ["/tmp"], ["src\\test"], ["src", "tests", "tests/run.py"], [".git"], [".chimera/local"]):
            with self.subTest(value=value), self.assertRaises(ChimeraError):
                policy(snapshot=value)
        for change in (dict(reusable=False), dict(outputs=["out"]), dict(covers=["outside/**"]),
                       dict(command=["python3", "outside/check.py"]), dict(command=["python3", "../check.py"])):
            with self.subTest(change=change), self.assertRaises(ChimeraError):
                policy(**change)

    def test_missing_linked_and_hidden_inputs_fail_closed(self):
        g = self.g
        g.put("tests/run.py", "pass\n")
        def invalid():
            self.assertEqual(run_check(g.root, "run", self.base).state, "invalid")
        invalid()
        g.put("src/a", "ok")
        self.assertEqual(run_check(g.root, "run", self.base).state, "passing")
        (g.root / "src/link").symlink_to("../tests/run.py")
        invalid()
        (g.root / "src/link").unlink()
        g.put(".gitignore", "src/hidden\n")
        g.put("src/hidden", "unlisted")
        invalid()

    def test_invalid_snapshot_stales_delivery_before_and_after_finish(self):
        g = self.g
        g.put(".gitignore", "*.ignored\n")
        g.put("data/policy", "one")
        g.setup_check(snapshot=["src", "tests", "data"])
        g.cli("finish", "T-A")
        g.put("data/unlisted.ignored", "later")
        g.cli("move", "T-A", "delivered", ok=False)
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.check()["state"], "invalid")
        self.assertNotEqual(json.loads(g.report.read_text())["result"], "verified")
        self.assertEqual(g.calls(), 1)
        g.cli("move", "T-A", "delivered", ok=False)
        (g.root / "data/unlisted.ignored").unlink()
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 2)
        (g.root / "data/link").symlink_to("../src", target_is_directory=True)
        g.cli("move", "T-A", "delivered", ok=False)
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.check()["state"], "invalid")
        g.cli("move", "T-A", "delivered", ok=False)

    def test_own_suites_share_neither_results_nor_the_report(self):
        text = (ROOT / ".agents/skills/chimera/references/records.md").read_text()
        for term in ("snapshot", "reusable: false", "covers", "outputs"):
            self.assertIn(term, text)
        checks = yaml.safe_load((ROOT / "chimera.yml").read_text())["checks"]
        for name in ("unit-tests", "adversarial-tests"):
            spec = checks[name]
            self.assertIn("snapshot", spec)
            self.assertIn("tests", spec["snapshot"])
            self.assertNotIn("docs", spec["snapshot"])
            self.assertNotIn("knowledge", spec["snapshot"])
            self.assertTrue(spec["reusable"])
        self.assertNotEqual(checks["unit-tests"]["command"], checks["adversarial-tests"]["command"])
        for name in ("prepare-release", "doctor", "release-integration"):
            self.assertNotIn("snapshot", checks[name])


if __name__ == "__main__":
    unittest.main()
