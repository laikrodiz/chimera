"""2.5 local workflow. All reviewer identities are test fixtures."""
import json
import sys
import unittest
from unittest.mock import patch

import test_v240
from chimera_engine import cli
from chimera_engine.records import Project


class Flow(unittest.TestCase):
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
    criterion = fixture.criterion
    software = fixture.software
    set_probe = fixture.set_probe
    report = fixture.report

    def submit(self, *args, tasks=None, request="Find a service.", route="feature", ok=True):
        if tasks is None:
            tasks = [self.simple()]
        return self.cli("plan", route, "--submit", *args,
                        stdin=json.dumps(dict(request=request, tasks=tasks)), ok=ok)

    def simple(self, **kw):
        return dict(dict(outcome="Find a service", owns=["deliverables/search.md"],
                         source=["F-A"], check="no-placeholders"), **kw)

    def test_submit_one_request_through_normal_lifecycle(self):
        message = self.submit("--start")
        self.assertIn("Started TASK-001", message)
        self.assertIn("### F-A", message)
        self.assertNotIn("Next: start", message)
        t = Project(self.root).task("TASK-001")
        self.assertEqual(t.status, "active")
        self.assertEqual(t.meta["outcome"], "Find a service")
        self.assertEqual(t.meta["acceptance"], [
            dict(id="AC-1", method="automated", check="no-placeholders",
                 source=["F-A"], expect=t.meta["outcome"], lines=[1])])
        self.assertNotIn("Find a service.", t.raw)
        self.put("deliverables/search.md", "Search.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", t.id))

    def test_review_is_preserved_and_local_dependencies_are_resolved(self):
        tasks = [self.simple(lines=[1]), self.simple(outcome="Book", source=["F-B"], lines=[2], depends_on=[1])]
        out = self.submit("--start", "--integration", "links-resolve", tasks=tasks,
                          request=self.request, route="product")
        self.assertIn("review plan TASK-001", out)
        p = Project(self.root)
        self.assertEqual(p.task("TASK-002").links("depends_on"), ["TASK-001"])
        self.assertEqual(p.task("TASK-001").status, "proposed")
        self.cli("start", "TASK-001", ok=False)
        self.assertFalse(any((self.root/".chimera/local/work").glob("*/start.json")))
        packet = json.loads(self.cli("review", "plan", "TASK-001"))
        self.assertEqual(packet["request"], self.request.splitlines())
        self.assertIn("decomposition", packet["required"])

    def test_submit_can_stop_without_start_and_honor_forced_review(self):
        self.submit()
        self.assertEqual(Project(self.root).task("TASK-001").status, "proposed")
        msg = self.submit("--start", "--review")
        self.assertIn("review plan TASK-002", msg)
        self.assertEqual(Project(self.root).task("TASK-002").status, "proposed")

    def test_reject_incomplete_or_privileged_submissions_without_debris(self):
        for task in [self.simple(lines=[1]), self.simple(owns=[]), self.simple(check="unknown"),
                     self.simple(source=["F-Z"]), self.simple(status="accepted"),
                     self.simple(id="T-A"), self.simple(depends_on=[1]), self.simple(depends_on=[2]),
                     self.simple(depends_on=[True]), self.simple(chimera_resources="bad"),
                     self.simple(acceptance=[]), self.simple(acceptnce=[]), self.simple(mode="lightweight")]:
            with self.subTest(task=task):
                self.submit("--start", tasks=[task], request=self.request, ok=False)
                self.assertFalse(list((self.root/"knowledge/tasks").glob("*.md")))
                self.assertFalse(list((self.root/".chimera/local/work").glob("*/plan.json")))
        self.assertIn("line 2", self.submit(tasks=[self.simple(lines=[1])], request=self.request, ok=False))
        self.assertIn("TASK-001", self.submit())

    def test_missing_mapping_for_a_single_obligation_with_multiple_criteria(self):
        task = self.simple()
        del task["check"]
        task["acceptance"] = [dict(expect=x, check="no-placeholders") for x in ("First", "Second")]
        self.assertIn("line 1", self.submit(tasks=[task], ok=False))
        for c in task["acceptance"]:
            c["lines"] = [1]
        self.submit(tasks=[task])
        self.assertEqual([x["id"] for x in Project(self.root).task("TASK-001").meta["acceptance"]], ["AC-1","AC-2"])

    def test_structured_safety_fields_are_not_lost(self):
        self.record("P-NEW", type="policy", status="active", source="User", authority="Owner",
                    chimera_resources=["directory"], risks=["security"])
        task = self.simple(chimera_resources=["directory"], proves=["allowed", "denied"], out_of_scope=["Account changes"])
        msg = self.submit("--start", tasks=[task])
        self.assertIn("review plan TASK-001", msg)
        self.assertIn("P-NEW", msg)
        t = Project(self.root).task("TASK-001")
        self.assertEqual(t.meta["mode"], "rigorous")
        self.assertEqual(t.meta["out_of_scope"], task["out_of_scope"])

    def test_unknown_root_field_and_conflicting_ids_rejected(self):
        body = json.dumps(dict(tasks=[self.simple()], request="Find.", review=True))
        self.cli("plan","feature","--submit",stdin=body,ok=False)
        self.cli("plan","feature","--submit","T-A",stdin=body,ok=False)
        self.assertFalse(list((self.root/"knowledge/tasks").glob("*.md")))

    def test_targeted_actions_resources_and_transitive_knowledge(self):
        self.record("P-VOICE",type="policy",status="active",authority="Owner",source="User",
                    chimera_actions=["announce"],risks=["privacy"],governed_by=["D-1"])
        self.record("D-1",type="decision",status="accepted",authority="Owner",source="User",recorded_at="2024-01-01")
        self.record("R-KEY",type="rule",status="active",authority="Owner",source="User",chimera_resources=["badges"])
        self.change("knowledge/T-A.md",chimera_actions=["announce"])
        msg = self.focus(ok=False)
        self.assertIn("exclusion", msg)
        self.change("knowledge/T-A.md",acceptance=[
            self.criterion(check="no-placeholders",proves=["exclusion"])])
        out = self.focus()
        self.assertIn("### P-VOICE", out)
        self.assertIn("### D-1", out)
        self.assertNotIn("### R-KEY", out)
        self.assertIn("review plan T-A",out)
        self.assertIn("P-VOICE", self.cli("impact","--action","announce"))
        self.assertIn("R-KEY", self.cli("impact","--resource","badges"))
        self.assertNotIn("R-KEY", self.cli("impact","--resource","badge"))
        self.decide("plan")
        self.change("knowledge/T-A.md",chimera_actions=[])
        self.assertIn("stale plan",self.cli("start","T-A",ok=False))

    def test_malformed_rule_scope_is_rejected(self):
        self.record("R-1",type="rule",status="active",authority="Owner",source="User",chimera_actions="approve")
        self.assertIn("actions",self.cli("validate",ok=False))

    def test_one_preview_checks_only_the_selected_task_and_cannot_accept(self):
        self.software()
        self.change("chimera.yml",always=["together"])
        self.put("tests/together.py","raise AssertionError('required at finish')\n")
        self.focus()
        self.cli("check","T-A",ok=False)
        self.cli("start","T-A")
        self.put("src/a.py","value=0")
        msg = self.cli("check","T-A")
        self.assertIn("PROVISIONAL", msg)
        self.assertIn("verify-a",msg)
        self.assertNotIn("together",msg)
        self.assertFalse(self.report.exists())
        self.assertEqual(Project(self.root).task("T-A").status,"active")
        self.assertIn("together",self.cli("finish","T-A",ok=False))

    def test_preview_includes_negative_checks_and_rejects_contract_changes(self):
        self.software()
        self.put("tests/mutant.py","assert True\n")
        self.change("knowledge/T-A.md",acceptance=[self.criterion(sensitivity="mutant")])
        self.focus()
        self.cli("start","T-A")
        out = self.cli("check","T-A",ok=False)
        self.assertIn("mutant",out)
        self.assertFalse(self.report.exists())
        self.change("chimera.yml",checks={})
        self.cli("check","T-A",ok=False)

    def test_combined_preview_before_live_trial_is_only_provisional(self):
        self.software()
        self.change("knowledge/T-B.md", acceptance=[self.criterion("B"),
                 dict(id="AC-2",method="manual",source=["F-B"],expect="Device trial",lines=[2],proves=["live"])])
        self.cli("plan","product","T-A","T-B","--integration","together",stdin=self.request)
        self.decide("plan")
        self.cli("start","T-A","T-B")
        self.put("src/a.py","a=1")
        self.put("src/b.py","b=1")
        self.assertNotIn("together", self.cli("check","T-A"))
        out=self.cli("check","T-A","T-B")
        for term in ("verify-a","verify-b","together","PROVISIONAL","AC-2"):
            self.assertIn(term,out)
        self.assertFalse(self.report.exists())
        self.assertFalse(self.report.with_name("request.json").exists())
        self.assertIn("observation required", self.cli("finish","T-A","T-B",ok=False))
        self.cli("review","result","T-A",ok=False)

    def test_preview_reports_mutating_tests(self):
        self.software()
        self.put("tests/verify-a.py","from pathlib import Path\nPath('src/a.py').write_text('bad')\n")
        self.focus()
        self.cli("start","T-A")
        self.put("src/a.py","initial")
        self.assertIn("changed", self.cli("check","T-A",ok=False))
        self.assertFalse(self.report.exists())

    def test_existing_option_order_is_still_valid(self):
        self.cli("plan", "product", "--integration", "links-resolve", "T-A", "T-B", stdin=self.request)

    def test_comments_cannot_silently_truncate_obligations(self):
        prefix = "request: Fix issue #12 and keep repeats\ntasks:\n- outcome: Keep the request\n"
        tail = "  owns: [deliverables/guide.md]\n  source: [F-A]\n  check: no-placeholders\n"
        for text in [prefix, prefix.replace("issue #12","issue 12").replace("Keep the request","Keep #12")]:
            out = self.cli("plan","feature","--submit","--start",stdin=text+tail,ok=False)
            self.assertIn("quote",out.lower())
        out = self.cli("plan","feature","--submit",stdin=prefix.replace("request: Fix", "request: |\n  Fix")+tail)
        self.assertIn("Fix issue #12 and keep repeats",out)
        self.assertIn("TASK-001",out)

    def test_yaml_must_preserve_separate_request_lines(self):
        for value in (">\n  Find it.\n  Keep repeats.", "Find it.\n  Keep repeats.",
                      '"Find it.\n  Keep repeats."', "'Find it.\n  Keep repeats.'"):
            body = f"request: {value}\ntasks: " + json.dumps([self.simple()])
            msg = self.cli("plan", "feature", "--submit", "--start", stdin=body, ok=False)
            self.assertIn("literal", msg)
        self.assertNotIn("TASK-001", Project(self.root).records)
        self.submit(request="Find it.\nKeep repeats.", ok=False)
        self.submit(request="Find it.\nKeep repeats.", tasks=[self.simple(lines=[1, 2])])
        data = json.loads((self.root/".chimera/local/work/TASK-001/plan.json").read_text())
        self.assertEqual(data["request"], ["Find it.", "Keep repeats."])

    def test_block_header_cannot_swallow_a_requirement(self):
        body = "request: |- # keep repeats\n  Find it.\ntasks: " + json.dumps([self.simple()])
        msg = self.cli("plan", "feature", "--submit", stdin=body, ok=False)
        self.assertIn("comment", msg)
        self.assertNotIn("TASK-001", Project(self.root).records)
        self.cli("plan", "feature", "--submit", stdin=body.replace(" # keep repeats", ""))
        self.submit(request="Find #42.")

    def test_prior_closed_tasks_with_custom_metadata_do_not_block_other_plans(self):
        for status in ("delivered", "cancelled", "accepted"):
            self.change("knowledge/T-A.md", status=status, skills="legacy", actions="list", resources=[])
            self.cli("validate")
        self.change("knowledge/T-B.md", skills=None)
        self.submit("--start")

    def test_submission_honors_existing_criterion_names_and_rejects_bad_lists(self):
        for props in [dict(skills="build/migrate"),dict(out_of_scope="No accounts"),
                      dict(skills=[False]),dict(owns=[""]),dict(out_of_scope=[1])]:
            self.submit("--start",tasks=[self.simple(**props)],ok=False)
        task = self.simple()
        task["acceptance"] = [dict(id="AC-9",check=task.pop("check"))]
        self.assertIn("AC-9",self.submit(tasks=[task]))
        self.assertEqual(Project(self.root).task("TASK-001").meta["acceptance"][0]["id"],"AC-9")

    def test_topic_added_to_legacy_work_requires_reconciliation(self):
        from helpers import legacy_policy
        legacy_policy(self.root)
        self.change("knowledge/T-A.md",chimera_actions=["publish"])
        self.cli("start","T-A")
        self.put("deliverables/guide.md","Current guide")
        self.record("R-NEW",type="rule",status="active",authority="Owner",source="User",
                    chimera_actions=["publish"],critical=True)
        self.assertIn("R-NEW",self.cli("finish","T-A",ok=False))

    def test_preexisting_metadata_leaves_verified_contracts_and_dependencies_intact(self):
        # A 2.4.1 contract omitted these private fields from the saved plan and receipt.
        self.submit("--start")
        self.put("deliverables/search.md", "Search.")
        self.cli("finish", "TASK-001")
        path = Project(self.root).task("TASK-001").path
        self.change(path, actions=["publish"], resources="notes")
        self.assertIn("VERIFIED (current inputs)", self.cli("status", "TASK-001"))
        item = self.simple(outcome="Book", depends_on=["TASK-001"], owns=["deliverables/book.md"])
        self.assertIn("Started TASK-002", self.submit("--start", request="Book.", tasks=[item]))

    def test_historical_rules_and_custom_fields_do_not_opt_into_routing(self):
        self.record("D-OLD", type="decision", status="rejected", actions=None)
        self.record("R-OLD", type="rule", status="retired", actions="approve")
        self.record("R-NEW", type="rule", status="active", source="User", authority="Owner",
                    actions=["publish"], resources=["notes"], risks=["privacy"])
        self.cli("validate")
        self.change("knowledge/T-A.md", actions=["publish"], resources=["notes"])
        self.assertNotIn("R-NEW", self.focus())

    def test_submit_fails_without_silently_weakening_existing_routing(self):
        self.change("knowledge/T-A.md",skills="build/migrate")
        self.assertIn("skills",self.focus(ok=False))

    def test_submission_failure_preserves_prior_records_and_allocates_no_plan(self):
        import contextlib
        import io
        from chimera_engine import local_work
        raw = json.dumps(dict(request=self.request,tasks=[
            self.simple(lines=[1]), self.simple(outcome="Book",lines=[2],source=["F-B"],owns=["deliverables/b.md"])]))
        existing = (self.root/"knowledge/T-A.md").read_bytes()
        save=local_work.save
        def fail_second(p,data,**kwargs):
            if p.parent.name=="TASK-002": raise OSError("probe")
            return save(p,data,**kwargs)
        with patch.object(local_work,"save",side_effect=fail_second), patch.object(sys,"stdin",io.StringIO(raw)), \
                contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["--root",str(self.root),"plan","product","--submit","--integration","links-resolve"]),2)
        self.assertFalse(any((self.root/"knowledge/tasks").glob("*.md")))
        self.assertFalse(any((self.root/".chimera/local/work").glob("*/plan.json")))
        self.assertEqual(existing,(self.root/"knowledge/T-A.md").read_bytes())
