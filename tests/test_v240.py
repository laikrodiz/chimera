"""2.4 acceptance tests. All review identities and observations are synthetic fixtures."""

import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
import test_v230
import test_v170
from helpers import Repo
from chimera_engine import cli, documentation, local_work as work, review
from chimera_engine.records import Project


class Release(unittest.TestCase):
    fixture = test_v230.Lifecycle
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
    witness = test_v170.Protections.witness

    @property
    def report(self):
        return self.root / ".chimera/local/work/T-A/finish.json"

    def begin(self, reviewed=False):
        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.focus(*(["--review"] if reviewed else []))
        if reviewed:
            self.decide("plan")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1\n")
        return self.cli("finish", "T-A", ok=not reviewed)

    def set_probe(self):
        self.software()
        self.version = self.root.parent / (self.root.name + "-runtime")
        self.version.write_text("A")
        self.addCleanup(self.version.unlink, missing_ok=True)
        self.marker = self.version.with_suffix(".calls")
        self.addCleanup(self.marker.unlink, missing_ok=True)
        self.probe = [
            sys.executable,
            "-c",
            (
                "from pathlib import Path; import sys; "
                f"p=Path({str(self.version)!r}); "
                "p.with_suffix('.calls').open('a').write('x'); "
                "print('private fixture output'*20+p.read_text()); "
                "sys.exit(int(p.read_text()=='unavailable'))"
            ),
        ]
        self.change("chimera.yml", environment={"commands": {"tool": self.probe}})

    def test_scoped_plan_tracks_declared_files_outside_owns(self):
        self.software()
        self.change("chimera.yml", environment={"files": ["evidence/tool.lock"]})
        self.put("evidence/tool.lock", "original")
        self.begin()
        self.put("evidence/tool.lock", "upgrade")
        self.assertIn("tool.lock", self.cli("status", "T-A"))
        self.assertIn("REQUEST PENDING", self.cli("status", "--handoff"))
        self.cli("move", "T-A", "delivered", ok=False)
        self.put("evidence/tool.lock", "original")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "--handoff"))

    def test_missing_required_file_blocks_completion(self):
        self.software()
        self.change("chimera.yml", environment={"files": ["missing.lock"]})
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.assertIn("missing.lock", self.cli("finish", "T-A", ok=False))

    def test_change_during_run_is_not_accepted(self):
        self.software()
        self.put("evidence/tool.lock", "A")
        self.change("chimera.yml", environment={"files": ["evidence/tool.lock"]})
        self.put(
            "tests/verify-a.py", "from pathlib import Path\nPath('evidence/tool.lock').write_text('B')\n"
        )
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=0")
        self.assertIn("environment", self.cli("finish", "T-A", ok=False).lower())

    def test_probes_are_passive_on_status_and_compared_at_delivery(self):
        self.set_probe()
        self.begin()
        self.assertNotIn("private fixture", self.report.read_text())
        self.assertTrue(self.marker.exists())
        count = self.marker.read_text()
        self.version.write_text("B")
        self.cli("status")
        self.assertIn("not rechecked", self.cli("status", "T-A"))
        self.assertIn("not rechecked", self.cli("status", "--handoff"))
        self.assertEqual(self.marker.read_text(), count)
        self.assertIn("tool", self.cli("move", "T-A", "delivered", ok=False))
        self.version.write_text("unavailable")
        self.cli("move", "T-A", "delivered", ok=False)
        self.assertIn("tool", self.cli("finish", "T-A", ok=False))
        self.version.write_text("B")
        self.cli("finish", "T-A")
        self.cli("move", "T-A", "delivered")

    def test_runtime_changes_require_a_new_witness_but_keep_the_plan(self):
        self.set_probe()
        self.begin(True)
        plan = self.report.with_name("review-plan.json").read_bytes()
        original = self.inspect("result")["revision"]
        self.witness("x = 1\nassert x == 1")
        self.decide("result", who="Bob")
        self.cli("finish", "T-A")
        self.version.write_text("B")
        self.cli("review", "result", "T-A", ok=False)
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertNotEqual(original, self.inspect("result")["revision"])
        self.assertEqual(plan, self.report.with_name("review-plan.json").read_bytes())
        self.decide("result", who="Bob", ok=False)
        self.witness("x = 1\nassert x")
        self.decide("result", who="Bob")
        self.cli("finish", "T-A")

    def test_runtime_changes_do_not_erase_rejection(self):
        self.set_probe()
        self.begin(True)
        self.decide("result", who="Bob", approve=False)
        self.version.write_text("B")
        self.cli("finish", "T-A", ok=False)
        self.assertTrue(self.inspect("result")["rejection"])

    def test_old_evidence_is_historical_without_discarding_records(self):
        self.software()
        self.begin()
        data = json.loads(self.report.read_text())
        data.pop("environment", None)
        self.report.write_text(json.dumps(data))
        self.assertIn("environment", self.cli("status", "T-A").lower())
        self.cli("move", "T-A", "delivered", ok=False)
        self.cli("finish", "T-A")
        self.cli("move", "T-A", "delivered")
        self.assertIn("delivered", self.cli("status", "T-A"))

    def test_switching_interpreter_does_not_change_manual_revision_or_block_start(self):
        self.software()
        self.begin()
        project = Project(self.root)
        t = project.task("T-A")
        before = work.task_revision_tag(project, t)
        self.change("knowledge/T-B.md", depends_on=["T-A"])
        project = Project(self.root)
        with patch.object(sys, "version", "9.8.7 (fixture)"):
            self.assertFalse(work.finish_status(project, project.task("T-A"))[1])
            self.assertEqual(before, work.task_revision_tag(project, project.task("T-A")))
            from chimera_engine.gate import readiness

            self.assertFalse(
                readiness(
                    project, project, project.task("T-B"), project.policy, local=True, check_stale_deps=True
                )
            )

    def test_command_path_switch_is_detected_without_executing_a_tool(self):
        self.software()
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["verify-a"]["command"][0] = "python3"
        self.change("chimera.yml", checks=cfg["checks"])
        self.begin()
        project = Project(self.root)
        with patch.dict(os.environ, PATH=str(self.root / "empty")):
            self.assertFalse(work.finish_status(project, project.task("T-A"))[1])

    def test_github_status_never_runs_version_commands(self):
        repo = Repo()
        self.addCleanup(repo.close)
        flag = repo.root / "called"
        repo.policy(
            lambda p: p.update(
                environment={
                    "commands": {
                        "tools": [
                            sys.executable,
                            "-c",
                            "from pathlib import Path;Path('called').write_text('yes');print('version-value')",
                        ]
                    }
                }
            )
        )
        repo.commit()
        from helpers import run_cli

        run = run_cli("check", repo.default_task, cwd=repo.root)
        self.assertTrue(flag.exists(), run.stdout + run.stderr)
        flag.unlink()
        result = run_cli("status", repo.default_task, cwd=repo.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(flag.exists())
        self.assertIn("not rechecked", result.stdout)
        saved = next((repo.root / ".chimera/local" / repo.default_task).glob("*.json"))
        self.assertNotIn("version-value", saved.read_text())

    def test_one_request_level_evaluation_per_board(self):
        ids = self.reviewed(True)
        self.cli("finish", *ids)
        with patch.object(review, "current_reports", wraps=review.current_reports) as reports:
            with contextlib.redirect_stdout(io.StringIO()):
                cli._print_run_board(Project(self.root))
            self.assertEqual(reports.call_count, 1)

    def test_one_precheck_assessment_and_fresh_rescan(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Ready")
        with (
            patch.object(work, "compare_start", wraps=work.compare_start) as compare,
            patch.object(documentation, "evidence", wraps=documentation.evidence) as evidence,
            patch.object(work, "working_files", wraps=work.working_files) as snapshots,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(work.finish_many(Project(self.root), ["T-A"]), 0)
            self.assertEqual(compare.call_count, 1)
            self.assertEqual(evidence.call_count, 1)
            self.assertEqual(snapshots.call_count, 2)

    def test_summary_loss_visible_to_reviewer_and_lead(self):
        self.record("C-1", type="component", status="active", paths=["deliverables/**"])
        p = self.root / "knowledge/C-1.md"
        with p.open("a") as f:
            f.write("## Terms\nRate is 12 from December.\n## Exceptions\nNonprofits pay 5. Owner: Finance.\n")
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Current guide")
        p.write_text(p.read_text().split("## Terms")[0] + "## Terms\nRate is 14.\n")
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("Exceptions", out)
        self.assertIn("Exceptions", json.dumps(self.inspect("result")))

    def test_independent_planning_errors_are_reported_together_without_edits(self):
        for key in ["T-A", "T-B"]:
            self.change(f"knowledge/{key}.md", outcome="")
        before = {p: p.read_bytes() for p in (self.root / "knowledge").glob("*.md")}
        out = self.plan(ok=False)
        for key in ["T-A", "T-B"]:
            self.assertIn(key, out)
        self.assertTrue(all(p.read_bytes() == b for p, b in before.items()))
        self.assertFalse(self.report.with_name("plan.json").exists())

    def test_risk_promotes_only_the_affected_draft_and_no_policy_rewrite(self):
        import test_v200

        self.risk_policy = test_v200.Workflow.risk_policy.__get__(self)
        test_v200.Workflow.mix(self)
        self.change("knowledge/T-A.md", mode="standard")
        policy = (self.root / "chimera.yml").read_bytes()
        message = self.plan()
        self.assertIn("rigorous", message)
        self.assertEqual(Project(self.root).task("T-A").meta["mode"], "rigorous")
        self.assertEqual(Project(self.root).task("T-B").meta["mode"], "standard")
        self.assertEqual(policy, (self.root / "chimera.yml").read_bytes())
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")

    def test_declared_environment_requirements_cannot_disappear(self):
        self.set_probe()
        self.focus()
        self.change("chimera.yml", environment={})
        self.assertIn("environment", self.cli("start", "T-A", ok=False))

    def test_failed_plan_does_not_promote_or_bind(self):
        self.change("knowledge/T-A.md", owns=["deliverables/auth/rules.md"])
        before = (self.root / "knowledge/T-A.md").read_bytes()
        out = self.focus(ok=False)
        self.assertIn("rigorous", out)
        self.assertIn("denied", out)
        self.assertEqual(before, (self.root / "knowledge/T-A.md").read_bytes())
        self.assertFalse(self.report.with_name("plan.json").exists())

    def test_document_approval_survives_interpreter_only_change(self):
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Good")
        self.cli("finish", "T-A", ok=False)
        original = self.inspect("result")["revision"]
        self.decide("result", who="Bob")
        self.cli("finish", "T-A")
        with patch.object(sys, "version", "9.8.7 (fixture)"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(work.finish_many(Project(self.root), ["T-A"]), 0)
            project = Project(self.root)
            from chimera_engine import planning

            self.assertEqual(original, review.revision(project, planning.checked(project, "T-A"), "result"))

    def test_process_diff_without_headings(self):
        self.record("P-1", type="process", status="active", paths=["deliverables/**"])
        p = self.root / "knowledge/P-1.md"
        with p.open("a") as f:
            f.write("Return open refunds to the finance lead after 48 hours. " * 4)
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "New process")
        p.write_text(p.read_text().split("Return open")[0] + "Returns take 72 hours.")
        out = self.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertIn("P-1", out)
        self.assertIn("48 hours", out)
        self.assertIn("72 hours", out)

    @unittest.skipIf(os.name != "posix", "uses executable scripts")
    def test_build_then_execute_is_stable(self):
        self.software()
        self.put(".gitignore", "build/\n")
        self.put(
            "tests/verify-a.py",
            """from pathlib import Path
p = Path('build/t')
p.parent.mkdir(exist_ok=True)
p.write_text('#!/bin/sh\\nexit 0\\n')
p.chmod(0o755)
""",
        )
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        self.change(
            "chimera.yml",
            always=["run-built"],
            checks=dict(cfg["checks"], **{"run-built": {"command": ["./build/t"], "reusable": False, "covers": ["src/a.py"]}}),
        )
        self.begin()
        self.cli("finish", "T-A")
        self.cli("move", "T-A", "delivered")

    @unittest.skipIf(os.name != "posix", "uses executable scripts")
    def test_virtualenv_console_script_detects_package_replacement(self):
        self.software()
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            env = Path(d)
            (env / "pyvenv.cfg").write_text("version = 3.13\n")
            tool = env / "bin/testrunner"
            tool.parent.mkdir()
            tool.write_text("#!/bin/sh\nexit 0\n")
            tool.chmod(0o755)
            dist = env / "lib/python3.13/site-packages/trial-1.0.dist-info"
            dist.mkdir(parents=True)
            cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
            cfg["checks"]["verify-a"]["command"] = [str(tool)]
            self.change("chimera.yml", checks=cfg["checks"])
            self.begin()
            dist.rename(dist.with_name("trial-2.0.dist-info"))
            self.assertIn("packages:", self.cli("status", "T-A"))
            self.cli("move", "T-A", "delivered", ok=False)

    def test_historical_delivery_never_reopened_by_runtime(self):
        self.software()
        self.begin()
        self.cli("move", "T-A", "delivered")
        report = json.loads(self.report.read_text())
        for version in ("different", None):
            if version:
                report["environment"]["python"] = version
            else:
                report.pop("environment")
            self.report.write_text(json.dumps(report))
            out = self.cli("status", "--handoff")
            self.assertIn("Delivered", out)
            self.assertNotIn("REQUEST PENDING", out)
            self.assertNotIn("REQUEST VERIFIED", out)

    def test_old_accepted_work_is_quiet_on_board_but_checked_at_delivery(self):
        self.software()
        self.begin()
        report = json.loads(self.report.read_text())
        report.pop("environment")
        self.report.write_text(json.dumps(report))
        self.assertNotIn("finish T-A", self.cli("status"))
        self.assertIn("finish T-A", self.cli("move", "T-A", "delivered", ok=False))

    def test_route_table_is_generated_from_engine(self):
        from chimera_engine import routes

        guide = self.root / ".agents/skills/chimera/references/routing.md"
        self.assertIn(routes.evidence_table(), guide.read_text())
        self.assertLessEqual(routes.CONTROLS.keys() | routes.RIGOROUS | routes.RISKS, routes.ROUTES.keys())

    def test_existing_active_work_blocks_one_or_many_scope_requests(self):
        self.change("knowledge/T-B.md", owns=["deliverables/**"], depends_on=[], status="active")
        self.focus()
        for args in [("T-A",), ("T-A", "--slots", "2")]:
            out = self.cli("ready", *args, ok=False)
            self.assertIn("overlaps owns with T-B", out)
        self.assertNotIn("start T-A", self.cli("status"))

    def test_verified_sibling_also_reserves_its_files_during_dispatch(self):
        self.focus()
        self.cli("start", "T-A")
        self.change("knowledge/T-B.md", owns=["deliverables/**"], depends_on=[], status="verified")
        self.assertIn("overlap", self.cli("wave", "T-A", ok=False))
        self.assertFalse(self.report.with_name("engineer").exists())

    def test_environment_additions_do_not_freeze_any_stage(self):
        for state in ("delivered", "accepted", "active", "proposed"):
            with self.subTest(state=state):
                g = Release()
                self.addCleanup(g.doCleanups)
                g.setUp()
                g.software()
                g.change("knowledge/T-A.md", delivery={"ref": "sample"})
                g.change("chimera.yml", environment={"files": ["evidence/one.lock"]})
                g.put("evidence/one.lock", "one")
                g.focus()
                if state != "proposed":
                    g.cli("start", "T-A")
                if state in ("delivered", "accepted"):
                    g.put("src/a.py", "value=1")
                    g.cli("finish", "T-A")
                if state == "delivered":
                    g.cli("move", "T-A", "delivered")
                g.put("evidence/two.lock", "new")
                g.change("chimera.yml", environment={"files": ["evidence/one.lock", "evidence/two.lock"]})
                if state == "delivered":
                    self.assertNotIn("REQUEST PENDING", g.cli("status", "--handoff"))
                    g.change("chimera.yml", environment={})
                    self.assertIn("Delivered", g.cli("status", "--handoff"))
                    continue
                if state == "proposed":
                    g.cli("start", "T-A")
                if state == "accepted":
                    g.cli("move", "T-A", "delivered", ok=False)
                else:
                    g.put("src/a.py", "value=1")
                g.cli("finish", "T-A")
                self.assertIn("file:evidence/two.lock", json.loads(g.report.read_text())["environment"])
                g.cli("move", "T-A", "delivered")

    def test_intentional_removal_needs_explicit_restart(self):
        self.set_probe()
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.change("chimera.yml", environment={})
        self.assertIn("environment", self.cli("finish", "T-A", ok=False))
        self.cli("start", "--restart", "T-A", "--reason", "Retired the obsolete tool")
        self.cli("finish", "T-A")
        self.assertIn("Retired the obsolete tool", self.report.read_text())

    def test_small_business_changes_reach_both_people(self):
        self.record("C-1", type="component", status="active", paths=["deliverables/**"])
        p = self.root / "knowledge/C-1.md"
        with p.open("a") as f:
            f.write("Return up to 500. Exclude wholesale. Ask Finance first.\n" + "Keep this term.\n" * 50)
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Current rules")
        p.write_text(p.read_text().replace("500. Exclude wholesale. Ask Finance first.", "5,000."))
        out = self.cli("finish", "T-A", ok=False)
        packet = json.dumps(self.inspect("result")["inspection"])
        for text in (out, packet):
            self.assertIn("C-1", text)
            self.assertIn("500. Exclude wholesale. Ask Finance first.", text)
            self.assertIn("5,000.", text)

    def test_missing_integration_does_not_hide_unrelated_errors(self):
        self.change("knowledge/T-A.md", owns=["deliverables/auth/a.md"])
        out = self.cli("plan", "product", "T-A", "T-B", stdin=self.request, ok=False)
        self.assertIn("--integration", out)
        self.assertIn("denied", out)
        self.assertFalse(self.report.with_name("plan.json").exists())

    def test_version_command_changes_during_run(self):
        self.set_probe()
        self.put(
            "tests/verify-a.py", f"from pathlib import Path\nPath({str(self.version)!r}).write_text('B')\n"
        )
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.assertIn("cmd:tool", self.cli("finish", "T-A", ok=False))

    def test_probe_cannot_edit_verified_files_during_delivery(self):
        self.set_probe()
        self.probe[2] = (
            f"from pathlib import Path; p=Path({str(self.version)!r}); print('stable'); "
            "p.read_text()=='mutate' and Path('src/a.py').write_text('changed')"
        )
        self.change("chimera.yml", environment={"commands": {"tool": self.probe}})
        self.begin()
        self.version.write_text("mutate")
        self.cli("move", "T-A", "delivered", ok=False)
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")

    def test_self_declaration_adds_a_checked_file(self):
        self.software()
        self.put("evidence/old.lock", "old")
        self.change("chimera.yml", environment={"files": ["evidence/old.lock"]})
        self.change("knowledge/T-A.md", owns=["src/a.py", "chimera.yml"])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.put("evidence/new.lock", "new")
        self.change("chimera.yml", environment={"files": ["evidence/old.lock", "evidence/new.lock"]})
        self.cli("finish", "T-A")
        self.put("evidence/new.lock", "new version")
        self.assertIn("new.lock", self.cli("status", "T-A"))

    def test_promotion_preserves_comments_and_is_reviewed(self):
        self.change("knowledge/T-A.md", owns=["deliverables/auth/a.md"])
        p = self.root / "knowledge/T-A.md"
        criteria = yaml.safe_load(p.read_text().split("---")[1])["acceptance"]
        criteria[0]["proves"] = ["allowed", "denied"]
        self.change("knowledge/T-A.md", acceptance=criteria)
        p.write_text(p.read_text().replace("mode: standard", "mode: standard  # owner policy"))
        out = self.focus()
        self.assertIn("mode: rigorous  # owner policy", p.read_text())
        self.assertIn("review plan T-A", out)

    def test_github_preview_refuses_missing_file(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.policy(lambda p: p.update(environment={"files": ["missing.lock"]}))
        repo.commit()
        from helpers import run_cli

        result = run_cli("check", repo.default_task, cwd=repo.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing.lock", result.stdout + result.stderr)

    def test_long_changes_point_to_full_business_record(self):
        self.record("C-1", type="component", status="active", paths=["deliverables/**"])
        p = self.root / "knowledge/C-1.md"
        original = "Refund constraint: " + ("retain nonprofit discounts " * 100).strip()
        p.write_text(p.read_text() + original)
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "New rules")
        p.write_text(p.read_text().replace(original, "No discounts."))
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("plan.json", out)
        self.assertIn("knowledge/C-1.md", out)
        self.assertIn(
            original,
            json.loads(self.report.with_name("plan.json").read_text())["documents"]["C-1"]["original"],
        )
        self.assertLess(out.count("nonprofit"), 30)
        self.assertIn("knowledge/C-1.md", json.dumps(self.inspect("result")))

    def test_partial_request_names_remaining_starts_without_suggesting_replan(self):
        self.put("evidence/required.txt", "v1")
        self.change("chimera.yml", environment={"files": ["evidence/required.txt"]})
        self.change("knowledge/T-B.md", owns=["deliverables/b.md"], depends_on=[])
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.change("chimera.yml", environment={})
        for out in (self.cli("start", "T-B", ok=False), self.cli("status"), self.cli("status", "--handoff")):
            self.assertIn("restore", out.lower())
            self.assertIn("--restart", out)
            self.assertNotIn("replan", out)
        self.change("chimera.yml", environment={"files": ["evidence/required.txt"]})
        self.cli("start", "T-B")
        self.change("chimera.yml", environment={})
        self.cli("start", "T-A", "T-B", "--restart", "--reason", "Retired environment file")
        self.put("deliverables/guide.md", "Find")
        self.put("deliverables/b.md", "Book")
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.decide("result", who="Independent")
        self.cli("finish", "T-A", "T-B")

    def test_excerpt_shows_late_one_digit_change(self):
        self.record("C-1", type="component", status="active", paths=["deliverables/**"])
        p = self.root / "knowledge/C-1.md"
        p.write_text(p.read_text() + "Applies to internal purchases. " * 40 + "Limit per team is 500.")
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Current rules")
        p.write_text(p.read_text().replace("500.", "5000."))
        out = self.cli("finish", "T-A", ok=False)
        for text in (out, json.dumps(self.inspect("result")["inspection"])):
            self.assertIn("Limit per team is 500.", text)
            self.assertIn("Limit per team is 5000.", text)

