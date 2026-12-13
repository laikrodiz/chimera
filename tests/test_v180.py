"""Fewer prompts must preserve independent evidence and full task context."""
import json
import unittest

import test_v170


class Streamlining(unittest.TestCase):
    setUp = test_v170.Protections.setUp
    cli = test_v170.Protections.cli
    record = test_v170.Protections.record
    task = test_v170.Protections.task
    change = test_v170.Protections.change
    focus = test_v170.Protections.focus
    put = test_v170.Protections.put
    decide = test_v170.Protections.decide
    inspect = test_v170.Protections.inspect
    plan = test_v170.Protections.plan
    components = test_v170.Protections.components
    docs = test_v170.Protections.docs

    def independent(self):
        self.change("knowledge/T-B.md", owns=["deliverables/b.md"], depends_on=[])

    def test_solo_can_start_after_plan_without_ready(self):
        self.assertIn("Next: start T-A", self.focus())
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_schedule_does_not_authorize_unapproved_work(self):
        plan = self.plan()
        self.assertIn("review plan T-A", plan)
        self.assertNotIn("Next: start", plan)
        for ids in (["T-A"], ["T-A", "T-B"]):
            schedule = self.cli("ready", *ids)
            self.assertNotIn("build directly", schedule)
            self.assertNotIn("builds directly", schedule)
            self.assertIn("dependencies", schedule.lower())
        self.assertIn("review plan", self.cli("start", "T-A", ok=False))
        self.decide("plan")
        self.assertIn("dependency", self.cli("start", "T-B", ok=False))

    def test_shared_contract_once_in_plan_full_for_each_worker(self):
        self.independent()
        self.record("RULE-X", type="rule", status="active", authority="Owner",
                    source="Policy", paths=["deliverables/**"])
        path = self.root / "knowledge/RULE-X.md"
        path.write_text(path.read_text() + "Keep the original order.\n")
        self.change("knowledge/T-B.md", implements=["F-A"])
        out = self.plan()
        self.assertEqual(out.count("Keep the original order."), 1)
        self.assertEqual(out.count("### F-A"), 1)
        self.assertIn("RULE-X", out.split("# Context for T-B")[1])
        self.assertIn("F-A", out.split("# Context for T-B")[1])
        for tid in ("T-A", "T-B"):
            for command in (("context", tid), ("brief", tid, "--role", "engineer")):
                worker = self.cli(*command)
                self.assertIn("Keep the original order.", worker)
                self.assertIn("### F-A", worker)

    def test_repeat_contract_still_counts_toward_standalone_budget(self):
        self.independent()
        self.record("RULE-X", type="rule", status="active", authority="Owner",
                    source="Policy", paths=["deliverables/**"])
        path = self.root / "knowledge/RULE-X.md"
        path.write_text(path.read_text() + "Shared. " * 120)
        self.change("knowledge/T-B.md", summary="Additional detail. " * 35)
        self.cli("context", "T-A", "--max-chars", "1800")
        self.assertIn("OVERFLOW", self.cli("plan", "product", "T-A", "T-B",
                      "--integration", "links-resolve", "--max-chars", "1800",
                      stdin=self.request, ok=False))

    def test_pending_never_announces_success_and_final_verdict_is_unique(self):
        self.independent()
        self.plan()
        self.decide("plan")
        out = self.cli("start", "T-A", "T-B")
        self.assertNotIn("Tell the user:", out)
        for tid in ("T-A", "T-B"):
            self.assertIn(tid, out)
            brief = self.cli("brief", tid, "--role", "engineer")
            self.assertNotIn("Tell the user:", brief)
            self.assertIn("Engineer " + tid, brief)
        self.put("deliverables/guide.md", "Find.")
        self.put("deliverables/b.md", "Book.")
        pending = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("REQUEST PENDING", pending)
        self.assertNotIn("Tell the user:", pending)
        self.decide("result", who="Birch")
        done = self.cli("finish", "T-A", "T-B")
        self.assertEqual(done.count("REQUEST VERIFIED"), 1)
        for tid in ("T-A", "T-B"):
            self.assertIn(tid + "/finish.json", done)
        self.put("deliverables/b.md", "Edited after review.")
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))

    def test_briefs_are_limited_to_task_engineers_and_verifiers(self):
        help_text = self.cli("brief", "--help")
        self.assertIn("{engineer,verifier}", help_text)
        self.assertNotIn("--question", help_text)
        for role in ("scout", "maintainer"):
            self.cli("brief", "T-A", "--role", role, ok=False)
        self.cli("brief", "--role", "scout", "--question", "Find callers", ok=False)
        self.cli("brief", "T-A", "--role", "engineer", "--question", "Find callers", ok=False)
        self.assertFalse((self.root / ".chimera/local/work/T-A").exists())

    def test_lead_owns_discovery_and_records_without_changing_authority(self):
        root = self.root / ".agents/skills/chimera"
        skill = (root / "SKILL.md").read_text()
        self.assertIn("callers", skill)
        procedure = (root / "references/plan.md").read_text()
        self.assertIn("investigates and maintains records", procedure)
        self.assertIn("reconcile TASK-ID", procedure)
        for name in ("coordinate", "diagnose", "cli"):
            text = (root / "references" / (name + ".md")).read_text().lower()
            self.assertNotIn("scout", text)
            self.assertNotIn("maintainer", text)
        self.assertIn("role: maintainer", (self.root / "chimera.yml").read_text())
        self.assertIn("maintainer", (root / "references/guide.md").read_text())

    def test_lead_must_reconcile_unchanged_affected_records(self):
        self.docs()
        self.assertIn("ARCH-A", self.cli("finish", "T-A", ok=False))
        self.cli("reconcile", "T-A", stdin=json.dumps({
            "ARCH-A": "The existing file structure still applies.",
            "F-A": "The directory still supports lookup."}))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_installed_instructions_are_consistent(self):
        root = self.root / ".agents/skills/chimera"
        skill = (root / "SKILL.md").read_text()
        procedure = (root / "references/plan.md").read_text()
        self.assertIn("stable acceptance sources", procedure)
        self.assertIn("equivalent wording", procedure)
        self.assertIn("documentation", procedure)
        self.assertIn("incomplete", procedure)
        self.assertNotIn("Relay each", skill)
        self.assertNotIn("Run `python3 .chimera/chimera.py` at root", skill)
        self.assertNotIn("name the principle", (root / "references/principles.md").read_text())
        self.assertIn("reconcile", (root / "references/knowledge.md").read_text())
        self.assertNotIn("When uncertainty exists, launch", (root / "references/coordinate.md").read_text())
        self.assertIn("lines:", (root / "assets/templates/task.md").read_text())

    def test_resume_points_to_review_instead_of_start_or_false_completion(self):
        self.plan()
        before = self.cli("status")
        self.assertIn("review plan T-A", before)
        self.assertNotIn("start T-A", before)
        self.assertIn("review plan T-A", self.cli("status", "T-A"))
        self.decide("plan")
        self.assertIn("start T-A", self.cli("status"))
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.cli("finish", "T-A")
        self.assertNotIn("review result", self.cli("status"))
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Find and book.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("review result T-A", self.cli("status", "T-B"))
        pending = self.cli("status")
        self.assertNotIn("No active or open tasks", pending)
        self.assertEqual(pending.count("review result T-A"), 1)
        self.decide("result", who="Birch", approve=False)
        self.assertIn("rejected", self.cli("status").lower())
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-A", "T-B", ok=False))

    def test_planned_start_preserves_new_constraints_without_repeating_acceptance(self):
        self.focus()
        out = self.cli("start", "T-A")
        self.assertIn("F-A", out)
        self.assertNotIn("success = AC-1", out)
        self.assertIn("AC-1", self.cli("context", "T-A"))

    def test_resume_distinguishes_individual_and_combined_evidence(self):
        self.independent()
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/guide.md", "Find.")
        self.put("deliverables/b.md", "Book.")
        self.cli("finish", "T-A")
        self.cli("finish", "T-B")
        board = self.cli("status")
        self.assertIn("finish T-A T-B", board)
        self.assertNotIn("review result", board)
        self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("review result", self.cli("status"))
        self.put("deliverables/b.md", "Revised.")
        self.assertIn("STALE", self.cli("status", "T-B"))
        self.assertNotIn("review result", self.cli("status"))

    def test_corrected_result_requests_fresh_review(self):
        test_v170.Protections.result(self)
        self.decide("result", who="Birch", approve=False)
        self.assertIn("rejected", self.cli("status"))
        self.put("deliverables/guide.md", "Find by region.")
        self.cli("finish", "T-A", ok=False)
        board = self.cli("status")
        self.assertIn("review result T-A", board)
        self.assertNotIn("rejected", board)
        self.assertNotIn("start T-B", board)
        self.assertIn("plan required for T-B", board)

    def test_installed_route_evidence_matches_engine(self):
        from chimera_engine.review import CONTROLS

        routing = (self.root / ".agents/skills/chimera/references/routing.md").read_text()
        table = routing.split("| Route | Required evidence |")[1].split("\n\n")[0]
        names = {}
        for row in table.strip().splitlines()[1:]:
            routes, controls = row.strip("|").split("|")
            for route in routes.strip().split(" or "):
                names[route] = controls.strip().replace(",", "")
        self.assertEqual(names, CONTROLS)

    def test_only_complete_brief_records_the_revision_shown_to_verifier(self):
        self.focus()
        self.cli("start", "T-A")
        marker = self.root / ".chimera/local/work/T-A/verifier-brief.json"
        failed = self.cli("brief", "T-A", "--role", "verifier", "--max-chars", "10", ok=False)
        self.assertIn("CONTEXT OVERFLOW", failed)
        self.assertFalse(marker.exists())
        self.assertNotIn("prepared a brief", failed)
        context = self.cli("context", "T-A").strip()
        for role in ("engineer", "verifier"):
            brief = self.cli("brief", "T-A", "--role", role)
            self.assertIn(context, brief)
            self.assertEqual(brief.count("Mode: "), 1)
            self.assertIn("Workflow: local", brief)
        revision = json.loads(marker.read_text())["revision"][:12]
        self.assertIn("Tested revision: " + revision, brief)
        self.assertIn("--revision " + revision, brief)
