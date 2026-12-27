"""Efficiency must preserve task scope, evidence and review gates."""

import json
import unittest

import test_v170
from helpers import PACKAGE


class Efficiency(unittest.TestCase):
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
    result = test_v170.Protections.result

    def test_installed_startup_and_routes(self):
        skill = self.root / ".agents/skills/chimera"
        text = (skill / "SKILL.md").read_text()
        bridge = (self.root / "AGENTS.md").read_text()
        self.assertEqual(bridge, (PACKAGE / "AGENTS.md").read_text())
        self.assertLess(len(text + bridge), 4300)
        self.assertNotIn("### Common routes", text)
        self.assertIn("references/routing.md", text)
        routes = (skill / "references/routing.md").read_text()
        for section in (
            "### Common routes",
            "### When the work shifts mid-task",
            "security/privacy",
            "plan/decompose",
        ):
            self.assertIn(section, routes)
        self.assertIn("references/plan.md#decompose", text)
        self.assertIn("references/cli.md#evidence-and-reviews", text)
        procedure = (skill / "references/plan.md").read_text()
        for key in ("--also", "product", "reconcile", "amend", "review result"):
            self.assertIn(key, procedure)
        self.assertIn("witness", (skill / "references/cli.md").read_text())

    def test_engineering_rules_are_in_installed_startup(self):
        skill = self.root / ".agents/skills/chimera/SKILL.md"
        startup = skill.read_text().split("## Select the workflow")[0].lower()
        for rule in ("smallest sufficient", "ownership", "interfaces", "invariants",
                     "before coding", "one record", "deterministic checks", "never simulate"):
            with self.subTest(rule=rule):
                self.assertIn(rule, startup)

    def test_route_selection_precedes_task_creation(self):
        skill = self.root / ".agents/skills/chimera/SKILL.md"
        before_tasks = skill.read_text().split('new task "Title"')[0]
        self.assertIn("references/routing.md#common-routes", before_tasks)
        self.assertIn("Before writing tasks", before_tasks)
        self.assertIn("all applicable routes", before_tasks)
        self.assertIn("impact --changed", before_tasks)

    def test_ready_distinguishes_eligibility_from_launch(self):
        self.change("knowledge/T-B.md", owns=["deliverables/b.md"], depends_on=[])
        self.plan()
        ready = self.cli("ready", "T-A", "T-B")
        self.assertIn("T-A", ready)
        self.assertIn("T-B", ready)
        self.assertIn("coordination", ready.lower())
        self.assertIn("sequential", ready.lower())
        self.assertNotIn("safe to dispatch together", ready)
        self.cli("start", "T-A", ok=False)
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-A"))
        self.cli("start", "T-B")
        self.put("deliverables/b.md", "Book.")
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.decide("result", who="Birch")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_plan_inspection_has_deduplicated_context_and_checks(self):
        self.record(
            "RULE-X", type="rule", status="active", authority="Owner", source="Policy", paths=["deliverables/**"]
        )
        self.plan()
        packet = self.inspect("plan")
        info = packet["inspection"]
        self.assertEqual(set(info["tasks"]), {"T-A", "T-B"})
        self.assertIn("Book an appointment", info["tasks"]["T-B"])
        self.assertIn("RULE-X", info["records"])
        self.assertIn("F-A", info["records"])
        self.assertEqual(set(info["checks"]), {"links-resolve", "no-placeholders"})
        self.assertIn("links", info["checks"]["links-resolve"]["builtin"])
        self.assertEqual(info["omitted"], [])
        self.assertNotIn("results", info)
        self.assertIn("decomposition", packet["required"])

    def test_result_summary_does_not_replace_a_witness(self):
        self.result(True)
        packet = self.inspect("result")
        info = packet["inspection"]
        self.assertEqual(info["checks"]["unit"]["covers"], ["deliverables/**"])
        self.assertIn("unit", info["results"]["T-A"]["checks"])
        self.assertIn("deliverables/guide.md", info["results"]["T-A"]["files"])
        self.assertNotIn("attempts", json.dumps(info))
        self.assertIn("trial", packet["required"])
        self.decide("result", who="Birch", ok=False)
        self.put("deliverables/guide.md", "Edit after measurement.")
        self.cli("review", "result", "T-A", ok=False)

    def test_large_records_are_explicitly_redirected(self):
        path = self.root / "knowledge/F-A.md"
        path.write_text(path.read_text() + "Long detail " * 780 + "tail marker")
        self.cli("plan", "feature", "T-A", "--review", "--max-chars", "30000", stdin="Find.")
        info = self.inspect("plan")["inspection"]
        self.assertIn("knowledge/F-A.md", info["omitted"])
        self.assertNotIn("F-A", info["records"])
        self.assertNotIn("tail marker", json.dumps(info))
        self.assertIn("T-A", info["tasks"])

    def test_doctor_checks_playbooks_in_routing_reference(self):
        (self.root / ".agents/skills/chimera/references/diagnose.md").unlink()
        self.assertIn("diagnose.md", self.cli("doctor", ok=False))

    def test_review_omits_unrelated_checks_and_output(self):
        import sys

        self.change(
            "chimera.yml",
            checks={
                "no-placeholders": dict(
                    command=[sys.executable, "-c", "print(chr(97)*300)"], reusable=False, covers=["deliverables/**"]
                ),
                "unrelated": dict(command=["unused"], covers=["other/**"]),
            },
            always=["no-placeholders"],
        )
        self.result()
        info = self.inspect("result")["inspection"]
        self.assertNotIn("unrelated", info["checks"])
        self.assertNotIn("a" * 100, json.dumps(info))

    def test_board_does_not_instruct_bulk_start_for_two_ready_tasks(self):
        self.change("knowledge/T-B.md", owns=["deliverables/b.md"], depends_on=[])
        self.plan()
        self.decide("plan")
        out = self.cli("status")
        self.assertIn("ready T-A T-B", out)
        self.assertNotIn("start T-A T-B", out)
