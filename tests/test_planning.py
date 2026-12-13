"""Public CLI regression cases for the 1.5 local workflow."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from helpers import PACKAGE


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tool = PACKAGE / "tools/chimera.py"
        self.cli("init", "--kind", "document", "--bootstrap")
        self.tool = self.root / ".chimera/chimera.py"
        self.record("F-A", type="feature", status="active")
        self.record("F-B", type="feature", status="active")
        self.task("T-A", "Find a service", [1])
        self.task("T-B", "Book an appointment", [2], depends_on=["T-A"])
        self.request = "Find a service.\nBook an appointment without exposing notes."

    def cli(self, *args, stdin="", ok=True):
        p = subprocess.run([sys.executable, str(self.tool), *args], input=stdin, cwd=self.root,
                           text=True, capture_output=True)
        text = p.stdout + p.stderr
        self.assertNotIn("Traceback", text)
        self.assertEqual(p.returncode == 0, ok, text)
        return text

    def record(self, key, **meta):
        path = self.root / "knowledge" / (key + ".md")
        data = dict(id=key, title=key, summary="Current service behavior.", **meta)
        path.write_text("---\n" + yaml.safe_dump(data) + "---\n")

    def task(self, key, outcome, lines, **extra):
        ac = dict(id="AC-1", method="automated", check="no-placeholders", expect=outcome,
                  source=["F-" + key[-1]], lines=lines)
        self.record(key, type="task", status="proposed", owner="lead", mode="standard",
                    outcome=outcome, owns=["deliverables/guide.md"], acceptance=[ac], **extra)

    def plan(self, **kw):
        return self.cli("plan", "product", "T-A", "T-B", "--integration", "links-resolve",
                        stdin=self.request, **kw)

    def checks_only(self):
        # Exercise 1.5 task/integration invariants independently of the 1.6 review gate.
        path = self.root / "chimera.yml"
        data = yaml.safe_load(path.read_text())
        data["independent_review"] = "off"
        path.write_text(yaml.safe_dump(data))

    def test_skip(self):
        self.cli("context", "T-A")
        self.assertIn("plan", self.cli("start", "T-A", ok=False))

    def test_product_needs_multiple_tasks_even_in_one_file(self):
        self.task("T-A", "Entire service", [1, 2])
        self.assertIn("two", self.cli("plan", "product", "T-A", stdin=self.request, ok=False))

    def test_coverage_includes_negative_constraints(self):
        self.assertIn("line 2", self.cli("plan", "feature", "T-A", stdin=self.request, ok=False))

    def test_invalid_line(self):
        self.task("T-A", "Find a service", [True, 3])
        self.assertIn("lines", self.plan(ok=False))

    def test_duplicate_outcome(self):
        self.task("T-B", " FIND a service ", [2])
        self.assertIn("distinct", self.plan(ok=False))

    def test_padded_split(self):
        self.task("T-A", "Do everything", [1, 2])
        self.assertIn("own", self.plan(ok=False))

    def test_integration_required(self):
        self.assertIn("integration", self.cli("plan", "product", "T-A", "T-B",
                                             stdin=self.request, ok=False))

    def test_focused_task(self):
        out = self.cli("plan", "feature", "T-A", stdin="Find a service.")
        self.assertIn("Context for T-A", out)
        self.assertIn("design/contracts", out)
        self.cli("start", "T-A")
        (self.root / "deliverables").mkdir(exist_ok=True)
        (self.root / "deliverables/guide.md").write_text("Find a service.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_routing_combines_risks(self):
        self.assertIn("rigorous", self.cli("plan", "bug", "T-A", "--also", "security",
                                          stdin="Fix denied access.", ok=False))
        path = self.root / "knowledge/T-A.md"
        path.write_text(path.read_text().replace("mode: standard", "mode: rigorous"))
        path.write_text(path.read_text().replace("  method: automated", "  proves: [reproduction, cause, regression, allowed, denied]\n  method: automated"))
        out = self.cli("plan", "bug", "T-A", "--also", "security", stdin="Fix denied access.")
        self.assertIn("diagnose/root-cause", out)
        self.assertIn("security/threat-model", out)

    def test_stale_plan_and_batch_atomicity(self):
        self.plan()
        self.task("T-B", "Change the goal", [2])
        self.assertIn("plan", self.cli("start", "T-A", "T-B", ok=False))
        self.assertFalse((self.root / ".chimera/local/work/T-A/start.json").exists())

    def test_no_direct_bypass(self):
        self.plan()
        self.assertIn("plan", self.cli("finish", ok=False))

    def test_overflow_does_not_authorize_edits(self):
        self.assertIn("OVERFLOW", self.cli("plan", "feature", "T-A", "--max-chars", "10",
                                           stdin="Find a service.", ok=False))
        self.cli("start", "T-A", ok=False)

    def test_sequential_shared_file_and_combined_verdict(self):
        self.checks_only()
        self.plan()
        self.cli("start", "T-A")
        guide = self.root / "deliverables/guide.md"
        guide.parent.mkdir(exist_ok=True)
        guide.write_text("Find a service.\n")
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-A"))
        self.cli("start", "T-B")
        guide.write_text("Find a service. Book [here](missing.md).\n")
        self.cli("finish", "T-A", "T-B", ok=False)
        guide.write_text("Find a service. Book here.\n")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))
        self.assertNotIn("without exposing notes", (self.root / "knowledge/T-A.md").read_text())

    def test_cannot_drop_obligation_by_restarting(self):
        self.checks_only()
        self.plan()
        self.cli("start", "T-A")
        self.task("T-A", "Find a service", [])
        self.cli("start", "T-A", "--restart", "--reason", "smaller", ok=False)

    def test_legacy_evidence_and_due(self):
        self.record("OBJ-1", type="objective", status="active", stage="measuring", measure_at="2001-01-01")
        self.assertIn("measure outcome", self.cli("due", ok=False))
        self.cli("init", "--kind", "software", "--force")
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src/a.lua").write_text("return 1")
        self.assertIn("UNVERIFIED", self.cli("finish", ok=False))

    def test_feature_cannot_bundle_independent_declared_features(self):
        self.task("T-A", "Whole service", [1, 2], implements=["F-A", "F-B"])
        self.assertIn("product", self.cli("plan", "feature", "T-A", stdin=self.request, ok=False))

    def test_shared_problem_can_still_be_one_bug(self):
        self.task("T-A", "Repair one shared cause", [1], implements=["F-A", "F-B"])
        path = self.root / "knowledge/T-A.md"
        path.write_text(path.read_text().replace("  method: automated", "  proves: [reproduction, cause, regression]\n  method: automated"))
        self.cli("plan", "bug", "T-A", stdin="Repair a shared input parser.")

    def test_overlap_needs_order(self):
        self.task("T-B", "Book an appointment", [2])
        self.assertIn("depends_on", self.plan(ok=False))

    def test_a_short_request_may_refer_to_separate_feature_contracts(self):
        self.task("T-B", "Book an appointment", [1], depends_on=["T-A"])
        self.request = "Implement both approved features."
        self.plan()

    def test_risk_cannot_disappear_from_declared_skills(self):
        self.task("T-A", "Find a service", [1], skills=["security/privacy"])
        path = self.root / "knowledge/T-A.md"
        path.write_text(path.read_text().replace("  method: automated", "  proves: [exclusion]\n  method: automated"))
        out = self.cli("plan", "feature", "T-A", stdin="Find a service.")
        self.assertIn("security/privacy", out)
        plan = self.root / ".chimera/local/work/T-A/plan.json"
        self.assertIn("privacy", json.loads(plan.read_text())["routes"])

    def test_empty_integration_and_test_substitution(self):
        self.checks_only()
        policy = self.root / "chimera.yml"
        config = yaml.safe_load(policy.read_text())
        config["checks"]["links-resolve"]["files"] = ["missing/*.md"]
        policy.write_text(yaml.safe_dump(config))
        self.plan()
        self.cli("start", "T-A")
        (self.root / "deliverables").mkdir(exist_ok=True)
        (self.root / "deliverables/guide.md").write_text("Find and book")
        self.cli("finish", "T-A")
        self.cli("start", "T-B")
        self.assertIn("matched no files", self.cli("finish", "T-A", "T-B", ok=False))
        config["checks"]["links-resolve"]["files"] = ["deliverables/*.md"]
        policy.write_text(yaml.safe_dump(config))
        self.assertIn("changed", self.cli("finish", "T-A", "T-B", ok=False))

    def test_stale_route(self):
        self.task("T-A", "Find a service", [1], skills=["verify/tests"])
        self.cli("plan", "feature", "T-A", stdin="Find a service.")
        self.task("T-A", "Find a service", [1])
        self.assertIn("stale plan", self.cli("start", "T-A", ok=False))

    def test_one_task_per_product_check_in_software(self):
        policy = self.root / "chimera.yml"
        config = yaml.safe_load(policy.read_text())
        config["coverage"] = {"code_requires_command_check": True}
        for name in ("no-placeholders", "links-resolve"):
            config["checks"][name] = dict(command=["python3", "-c", "pass"], covers=["src/**"])
        policy.write_text(yaml.safe_dump(config))
        self.assertIn("independent check", self.plan(ok=False))

    def test_all_common_routes_resolve(self):
        from chimera_engine.planning import ROUTES
        from chimera_engine.records import Project
        p = Project(self.root)
        for route in ROUTES.values():
            for section in route.split():
                self.assertNotIn("error", p.policy.resolve_skill(self.root, section), section)

    def test_bad_draft_blocked_before_plan_is_saved(self):
        path = self.root / "knowledge/T-A.md"
        path.write_text(path.read_text().replace("method: automated", "method: misspelled"))
        self.assertIn("method", self.cli("plan", "feature", "T-A", stdin="Find.", ok=False))
        self.assertFalse((self.root / ".chimera/local/work/T-A/plan.json").exists())

    def test_cannot_edit_between_plan_and_start(self):
        self.plan()
        (self.root / "deliverables").mkdir(exist_ok=True)
        (self.root / "deliverables/guide.md").write_text("premature change")
        self.assertIn("before start", self.cli("start", "T-A", ok=False))

    def test_unrelated_check_can_be_added(self):
        self.checks_only()
        self.plan()
        path = self.root / "chimera.yml"
        config = yaml.safe_load(path.read_text())
        config["checks"]["extra"] = dict(builtin="exists", files=["docs/*.md"])
        path.write_text(yaml.safe_dump(config))
        self.cli("start", "T-A")

    def test_cannot_deliver_part_of_unverified_request(self):
        self.checks_only()
        self.plan()
        self.cli("start", "T-A")
        (self.root / "deliverables").mkdir(exist_ok=True)
        (self.root / "deliverables/guide.md").write_text("Find.")
        self.cli("finish", "T-A")
        path = self.root / "knowledge/T-A.md"
        path.write_text(path.read_text().replace("status: accepted", "status: accepted\ndelivery: {ref: local}"))
        self.assertIn("request", self.cli("move", "T-A", "delivered", ok=False))
        self.cli("start", "T-B")
        self.cli("finish", "T-B")
        self.assertIn("request", self.cli("move", "T-A", "delivered", ok=False))
        self.cli("finish", "T-A", "T-B")
        self.cli("move", "T-A", "delivered")
