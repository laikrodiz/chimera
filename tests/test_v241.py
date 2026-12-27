"""Local verification, lifecycle and migration checks. Review identities are test fixtures."""
import contextlib
import io
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_v240
from chimera_engine import cli, local_work as work
from chimera_engine.records import Project


class Verification(unittest.TestCase):
    fixture = test_v240.Release
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    focus = fixture.focus
    change = fixture.change
    decide = fixture.decide
    inspect = fixture.inspect
    reviewed = fixture.reviewed
    plan = fixture.plan
    task = fixture.task
    record = fixture.record
    criterion = fixture.criterion
    software = fixture.software
    set_probe = fixture.set_probe
    report = fixture.report

    def test_one_validation_per_status_snapshot_no_shared_task_errors(self):
        self.reviewed(True)
        project = Project(self.root)
        with patch.object(project, "issues", wraps=project.issues) as validate, \
             contextlib.redirect_stdout(io.StringIO()):
            cli._print_run_board(project)
            self.assertEqual(validate.call_count, 1)
            cli._print_run_board(project)
            self.assertEqual(validate.call_count, 2)
        shared = project.issues()
        snap = work.working_files(project)
        with patch.object(work, "readiness", side_effect=[["only A"], []]):
            a, b = [work._assess(project, snap, project.task(t), issues=shared) for t in ("T-A", "T-B")]
        self.assertIn("only A", a.errors)
        self.assertNotIn("only A", b.errors)
        self.assertFalse(shared[0])

    def test_last_task_blocks_the_whole_wave_before_commands_or_acceptance(self):
        self.set_probe()
        self.put("tests/verify-a.py", f"open({str(self.marker)!r},'a').write('a')\n")
        self.record("C-B", type="component", status="active", paths=["src/b.py"])
        self.cli("plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request)
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        for key in "ab":
            self.put(f"src/{key}.py", "value=1\n")
        out = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("C-B", out)
        self.assertIn("T-B", out)
        self.assertFalse(self.marker.exists(), out)
        self.assertFalse(self.report.exists())
        self.assertEqual(Project(self.root).task("T-A").status, "active")
        self.cli("reconcile", "T-B", stdin='{"C-B":"The public inputs and default are unchanged."}')
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.assertEqual(self.marker.read_text().count("a"), 1)

    def test_unrelated_blockers_are_reported_together(self):
        self.set_probe()
        self.change("knowledge/T-A.md", acceptance=[
            self.criterion(), dict(id="AC-2", lines=[1], source=["F-A"], method="manual", expect="Actual color")
        ])
        self.record("C-B", type="component", status="active", paths=["src/b.py"])
        self.cli("plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request)
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("src/b.py", "value=2")
        out = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("observation required", out)
        self.assertIn("C-B", out)
        self.assertFalse(self.marker.exists())

    def test_critical_source_requires_sensitivity_before_plan(self):
        self.software()
        self.record("R-1", type="rule", status="active", critical=True,
                    authority="Owner", source="Policy", paths=["src/a.py"])
        criterion = self.criterion(source=["F-A", "R-1"])
        self.change("knowledge/T-A.md", acceptance=[criterion])
        before = (self.root / "knowledge/T-A.md").read_bytes()
        out = self.focus(ok=False)
        for word in ("T-A", "AC-1", "R-1", "sensitivity"):
            self.assertIn(word, out)
        self.assertFalse(self.report.with_name("plan.json").exists())
        self.assertEqual(before, (self.root / "knowledge/T-A.md").read_bytes())
        self.change("knowledge/T-A.md", acceptance=[dict(criterion, sensitivity="mutant")])
        self.focus()

    def test_lost_path_blocks_even_with_reason_but_old_debt_does_not(self):
        self.set_probe()
        self.put("src/a.py", "value=1")
        self.record("C-A", type="component", status="active", paths=["src/a.py", "src/ancient.py"])
        self.focus()
        self.cli("start", "T-A")
        (self.root / "src/a.py").unlink()
        self.cli("reconcile", "T-A", stdin='{"C-A":"A generic loader now provides this result."}')
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("src/a.py", out)
        self.assertNotIn("ancient.py", out)
        self.assertFalse(self.marker.exists())
        self.change("knowledge/C-A.md", paths=["src/ancient.py"], summary="Use the generic loader.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_new_unmapped_implementation_is_advisory_without_policy(self):
        self.software()
        self.record("C-OLD", type="component", status="active", paths=["src/old.py"])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        out = self.cli("finish", "T-A")
        self.assertIn("component path", out)
        self.assertIn("src/a.py", out)
        self.assertNotIn("old.py", out)
        self.assertNotIn("component path", self.cli("status", "T-A"))

    def test_doctor_surfaces_migration_even_with_a_broken_record_and_hidden_tool(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.put(".gitignore", ".runtime/\n")
        self.put(".runtime/check", "#!/bin/sh\nexit 1\n")
        self.change("chimera.yml", checks={"run": {"command": ["./.runtime/check"], "covers": ["src/**"]}},
                    always=["run"])
        self.record("C-A", type="component", status="active", paths=["src/moved.py"])
        self.put("knowledge/invalid.md", "---\nbroken: [\n---\n")
        out = self.cli("doctor", ok=False)
        for word in ("invalid.md", "C-A", "src/moved.py", ".runtime/check", "environment.commands"):
            self.assertIn(word, out)
        self.change("chimera.yml", environment={"commands": {"tool": ["./.runtime/check", "--version"]}})
        self.assertNotIn("environment.commands", self.cli("doctor", ok=False))

    def test_bad_record_does_not_hide_unrelated_backlog_or_missing_scripts(self):
        self.software()
        self.put("knowledge/invalid.md", "---\nbroken: [\n---\n")
        self.change("knowledge/T-A.md", implements=["F-A"], status="delivered", delivery={"ref": "sample"})
        self.change("knowledge/T-B.md", implements=["F-A"])
        (self.root / "tests/verify-b.py").unlink()
        out = self.cli("doctor", ok=False)
        for word in ("invalid.md", "T-B: proposal", "tests/verify-b.py"):
            self.assertIn(word, out)

    def test_upgrade_preview_flags_stale_component_without_editing_it(self):
        self.record("C-1", type="component", status="active", paths=["src/old.py"])
        path = self.root / "knowledge/C-1.md"
        before = path.read_bytes()
        from helpers import PACKAGE
        self.tool = PACKAGE / "tools/chimera.py"
        for flags in (["--dry-run"], []):
            out = self.cli("--root", str(self.root), "init", "--upgrade", *flags)
            self.assertIn("src/old.py", out)
            self.assertEqual(before, path.read_bytes())

    def test_parallel_finish_preserves_barriers_order_and_fresh_runs(self):
        self.software()
        import yaml
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        script = ("from pathlib import Path\nimport sys,time\n"
                  "root=Path('.chimera/local')\n"
                  "name,other=sys.argv[1:]\n"
                  "p=root/name\np.open('a').write('x')\n"
                  "for _ in range(300):\n"
                  " if (root/other).exists() and len((root/other).read_text())>=len(p.read_text()):break\n"
                  " time.sleep(.01)\n"
                  "else:raise AssertionError('no overlap')\n")
        for a,b in (("x","y"), ("y","x")):
            cfg["checks"][a] = dict(command=[sys.executable, "-c", script, a, b], parallel_safe=True, reusable=False)
        self.change("chimera.yml", checks=cfg["checks"], always=["x", "y", "verify-a"], check_workers=2)
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        for count in (1, 2):
            out = self.cli("finish", "T-A")
            self.assertLess(out.index("always/x:"), out.index("always/y:"))
            self.assertEqual((self.root / ".chimera/local/x").read_text(), "x"*count)
            self.assertEqual((self.root / ".chimera/local/y").read_text(), "x"*count)

    def test_recovery_after_invalid_attempt_is_visible(self):
        self.software()
        self.put("tests/verify-a.py", "from pathlib import Path\nraise SystemExit(0 if Path('.chimera/local/fix').is_file() else 126)\n")
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.cli("finish", "T-A", ok=False)
        self.put(".chimera/local/fix", "ready")
        self.cli("finish", "T-A")
        self.assertEqual(json.loads(self.report.read_text())["unstable"], ["verify-a"])

    def test_recovery_note_is_bound_to_inputs_and_visible_to_review(self):
        self.set_probe()
        flag = self.marker.with_suffix(".switch")
        self.addCleanup(flag.unlink, missing_ok=True)
        self.put("tests/verify-a.py", f"from pathlib import Path\nassert Path({str(flag)!r}).is_file()\n")
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.cli("finish", "T-A", ok=False)
        flag.touch()
        for _ in range(2):
            out = self.cli("finish", "T-A", ok=False)
            self.assertIn("passed after failing", out)
            self.assertIn("verify-a", json.dumps(self.inspect("result")["inspection"]["results"]["T-A"]["unstable"]))
        self.version.write_text("B")
        self.assertNotIn("passed after failing", self.cli("finish", "T-A", ok=False))
        self.assertNotIn("unstable", json.loads(self.report.read_text()))

    def test_changed_files_do_not_get_recovery_note(self):
        self.software()
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('src/a.py').read_text() == 'good'\n")
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "bad")
        self.cli("finish", "T-A", ok=False)
        self.put("src/a.py", "good")
        self.assertNotIn("passed after failing", self.cli("finish", "T-A"))

    def ordered_tasks(self):
        self.change("chimera.yml", independent_review="off")
        self.change("knowledge/T-A.md", depends_on=["T-B"])
        self.change("knowledge/T-B.md", depends_on=[])
        self.plan()
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Release.")
        self.cli("finish", "T-B")
        self.cli("start", "T-A")
        self.cli("finish", "T-B", "T-A")
        self.put("deliverables/guide.md", "[Link](missing.md)")

    def test_reverse_retry_finishes_prerequisite_before_dependent(self):
        self.ordered_tasks()
        self.cli("finish", "T-B", "T-A", ok=False)
        self.put("deliverables/guide.md", "Corrected.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_later_dependency_failure_does_not_claim_nothing_ran(self):
        self.ordered_tasks()
        out = self.cli("finish", "T-B", "T-A", ok=False)
        self.assertIn("links-resolve: failing", out)
        self.assertNotIn("No project checks ran", out)
        self.assertIn("T-A", out)

    def test_missing_local_start_does_not_reopen_accepted_work(self):
        from helpers import legacy_policy
        legacy_policy(self.root)
        self.change("knowledge/T-A.md", status="accepted")
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Book.")
        self.assertIn("missing start", self.cli("finish", "T-A", "T-B", ok=False))
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")
        self.cli("finish", "T-B")

    def test_blocked_task_cannot_display_previous_pass_as_current(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Ready.")
        self.cli("finish", "T-A")
        saved = self.report.read_bytes()
        extension = ".chimera/chimera_engine/changed.py"
        self.put(extension, "# extra file")
        self.cli("finish", "T-A", ok=False)
        self.assertNotIn("VERIFIED (current inputs)", self.cli("status", "T-A"))
        self.assertNotIn("active current", self.cli("status"))
        self.assertEqual(self.report.read_bytes(), saved)
        (self.root / extension).unlink()
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_clearly_uncovered_change_prevents_commands(self):
        self.set_probe()
        self.change("knowledge/T-A.md", owns=["src/a.py", "src/other.py"])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/other.py", "value=0")
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("no project check covers src/other.py", out)
        self.assertFalse(self.marker.exists())

    def test_parallel_limit_changes_the_freshness_of_opted_in_checks(self):
        import yaml
        self.software()
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["verify-a"]["parallel_safe"] = True
        self.change("chimera.yml", checks=cfg["checks"], check_workers=2)
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.cli("finish", "T-A")
        self.change("chimera.yml", check_workers=1)
        self.assertIn("STALE", self.cli("status", "T-A"))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_interrupted_finish_reports_cancellation_without_a_traceback(self):
        with patch.object(work, "finish_many", side_effect=KeyboardInterrupt), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["--root", str(self.root), "finish"]), 130)
        self.assertIn("interrupted", err.getvalue())
        self.assertFalse(self.report.exists())

    def test_bad_field_types_do_not_crash_doctor_or_upgrade_preview(self):
        from helpers import PACKAGE
        self.record("C-OK", type="component", status="active", paths=["src/gone.py"])
        self.record("C-X", type=["component"], status="active")
        self.record("C-Y", type="component", status=["active"])
        self.put("knowledge/C-Z.md", "---\n[one, two]: misplaced\n---\n")
        self.change("knowledge/T-A.md", mode=["standard"],
                    acceptance=[self.criterion(id=["AC-1"], check={}, sensitivity=[])])
        out = self.cli("doctor", ok=False)
        for word in ("C-X.md", "C-Y.md", "C-Z.md", "T-A", "src/gone.py"):
            self.assertIn(word, out)
        self.tool = PACKAGE / "tools/chimera.py"
        for flags in (["--dry-run"], []):
            out = self.cli("--root", str(self.root), "init", "--upgrade", *flags)
            for word in ("C-X.md", "C-Y.md", "C-Z.md", "src/gone.py"):
                self.assertIn(word, out)
