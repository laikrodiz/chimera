"""An agent chooses whether a local command is reusable before it enters a new plan."""

import json
import sys
import unittest

import yaml

import test_v240
import test_v250
import test_v260
import test_v290
from helpers import PACKAGE
from chimera_engine import planning
from chimera_engine.records import Project


class CommandDecisions(unittest.TestCase):
    base = test_v240.Release
    setUp, put, change = base.setUp, base.put, base.change
    cli, record, task, focus = base.cli, base.record, base.task, base.focus
    criterion, software, report = base.criterion, base.software, base.report
    simple, submit = test_v250.Flow.simple, test_v250.Flow.submit
    snapshot, amend, folder = test_v260.Amendments.snapshot, test_v260.Amendments.amend, test_v260.Amendments.folder

    def checks(self):
        return yaml.safe_load((self.root / "chimera.yml").read_text())["checks"]

    def commands(self):
        self.software()
        checks = self.checks()
        for spec in checks.values():
            spec.pop("reusable", None)
        self.change("chimera.yml", checks=checks)
        return checks

    def test_submit_fails_before_publication_then_succeeds_in_one_step(self):
        checks = self.commands()
        checks["verify-a"]["parallel_safe"] = True
        self.change("chimera.yml", checks=checks)
        tasks = [self.simple(owns=["src/a.py"], check="verify-a")]
        before = self.snapshot()
        out = self.submit("--start", tasks=tasks, ok=False)
        self.assertEqual(self.snapshot(), before)
        for word in ("verify-a", "chimera.yml", "reusable: true", "false"):
            self.assertIn(word, out)
        for unused in ("mutant", "verify-b", "together"):
            self.assertNotIn(unused, out)
        checks["verify-a"]["reusable"] = True
        self.change("chimera.yml", checks=checks)
        self.assertIn("Started TASK-001", self.submit("--start", tasks=tasks))
        self.put("src/a.py", "a=1")
        self.cli("check", "TASK-001")
        self.assertIn("1 reused", self.cli("finish", "TASK-001"))

    def test_existing_task_aggregates_all_missing_decisions_before_freezing(self):
        checks = self.commands()
        checks["wide"] = dict(command=[sys.executable, "-c", "raise SystemExit(99)"])
        checks["unused"] = dict(command=[sys.executable, "-c", "pass"])
        checks["verify-b"]["reusable"] = False
        self.change("knowledge/T-A.md", acceptance=[self.criterion(sensitivity="mutant")])
        self.change("chimera.yml", checks=checks, always=["wide", "verify-a"])
        before = self.snapshot()
        out = self.cli("plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request, ok=False)
        self.assertEqual(before, self.snapshot())
        for name in ("verify-a", "mutant", "together", "wide"):
            self.assertEqual(out.count(name), 1, out)
        for name in ("verify-b", "unused", "SystemExit"):
            self.assertNotIn(name, out)
        for name in ("verify-a", "mutant", "together", "wide"):
            checks[name]["reusable"] = False
        self.change("chimera.yml", checks=checks, always=["wide", "verify-a"])
        self.assertIn(
            "review plan",
            self.cli("plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request),
        )

    def test_false_means_execute_every_time_and_is_locked(self):
        checks = self.commands()
        checks["verify-a"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.put("tests/verify-a.py", "from pathlib import Path\nPath('.chimera/local/count').open('a').write('x')")
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "a=1")
        self.cli("check", "T-A")
        self.cli("finish", "T-A")
        self.cli("finish", "T-A")
        self.assertEqual((self.root / ".chimera/local/count").read_text(), "xxx")
        self.assertEqual(
            json.loads(self.report.read_text())["checks"]["verify-a"]["execution"]["reason"], "reuse_disabled"
        )
        checks["verify-a"]["reusable"] = True
        self.change("chimera.yml", checks=checks)
        self.assertIn("checks changed", self.cli("finish", "T-A", ok=False))

    def test_policy_still_rejects_nonbooleans_and_flags_on_builtins(self):
        checks = self.checks()
        for value in (None, 0, "false", "true", [], {}):
            checks["typo"] = dict(command=["true"], reusable=value)
            self.change("chimera.yml", checks=checks)
            self.assertIn("reusable", self.cli("doctor", ok=False))
        del checks["typo"]
        checks["no-placeholders"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.assertIn("reusable", self.cli("doctor", ok=False))

    def test_amendment_needs_a_decision_on_the_replacement_before_it_writes(self):
        checks = self.commands()
        checks["verify-a"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.focus()
        self.cli("start", "T-A")
        checks["new-expectation"] = dict(command=[sys.executable, "tests/new.py"], covers=["src/a.py"])
        self.change("chimera.yml", checks=checks)
        params = dict(
            line=1,
            request="Find a nearby service.",
            tasks=[dict(id="T-A", outcome="Find nearby", check="new-expectation", expect="Find nearby")],
        )
        before = self.snapshot()
        for flags in (["--dry-run"], []):
            out = self.amend(*flags, **params, ok=False)
            self.assertIn("new-expectation", out)
            self.assertIn("reusable", out)
            self.assertEqual(before, self.snapshot())
        checks["new-expectation"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.assertIn("Preview only", self.amend("--dry-run", **params))

    def legacy_plan(self):
        checks = self.commands()
        checks["verify-a"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.focus()
        # Reconstruct a plan written by 2.11.0, whose command omitted the optional field.
        del checks["verify-a"]["reusable"]
        self.change("chimera.yml", checks=checks)
        path = self.folder("T-A") / "plan.json"
        plan = json.loads(path.read_text())
        old = Project(self.root)
        plan["checks"] = planning.check_signature(old, [old.task("T-A")], None)
        path.write_text(json.dumps(plan))
        self.cli("start", "T-A")

    def test_legacy_plan_can_start_finish_and_be_delivered_without_reclassification(self):
        self.legacy_plan()
        before = self.snapshot()
        self.assertIn("reusable", self.cli("doctor"))
        self.assertEqual(before, self.snapshot())
        self.put("src/a.py", "a=1")
        self.cli("finish", "T-A")
        self.assertEqual(
            json.loads(self.report.read_text())["checks"]["verify-a"]["execution"]["reason"], "not_declared"
        )
        self.cli("move", "T-A", "delivered")

    def test_amend_keeps_locked_legacy_commands_but_requires_new_decisions(self):
        self.legacy_plan()
        edit = dict(id="T-A", outcome="Find by name", expect="Find the named service")
        params = dict(line=1, request="Find by name.", tasks=[edit])
        before = self.snapshot()
        self.assertIn("Preview only", self.amend("--dry-run", **params))
        self.assertEqual(before, self.snapshot())
        edit["check"] = "verify-b"
        out = self.amend("--dry-run", **params, ok=False)
        self.assertIn("verify-b", out)
        self.assertIn("reusable", out)
        self.assertNotIn("verify-a", out)
        self.assertEqual(before, self.snapshot())

    def test_shared_upgrade_surfaces_the_notice_to_previous_clients(self):
        self.commands()
        self.tool = PACKAGE / "tools/chimera.py"
        out = self.cli("--root", str(self.root), "init", "--upgrade")
        # 2.11.0 forwards only the first three documentation findings on auto-update.
        forwarded = [line for line in out.splitlines() if line.startswith("Documentation migration:")][:3]
        self.assertTrue(any("reusable" in line for line in forwarded))

    def test_doctor_only_reports_unclassified_commands_and_does_not_run_them(self):
        marker = self.root / "executed"
        checks = self.checks()
        checks["local-rule"] = dict(
            command=[sys.executable, "-c", "open('executed','w').write('private-string')"],
            parallel_safe=True,
            covers=["src/**"],
        )
        checks["explicit-no"] = dict(command=["true"], reusable=False)
        checks["explicit-yes"] = dict(command=["true"], reusable=True)
        checks["sample"] = dict(against="no-placeholders", files=["invalid.md"])
        self.change("chimera.yml", checks=checks, archived_checks={"retired": dict(command=["true"])})
        before = self.snapshot()
        out = self.cli("doctor")
        self.assertFalse(marker.exists())
        self.assertEqual(self.snapshot(), before)
        for key in ("local-rule", "reusable", "true", "false"):
            self.assertIn(key, out)
        for key in ("private-string", "explicit-no", "explicit-yes", "retired", "no-placeholders", "sample"):
            self.assertNotIn(key, out)
        checks["local-rule"]["reusable"] = False
        self.change("chimera.yml", checks=checks)
        self.assertNotIn("reusable", self.cli("doctor"))

    def test_doctor_reports_large_backlogs_once_and_bounds_names(self):
        checks = self.checks()
        checks.update({f"unresolved-{i:03d}": dict(command=["true"]) for i in range(100)})
        self.change("chimera.yml", checks=checks)
        rows = [line for line in self.cli("doctor").splitlines() if "reusable" in line]
        self.assertEqual(len(rows), 1)
        self.assertIn("100", rows[0])
        self.assertIn("unresolved-000", rows[0])
        self.assertLess(len(rows[0]), 480)

    def test_upgrade_preview_and_install_identify_missing_choices_preserve_policy(self):
        self.commands()
        path = self.root / "chimera.yml"
        before = path.read_bytes()
        self.tool = PACKAGE / "tools/chimera.py"
        for flags in (["--dry-run"], []):
            out = self.cli("--root", str(self.root), "init", "--upgrade", *flags)
            self.assertIn("reusable", out)
            self.assertIn("verify-a", out)
            self.assertEqual(path.read_bytes(), before)

    def test_direct_work_and_passive_reads_do_not_force_an_unrelated_migration(self):
        checks = self.checks()
        checks["old"] = dict(command=[sys.executable, "-c", "pass"], covers=["deliverables/**"])
        self.change("chimera.yml", checks=checks, always=["old"])
        self.put("deliverables/guide.md", "Ready")
        self.assertIn("VERIFIED", self.cli("finish"))
        self.cli("status")
        self.cli("validate")
        self.assertNotIn("reusable", (self.root / "chimera.yml").read_text())

    def test_github_commands_and_archived_definitions_do_not_get_local_advice(self):
        checks = self.checks()
        checks["old"] = dict(command=["true"])
        self.change("chimera.yml", workflow="github", checks=checks)
        self.assertNotIn("reusable", self.cli("doctor"))

    def test_starter_and_maintenance_guidance_cover_both_choices(self):
        self.cli("init", "--kind", "software", "--force")
        references = self.root / ".agents/skills/chimera/references"
        for path in (
            self.root / "chimera.yml",
            references / "plan.md",
            references / "records.md",
            references / "cli.md",
        ):
            raw = path.read_text()
            with self.subTest(path=path):
                self.assertIn("reusable", raw)
                self.assertIn("false", raw)
        self.assertNotIn("reusable", (references.parent / "SKILL.md").read_text())


class Adoption(unittest.TestCase):
    def test_migration_requires_explicit_choices_without_applying_or_running(self):
        trial = test_v290.Adoption()
        trial.setUp()
        self.addCleanup(trial.doCleanups)
        before = test_v290.files(trial.root)
        proposal = trial.proposal()
        proposal["checks"]["unit"].pop("reusable", None)
        out = trial.preview(proposal, ok=False)
        self.assertIn("unit", out)
        self.assertIn("reusable", out)
        self.assertEqual(test_v290.files(trial.root), before)
        self.assertFalse(trial.tool().pending_path(trial.root).exists())
        proposal["checks"]["unit"]["reusable"] = False
        self.assertIn("id", trial.preview(proposal))
        self.assertEqual(test_v290.files(trial.root), before)
