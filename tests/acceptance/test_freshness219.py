"""Exercise launch boundaries with real checks, review and delivery."""
import json
import subprocess
import os
from unittest.mock import patch
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2110  # noqa: E402
from chimera_engine.policy import Policy  # noqa: E402
from chimera_engine.records import ChimeraError  # noqa: E402


class Freshness(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)
        self.build_log = self.g.root.with_suffix(".build219")
        self.addCleanup(self.build_log.unlink, missing_ok=True)
        self.product = self.g.root / "dist/totals.txt"

    def prepare(self, isolated=True, *, smoke=False):
        g = self.g
        g.put(".gitignore", "dist/\n")
        build = ("from pathlib import Path\n"
                 f"with open({str(self.build_log)!r},'a') as f: print('built',file=f)\n"
                 "p=Path('dist/totals.txt')\np.parent.mkdir(exist_ok=True)\n"
                 "p.write_text(Path('src/a.py').read_text())\n")
        commands = {"build": dict(command=[sys.executable, "-c", build],
                                  reusable=True, outputs=["dist/totals.txt"])}
        if smoke:
            commands["live"] = dict(command=[sys.executable, "-c",
                                    "from pathlib import Path; assert Path('dist/totals.txt').read_text() == 'value=1'"],
                                    reusable=False)
        g.setup_check(reviewed=True, also=commands,
                      extra="assert 'value=' in Path('src/a.py').read_text()\n",
                      **({"snapshot": ["src", "tests"]} if isolated else {}))
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(self.counts(), (1, 1))
        g.witness("from pathlib import Path\nassert Path('dist/totals.txt').read_text()=='value=1'")
        g.decide("result", who="Bob")

    def counts(self):
        return self.g.calls(), len(self.build_log.read_text().splitlines())

    def test_isolated_check_before_output_runs_once_through_review(self):
        g = self.g
        self.prepare(smoke=True)
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")
        checks = json.loads(g.report.read_text())["checks"]
        self.assertEqual(checks["always/live"]["execution"]["reason"], "reuse_disabled")
        self.product.write_text("changed")
        g.cli("move", "T-A", "delivered", ok=False)
        g.cli("finish", "T-A")
        self.assertEqual(self.product.read_text(), "value=1")
        self.assertEqual(self.counts(), (1, 2))
        g.put("src/a.py", "wrong")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.check()["state"], "failing")
        g.cli("move", "T-A", "delivered", ok=False)

    def test_nonisolated_result_keeps_output_dependency(self):
        self.prepare(isolated=False)
        self.g.cli("finish", "T-A")
        self.assertEqual(self.counts(), (2, 1))

    def test_produced_file_in_owned_snapshot_cannot_inherit_a_pass(self):
        g = self.g
        g.put(".gitignore", "src/generated.txt\n")
        build = dict(command=[sys.executable, "-c",
                     "from pathlib import Path; Path('src/generated.txt').write_text('built')"],
                     reusable=True, outputs=["src/generated.txt"])
        g.setup_check(reviewed=True, snapshot=["tests", "src"], also={"build": build})
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 1)
        self.assertTrue((g.root / "src/generated.txt").exists())
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.check()["state"], "invalid")
        self.assertFalse(g.report.with_name("request.json").exists())

    def _check_indirect_output(self, target, test, *, executable=sys.executable, env=()):
        """A project tool or configured variable can connect a copy to the build."""
        g = self.g
        g.software()
        g.put(".gitignore", ".venv/\ndist/\n.chimera/local/\n")
        g.put("tests/scan.py", g.script + test)
        build = ("from pathlib import Path\n"
                 f"p=Path({target!r}); p.parent.mkdir(parents=True, exist_ok=True)\n"
                 "p.write_bytes(Path('src/a.py').read_bytes())\n")
        checks = {"verify-a": dict(command=[sys.executable, "-c", build], reusable=True,
                                   covers=["src/**"], outputs=[target]),
                  "scan": dict(command=[str(executable), "tests/scan.py"], env=list(env),
                               reusable=True, snapshot=["tests"], covers=["tests/**"])}
        g.change("chimera.yml", checks=checks, always=["scan"])
        g.focus()
        g.cli("start", "T-A")
        g.put("src/a.py", "value=1")
        g.cli("finish", "T-A")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 1)
        g.put("src/a.py", "value=2")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 2)
        self.assertEqual(g.check("always/scan")["state"], "failing")

    def test_explicit_module_search_path(self):
        with patch.dict(os.environ, PYTHONPATH=str(self.g.root / "dist")):
            self._check_indirect_output("dist/generated.py", "import generated\nassert generated.value == 1",
                                        env=["PYTHONPATH"])

    def test_configured_environment_names_an_output(self):
        with patch.dict(os.environ, REPORT=str(self.g.root / "dist/answer")):
            self._check_indirect_output("dist/answer", "import os\nassert Path(os.environ['REPORT']).read_text()=='value=1'",
                                        env=["REPORT"])

    def test_project_interpreter_imports_generated_module(self):
        venv = self.g.root / ".venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv], check=True)
        py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        site = subprocess.check_output([py, "-c", "import sysconfig;print(sysconfig.get_path('purelib'))"], text=True)
        target = (Path(site.strip()).resolve().relative_to(self.g.root.resolve()) / "generated.py").as_posix()
        self._check_indirect_output(target, "import generated\nassert generated.value == 1", executable=py)

    def test_search_path_in_project(self):
        with patch.dict(os.environ, PATH=str(self.g.root / "dist") + os.pathsep + os.environ["PATH"]):
            self._check_indirect_output("dist/answer",
                                        "import os\nassert (Path(os.get_exec_path()[0])/'answer').read_text()=='value=1'")


    def test_review_is_not_a_reuse_policy(self):
        with self.assertRaisesRegex(ChimeraError, "reusable"):
            Policy(dict(version=1, workflow="local", checks={"run": dict(command=["true"], reusable="review")}))

    def test_failed_reassessment_never_revives_old_pass(self):
        g = self.g
        g.set_probe()
        g.setup_check(reviewed=True, reusable=False,
                      extra=f"if len(Path({str(g.log)!r}).read_text().splitlines()) == 2:\n"
                            f"    Path({str(g.version)!r}).unlink()\n    raise SystemExit(1)\n")
        g.cli("finish", "T-A", ok=False)
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        old = g.version.read_text()
        g.cli("finish", "T-A", "--reassess", "Observe a second reading", ok=False)
        self.assertEqual(g.calls(), 2)
        self.assertFalse(g.report.with_name("request.json").exists())
        g.version.write_text(old)
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(g.calls(), 3)
        self.assertIn("verify-a", json.loads(g.report.read_text())["unstable"])
        g.cli("move", "T-A", "delivered", ok=False)
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(g.calls(), 4)


if __name__ == "__main__":
    unittest.main()
