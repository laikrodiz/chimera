"""Regression contracts for 2.21 safe continuation handoff and fresh bug discoverability."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "tests"), str(REPO / "engine")]
import test_v160  # noqa: E402

class Guidance221(unittest.TestCase):
    """Public CLI contracts for status --handoff safety and plan --help / --submit --start."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.logs = Path(temp.name)
        self.g = test_v160.Gates()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def _setup_single_task(
        self,
        *,
        independent_review="on",
        with_probe=False,
        delivery_ref=None,
        reusable=True,
    ):
        g = self.g
        g.record("F-MAIN", type="feature", status="active")
        g.put("src/app.py", "VALUE = 1\n")
        check_log = self.logs / "check_runs.log"
        probe_log = self.logs / "probe_runs.log"
        g.put(
            "tests/test_app.py",
            f"from pathlib import Path\n"
            f"with open({str(check_log)!r}, 'a', encoding='utf-8') as f: f.write('app\\n')\n"
            f"assert 'VALUE = 2' in Path('src/app.py').read_text(encoding='utf-8')\n",
        )
        checks = {
            "app-check": dict(
                command=[sys.executable, "-B", "tests/test_app.py"],
                covers=["src/app.py"],
                reusable=reusable,
            )
        }
        env_cfg = {}
        if with_probe:
            g.put(
                "tools_probe.py",
                f"with open({str(probe_log)!r}, 'a', encoding='utf-8') as f: f.write('probe\\n')\n"
                f"print('probe-v1')\n",
            )
            env_cfg = {"commands": {"runtime_tool": [sys.executable, "-B", "tools_probe.py"]}}
        g.change(
            "chimera.yml",
            independent_review=independent_review,
            coverage={"code_requires_command_check": True},
            acceptance_tests=["tests/test_*.py"],
            checks=checks,
            always=[],
            environment=env_cfg,
        )
        task = {
            "outcome": "Update app value safely",
            "source": ["F-MAIN"],
            "owns": ["src/app.py"],
            "lines": [1],
            "check": "app-check",
        }
        if delivery_ref:
            task["delivery"] = {"ref": delivery_ref}
        return task, check_log, probe_log

    def _approve(self, stage, tid, actor):
        info = json.loads(self.g.cli("review", stage, tid))
        if stage == "result" and info.get("witness_required"):
            self.g.cli(
                "witness",
                tid,
                "--by",
                actor,
                "--revision",
                info["revision"],
                stdin="from pathlib import Path\nassert 'VALUE = 2' in Path('src/app.py').read_text()\n",
            )
        obs = {k: f"Fixture {stage} observation for {k}" for k in info["required"]}
        self.g.cli(
            "review",
            stage,
            tid,
            "--approve",
            "--by",
            actor,
            "--revision",
            info["revision"],
            stdin=json.dumps(obs),
        )
        return info

    def test_handoff_long_request_flags_truncation_and_gives_full_path(self):
        """Requests past the handoff display limit must explicitly signal TRUNCATED and stay bounded."""
        task, check_log, _ = self._setup_single_task(independent_review="off")
        filler = "Keep deterministic formatting and clean output across all modules. " * 18
        late_exclusion = "EXCLUSION: Do not modify archived/legacy.txt."
        long_request = f"Update VALUE in src/app.py to 2. {filler}{late_exclusion}"
        self.assertGreater(len(long_request), 1000)

        self.g.cli(
            "plan",
            "feature",
            "--submit",
            "--start",
            stdin=json.dumps({"request": long_request, "tasks": [task]}),
        )
        out = self.g.cli("status", "TASK-001", "--handoff")

        self.assertRegex(out, r"(?i)\btruncated\b")
        self.assertIn(".chimera/local/work/TASK-001/plan.json", out)
        self.assertNotIn(late_exclusion, out)
        self.assertLess(len(out), len(long_request))
        self.assertFalse(check_log.exists())

    def test_handoff_short_request_not_marked_truncated(self):
        """Short requests appear in full without a false truncation warning."""
        task, _, _ = self._setup_single_task(independent_review="off")
        short_request = "Update VALUE in src/app.py to 2. Do not touch README.md."
        self.g.cli(
            "plan",
            "feature",
            "--submit",
            "--start",
            stdin=json.dumps({"request": short_request, "tasks": [task]}),
        )
        out = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("Do not touch README.md.", out)
        self.assertNotRegex(out, r"(?i)\btruncated\b")
        self.assertIn(".chimera/local/work/TASK-001/plan.json", out)

    def test_handoff_reports_unknown_probes_and_no_privilege_without_running_commands(self):
        """Handoff must remain read-only, flag unprobed environment tools, and disclaim permissions."""
        task, check_log, probe_log = self._setup_single_task(
            independent_review="on",
            with_probe=True,
            delivery_ref="staging-release",
        )
        self.g.cli(
            "plan",
            "feature",
            "--submit",
            stdin=json.dumps({"request": "Update VALUE in src/app.py to 2.", "tasks": [task]}),
        )
        self._approve("plan", "TASK-001", "PlanReviewer")
        self.g.cli("start", "TASK-001")
        self.g.put("src/app.py", "VALUE = 2\n")
        self.g.cli("finish", "TASK-001", ok=False)  # Pending result review
        self._approve("result", "TASK-001", "ResultReviewer")

        checks_before = len(check_log.read_text().splitlines())
        probes_before = len(probe_log.read_text().splitlines()) if probe_log.exists() else 0

        out = self.g.cli("status", "TASK-001", "--handoff")

        self.assertEqual(len(check_log.read_text().splitlines()), checks_before)
        probes_after = len(probe_log.read_text().splitlines()) if probe_log.exists() else 0
        self.assertEqual(probes_after, probes_before)
        self.assertFalse((self.g.root / ".chimera/local/work/TASK-001/request.json").exists())

        self.assertRegex(out, r"(?i)(no (approval|permission)|grants no|does not (grant|authorize))")
        self.assertRegex(out, r"(?i)(not rechecked|not checked|unprobed|unknown|effects? not known)")

    def test_handoff_pending_review_and_identity_separation(self):
        """Pending plan or result review must route to independent review, never bypass to finish/start."""
        task, _, _ = self._setup_single_task(independent_review="on")
        self.g.cli(
            "plan",
            "feature",
            "--submit",
            stdin=json.dumps({"request": "Update VALUE in src/app.py to 2.", "tasks": [task]}),
        )

        plan_handoff = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST PENDING", plan_handoff)
        self.assertIn("review plan TASK-001", plan_handoff)
        self.assertNotIn("REQUEST VERIFIED", plan_handoff)
        self.assertRegex(plan_handoff, r"(?i)(verifier|independent|cannot act as|self-approv)")

        self._approve("plan", "TASK-001", "PlanReviewer")
        self.g.cli("start", "TASK-001")
        self.g.put("src/app.py", "VALUE = 2\n")
        self.g.cli("finish", "TASK-001", ok=False)

        result_handoff = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST PENDING", result_handoff)
        self.assertIn("review result TASK-001", result_handoff)
        self.assertNotIn("REQUEST VERIFIED", result_handoff)
        self.assertRegex(result_handoff, r"(?i)(verifier|independent|cannot act as|self-approv)")

    def test_handoff_unchanged_local_continuation_and_stale_negative_control(self):
        """After result approval, handoff gives exact runnable finish command; later edits invalidate it."""
        task, check_log, _ = self._setup_single_task(independent_review="on", reusable=True)
        self.g.cli(
            "plan",
            "feature",
            "--submit",
            stdin=json.dumps({"request": "Update VALUE in src/app.py to 2.", "tasks": [task]}),
        )
        self._approve("plan", "TASK-001", "PlanReviewer")
        self.g.cli("start", "TASK-001")
        self.g.put("src/app.py", "VALUE = 2\n")
        self.g.cli("finish", "TASK-001", ok=False)
        self._approve("result", "TASK-001", "ResultReviewer")

        cont = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST PENDING", cont)
        self.assertIn("finish TASK-001", cont)
        self.assertIn("app-check", cont)
        self.assertRegex(cont, r"(?i)(no (approval|permission)|grants no|does not (grant|authorize))")

        fin = self.g.cli("finish", "TASK-001")
        self.assertIn("REQUEST VERIFIED", fin)
        self.assertEqual(len(check_log.read_text().splitlines()), 1)

        done = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST VERIFIED", done)
        self.assertRegex(done, r"(?i)(no (approval|permission)|grants no|does not (grant|authorize))")

        self.g.put("src/app.py", "VALUE = 3\n")
        stale = self.g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST PENDING", stale)
        self.assertNotIn("REQUEST VERIFIED", stale)
        self.assertIn("finish TASK-001", stale)

    def test_new_regression_report_distinguishes_proven_restorations(self):
        import test_v190
        g = test_v190.Regression()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.setup_files({}, {"probe": ["src/**", "tests/probe.py"]}, [("probe", g.proof)])
        g.put("tests/probe.py", "from pathlib import Path\n"
              "if 'old' in [Path('src', f).read_text() for f in ('a', 'b')]:\n"
              "    print('CHIMERA_REGRESSION AC-1')\n    raise SystemExit(1)\n")
        out = g.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(set(g.report()["restored"]), {"src/a", "src/b"})
        self.assertIn("tests/probe.py", out)
        self.assertNotIn("didn't see them fail", out)
        self.assertIn("Restored originals detected", out)
        self.assertIn("probe", out)

    def test_unproven_script_keeps_its_warning(self):
        import test_v190
        g = test_v190.Regression()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.setup_files({}, {"probe": ["src/**", "tests/probe.py"], "other": ["src/**", "tests/other.py"]},
                      [("probe", g.proof), ("other", [])])
        g.put("tests/probe.py", "from pathlib import Path\nif 'old' in [Path('src', f).read_text() for f in ('a', 'b')]:\n"
              "    print('CHIMERA_REGRESSION AC-1')\n    raise SystemExit(1)\n")
        g.put("tests/other.py", "# Checks nothing.\n")
        out = g.cli("finish", "T-A")
        tell = next(x for x in out.splitlines() if x.startswith("Tell the user"))
        self.assertIn("Restored originals detected by probe", tell)
        self.assertNotRegex(tell, r"didn't see them fail[^—]*tests/probe\.py")
        self.assertRegex(tell, r"didn't see them fail[^—]*tests/other\.py")

    def test_finish_resolves_mixed_runs_without_opening_a_receipt(self):
        import test_v2110
        g = test_v2110.Executions()
        g.setUp()
        self.addCleanup(g.doCleanups)
        sample = self.logs / "samples"
        script = f"with open({str(sample)!r}, 'a') as f: f.write('x')"
        g.setup_check(reviewed=True, also={"sample": dict(command=[sys.executable, "-c", script], reusable=False)})
        g.cli("finish", "T-A", ok=False)
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        summary = g.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", summary)
        self.assertIn("1 run · 1 reused", summary)
        self.assertIn("Ran: sample", summary)
        self.assertIn("Reused: verify-a", summary)
        self.assertEqual((g.calls(), sample.read_text()), (1, "xx"))

    def test_plan_help_reveals_bug_regression_syntax_and_submit_start(self):
        """plan --help must expose --submit --start and bug regression evidence requirements/path."""
        out = self.g.cli("plan", "--help")
        self.assertIn("--submit", out)
        self.assertIn("--start", out)
        self.assertRegex(out, r"(?i)(regression|CHIMERA_REGRESSION)")
        self.assertRegex(out, r"(?i)(reproduction|proves|software-regression-checks|cli\.md)")

    def test_fresh_bug_plan_submit_start_and_review_negative_control(self):
        """plan bug --submit --start starts unreviewed bugs in one step, but never bypasses review when on."""
        g = self.g
        g.record("F-CALC", type="feature", status="active")
        g.put("src/calc.py", "def double(n):\n    return n + 1\n")
        g.put(
            "tests/test_calc.py",
            "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path('src').resolve()))\n"
            "import calc\n"
            "if calc.double(3) != 6:\n"
            "    print('CHIMERA_REGRESSION AC-1')\n"
            "    raise SystemExit(1)\n",
        )
        checks = {
            "calc-test": dict(
                command=[sys.executable, "-B", "tests/test_calc.py"],
                covers=["src/calc.py"],
                reusable=True,
            )
        }
        g.change(
            "chimera.yml",
            independent_review="off",
            coverage={"code_requires_command_check": True},
            acceptance_tests=["tests/test_*.py"],
            checks=checks,
            always=[],
        )
        payload = {
            "request": "Fix double(3) returning 4 instead of 6.",
            "tasks": [
                {
                    "outcome": "Fix double() calculation bug",
                    "source": ["F-CALC"],
                    "owns": ["src/calc.py"],
                    "acceptance": [
                        {
                            "lines": [1],
                            "expect": "double(3) returns 6 and catches the prior bug",
                            "check": "calc-test",
                            "proves": ["reproduction", "cause", "regression"],
                        }
                    ],
                }
            ],
        }
        out = g.cli("plan", "bug", "--submit", "--start", stdin=json.dumps(payload))
        self.assertTrue((g.root / ".chimera/local/work/TASK-001/start.json").is_file())
        self.assertIn("TASK-001", out)

        g2 = test_v160.Gates()
        g2.setUp()
        self.addCleanup(g2.doCleanups)
        g2.record("F-CALC", type="feature", status="active")
        g2.put("src/calc.py", "def double(n):\n    return n + 1\n")
        g2.put("tests/test_calc.py", "raise SystemExit(0)\n")
        g2.change(
            "chimera.yml",
            independent_review="on",
            coverage={"code_requires_command_check": True},
            acceptance_tests=["tests/test_*.py"],
            checks=checks,
            always=[],
        )
        out2 = g2.cli("plan", "bug", "--submit", "--start", stdin=json.dumps(payload))
        self.assertFalse((g2.root / ".chimera/local/work/TASK-001/start.json").exists())
        self.assertIn("review plan TASK-001", out2)

if __name__ == "__main__":
    unittest.main()
