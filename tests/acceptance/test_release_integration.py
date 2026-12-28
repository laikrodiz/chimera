"""Check the real handoff between a complete plan and the installed skill."""
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import yaml
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "tests")]
import test_v260  # noqa: E402
import release  # noqa: E402


class Integration(unittest.TestCase):
    def test_one_run_per_unchanged_suite_on_approved_handoff(self):
        # Count real subprocess executions across review. The log lives outside the checked tree.
        config = yaml.safe_load((ROOT / "chimera.yml").read_text())
        self.assertTrue({"git", "node"} <= set(config["environment"]["commands"]))
        for check in ("doctor", "prepare-release", "release-integration"):
            self.assertFalse(config["checks"][check]["reusable"])
        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        log = Path(home.name) / "calls"
        checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
        suites = ["unit-tests", "adversarial-tests"]
        for name in suites:
            spec = config["checks"][name]
            self.assertTrue(spec["reusable"])
            self.assertIn("evals/regress.py", spec["command"])
            self.assertIn("evals", spec["snapshot"])
            g.put(name + ".py", f"with open({str(log)!r},'a') as f: print({name!r},file=f)\n")
            checks[name] = dict(spec, command=[sys.executable, "-B", name + ".py"], covers=["deliverables/**"],
                                snapshot=[name + ".py", "deliverables"])
        g.change("chimera.yml", checks=checks, always=suites)
        task = {"outcome": "Prepare guide", "source": ["F-A"], "owns": ["deliverables/guide.md"],
                "delivery": {"ref": "preview"}, "check": "no-placeholders", "proves": ["readiness", "authorization"]}
        g.cli("plan", "release", "--submit", stdin=json.dumps({"request": "Prepare a guide.", "tasks": [task]}))
        tid = "TASK-001"

        def approve(stage, person):
            info = json.loads(g.cli("review", stage, tid))
            g.cli("review", stage, tid, "--approve", "--by", person, "--revision", info["revision"],
                  stdin=json.dumps({key: f"Fixture {stage} observation for {key}" for key in info["required"]}))

        approve("plan", "Violet")
        g.cli("start", tid)
        g.put("deliverables/guide.md", "Terms apply.\n")
        self.assertIn("review result", g.cli("finish", tid, ok=False))
        self.assertCountEqual(log.read_text().splitlines(), suites)
        approve("result", "Clover")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", tid))
        release.completed(g.root, tid)
        self.assertCountEqual(log.read_text().splitlines(), suites)
        g.put("deliverables/guide.md", "Changed terms.\n")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, tid)
        g.cli("move", tid, "delivered", ok=False)
        g.cli("finish", tid, ok=False)
        self.assertCountEqual(log.read_text().splitlines(), suites * 2)

    def test_partial_and_changed_requests_stop_before_packaging(self):
        # The fixture has its own engine, review identities and evidence.
        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.split()
        g.put("deliverables/guide.md", "Find.")
        g.cli("finish", "T-A")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.put("deliverables/book.md", "Book.")
        g.cli("finish", "T-A", "T-B", ok=False)
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.decide("result", who="Birch")
        g.cli("finish", "T-A", "T-B")
        files = release.completed(g.root, "T-B")
        self.assertIn("deliverables/guide.md", files)
        g.put("deliverables/guide.md", "New instructions.")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-B")

    def test_installable_guidance_from_skill_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            project = root / "new project"
            project.mkdir()
            zip_path = root / "skill.zip"
            release.skill_archive(ROOT, zip_path)
            with ZipFile(zip_path) as z:
                z.extractall(root)
            tool = root / "chimera/scripts/tools/chimera.py"
            env = dict(os.environ, HOME=td, CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
            def cmd(*args):
                return subprocess.check_output([sys.executable, "-B", *args], env=env, cwd=project, text=True)
            cmd(tool, "--root", ".", "init", "--kind", "document")
            checker = project / ".chimera/chimera.py"
            self.assertEqual(cmd(checker, "--version").strip(), "2.17.0")
            self.assertIn("plan ROUTE --submit", cmd(checker, "plan", "--help"))
            self.assertIn("delivery.ref", cmd(checker, "move", "--help"))
            self.assertIn("Doctor: OK", cmd(checker, "doctor"))
            self.assertIn("build/automate", cmd(checker, "impact", "--situation", "repetition"))
            self.assertNotIn("build/automate", cmd(checker, "impact", "--situation", "Manual approval required"))
            refs = Path(".agents/skills/chimera/references")
            for name in ("principles.md", "build.md", "coordinate.md", "verify.md",
                         "cli.md", "plan.md", "routing.md", "deliver.md", "amend.md", "setup.md"):
                self.assertEqual((project / refs / name).read_bytes(), (ROOT / refs / name).read_bytes())
            self.assertIn("](build.md#automate)", (project / refs / "principles.md").read_text())
            # Negating a guard must fail even if all the expected nouns survive.
            build = (project / refs / "build.md").read_text().split("## implement\n")[1].split("\n## ")[0]
            self.assertIn("Never skip required checks, rereads on recovery or independent review.", build)
            effort = (project / refs / "product.md").read_text().split("## prioritize\n")[1].split("\n## ")[0]
            self.assertIn("Time never changes required checks, review or approval.", effort)
            self.assertFalse((project / "evals").exists())


if __name__ == "__main__":
    unittest.main()
