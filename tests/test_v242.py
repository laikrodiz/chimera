"""Compact routine communication without suppressing requirements or evidence."""
import json
import unittest

import test_v240


class Communication(unittest.TestCase):
    fixture = test_v240.Release
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    focus = fixture.focus
    change = fixture.change
    decide = fixture.decide
    inspect = fixture.inspect
    plan = fixture.plan
    task = fixture.task
    record = fixture.record
    reviewed = fixture.reviewed

    def test_wave_routes_keep_the_full_contract_and_drop_unrelated_detail(self):
        self.change("knowledge/T-A.md", implements=["F-A"])
        self.change("knowledge/T-B.md", title="Book an appointment", depends_on=[], owns=["deliverables/b.md"], implements=["F-A"],
                    outcome="Distinct booking outcome plus private implementation detail.")
        self.plan()
        self.decide("plan")
        self.cli("start","T-A","T-B")
        self.cli("wave","T-A","T-B")
        brief=self.cli("brief","T-A","--role","engineer")
        for term in ("AC-1","### F-A","deliverables/guide.md","T-B","Book an appointment","Shared interface"):
            self.assertIn(term,brief)
        self.assertNotIn("private implementation detail",brief)
        self.assertIn("private implementation detail",self.cli("show","T-B"))
        self.change("knowledge/T-A.md",related_to=["T-B"])
        self.assertIn("private implementation detail",self.cli("brief","T-A","--role","engineer"))

    def test_shared_results_print_once_but_are_saved_for_every_member(self):
        for key in ["T-A","T-B"]:
            self.change(f"knowledge/{key}.md",depends_on=[],owns=[f"deliverables/{key}.md"])
        self.plan()
        self.decide("plan")
        self.cli("start","T-A","T-B")
        for key in ["T-A","T-B"]:
            self.put(f"deliverables/{key}.md","Ready")
        out = self.cli("finish","T-A","T-B",ok=False)
        self.assertEqual(out.count("always/links-resolve: passing"),1)
        self.assertIn("review result",out)
        for key in ["T-A","T-B"]:
            p=self.root/f".chimera/local/work/{key}/finish.json"
            self.assertEqual(json.loads(p.read_bytes())["checks"]["always/links-resolve"]["state"],"passing")
        self.put("deliverables/T-A.md","[invalid](missing.md)")
        failed=self.cli("finish","T-A","T-B",ok=False)
        self.assertIn("failing",failed)
        self.assertNotIn("REQUEST VERIFIED",failed)

    def test_next_action_and_guidance_are_reachable_in_the_installed_copy(self):
        refs=self.root/".agents/skills/chimera/references"
        plan=(refs/"plan.md").read_text().split("## decompose")[1].split("## acceptance")[0]
        self.assertIn("--submit",plan)
        self.assertIn("check TASK-ID",plan)
        self.assertIn("status TASK-ID --handoff",plan)
        self.assertIn("prototype",(refs/"product.md").read_text().lower())
        self.assertIn("prototype",plan.lower())
        self.assertIn("actions",(refs/"routing.md").read_text())
