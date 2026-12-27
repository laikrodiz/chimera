"""2.0 public CLI tests. Review decisions here use synthetic fixtures."""
import json
import sys
import unittest

import yaml
import test_v170


class Workflow(unittest.TestCase):
    setUp = test_v170.Protections.setUp
    cli = test_v170.Protections.cli
    record = test_v170.Protections.record
    task = test_v170.Protections.task
    change = test_v170.Protections.change
    put = test_v170.Protections.put
    plan = test_v170.Protections.plan
    focus = test_v170.Protections.focus
    inspect = test_v170.Protections.inspect
    decide = test_v170.Protections.decide
    result = test_v170.Protections.result

    def risk_policy(self, **kw):
        self.record("P-1", type="policy", status="active", authority="Owner", source="Scope",
                    paths=["deliverables/**"], **kw)

    def mix(self, *, misplaced=False):
        self.risk_policy(risk_paths={"security": ["deliverables/accounts/**"]})
        for letter, path in [("A", "accounts/limits"), ("B", "icons")]:
            name = "knowledge/T-" + letter + ".md"
            ac = yaml.safe_load((self.root / name).read_text().split("---")[1])["acceptance"]
            if (letter == "A") != misplaced:
                ac[0]["proves"] = ["allowed", "denied"]
            self.change(name, owns=["deliverables/" + path + ".md"], depends_on=[],
                        mode="rigorous" if letter == "A" else "standard", acceptance=ac)

    def test_scoped_risk_only_escalates_the_affected_task(self):
        self.mix()
        self.plan()
        packet = self.inspect("plan")
        self.assertIn("security", packet["routes"])
        self.assertEqual(packet["task_risks"], {"T-A": ["security"]})
        self.assertIn("denied", packet["required"])
        self.cli("start", "T-B", ok=False)
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/accounts/limits.md", "Limits.")
        self.put("deliverables/icons.md", "Icons.")
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))

    def test_unrelated_task_cannot_supply_risk_evidence(self):
        self.mix(misplaced=True)
        self.assertIn("T-A", self.plan(ok=False))

    def test_explicit_security_still_requires_rigorous_everywhere(self):
        self.mix()
        out = self.cli("plan", "product", "T-A", "T-B", "--also", "security",
                       "--integration", "links-resolve", stdin=self.request)
        self.assertIn("T-B: raised to rigorous", out)
        for key in ["T-A", "T-B"]:
            task = (self.root / f"knowledge/{key}.md").read_text()
            self.assertEqual(yaml.safe_load(task.split("---")[1])["mode"], "rigorous")

    def test_broad_policy_stays_in_force(self):
        self.risk_policy(risks=["security"], risk_paths={"privacy": ["deliverables/private/**"]})
        self.assertIn("rigorous", self.focus(ok=False))

    def test_bad_path_policy_is_not_silently_ignored(self):
        for rules in [{"securty":["deliverables/**"]}, {"security":[]}, {"security":"bad"}, {"privacy":[1]}]:
            self.risk_policy(risk_paths=rules)
            self.assertIn("risk_paths", self.focus(ok=False))

    def test_late_scoped_risk_blocks_direct_finish(self):
        self.risk_policy(risk_paths={"privacy": ["deliverables/reports/**"]})
        self.put("deliverables/reports/results.md", "Sample")
        self.assertIn("privacy", self.cli("finish", ok=False))

    def test_wildcard_ownership_cannot_hide_a_risk(self):
        self.risk_policy(risk_paths={"security": ["deliverables/seats/**"]})
        self.change("knowledge/T-A.md", owns=["deliverables/**"])
        self.assertIn("rigorous", self.focus(ok=False))

    def test_stale_component_and_unmapped_paths_are_visible(self):
        self.record("ARCH-1", type="component", status="active", paths=["deliverables/legacy/**"])
        self.change("chimera.yml", coverage={"component_paths": ["deliverables/**"]})
        self.put("deliverables/new/service.md", "guide")
        out = self.cli("doctor")
        for text in ("ARCH-1", "deliverables/legacy/**", "deliverables/new/service.md"):
            self.assertIn(text, out)

    def test_unmapped_file_blocks_direct_and_planned_completion(self):
        self.change("chimera.yml", coverage={"component_paths": ["deliverables/**"]})
        self.put("deliverables/guide.md", "Old")
        self.assertIn("component", self.cli("finish", ok=False))
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "New")
        self.assertIn("component", self.cli("finish", "T-A", ok=False))
        self.record("ARCH-1", type="component", status="active", paths=["deliverables/**"])
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_reconcile_cannot_excuse_removing_the_path_mapping(self):
        self.record("ARCH-1", type="component", status="active", paths=["deliverables/**"])
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Release")
        self.change("knowledge/ARCH-1.md", paths=["deliverables/unused/**"])
        self.assertIn("path", self.cli("reconcile", "T-A", stdin='{"ARCH-1":"Still applies."}', ok=False))
        self.cli("finish", "T-A", ok=False)

    def test_optional_coverage_does_not_require_a_ledger_for_every_project(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Sample")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def rule(self, name, **details):
        self.record(name, type="rule", status="active", authority="Owner", source="Owner choice", **details)

    def test_new_rule_resolves_old_links_and_keeps_history(self):
        self.rule("R-OLD")
        self.rule("R-NEW", supersedes=["R-OLD"])
        self.change("knowledge/T-A.md", constrained_by=["R-OLD"])
        self.cli("validate")
        self.assertNotIn("R-OLD", self.cli("list", "--type", "rule"))
        self.assertIn("R-OLD", self.cli("history", "R-NEW"))
        self.assertIn("R-NEW", self.cli("context", "T-A"))
        self.focus()
        self.cli("start", "T-A")
        self.rule("R-NEXT", supersedes=["R-NEW"])
        self.put("deliverables/guide.md", "Sample")
        self.cli("finish", "T-A", ok=False)

    def test_rule_lineage_rejects_conflict_and_cross_type(self):
        self.rule("R-OLD")
        self.rule("R-A", supersedes=["R-OLD"])
        self.rule("R-B", supersedes=["R-OLD"])
        self.assertIn("conflicting", self.cli("validate", ok=False))
        self.rule("R-B", supersedes=["F-A"])
        self.assertIn("supersedes", self.cli("validate", ok=False))

    def test_scheduled_rule_does_not_retire_current_rule_early(self):
        self.rule("R-OLD")
        self.rule("R-NEXT", supersedes=["R-OLD"], effective_from="2099-01-01")
        self.cli("validate")
        out = self.cli("list", "--type", "rule")
        self.assertIn("R-OLD", out)
        self.assertNotIn("R-NEXT", out)

    def test_replacement_is_explicit_and_unstarted_only(self):
        self.record("F-D", type="feature", status="active")
        self.task("T-OLD", "Plan an appointment guide", [1])
        self.change("knowledge/T-A.md", supersedes=["T-OLD"])
        self.focus()
        self.assertIn("cancelled", self.cli("show", "T-OLD"))
        self.assertIn("T-A", self.cli("history", "T-OLD"))
        self.assertIn("T-OLD", self.cli("status", "T-A", "--handoff"))
        self.cli("start", "T-OLD", ok=False)

    def test_replacement_cannot_discard_a_locked_request(self):
        self.focus()
        self.record("F-C", type="feature", status="active")
        self.task("T-C", "New work", [1], supersedes=["T-A"])
        self.assertIn("amend", self.cli("plan", "feature", "T-C", stdin="New work", ok=False))
        self.assertNotIn("cancelled", self.cli("show", "T-A"))

    def approve(self):
        self.result()
        self.decide("result", who="Birch")
        self.cli("finish", "T-A")
        return self.inspect("result")["revision"]

    def test_unrelated_task_notes_and_excluded_report_keep_approval(self):
        old = self.approve()
        self.change("knowledge/T-B.md", progress="Release report prepared")
        self.put("evidence/another-release.txt", "Unrelated report")
        self.assertEqual(self.inspect("result")["revision"], old)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_approval_still_covers_tests_policy_runtime_and_real_inputs(self):
        old = self.approve()
        for name in ["tests/extra.py", "PROJECT.md", "src/shared.py", "AGENTS.md", "knowledge/F-A.md",
                     ".agents/skills/chimera/references/build.md", "chimera.yml"]:
            p = self.root / name
            initial = p.read_bytes() if p.exists() else None
            self.put(name, (p.read_text() if initial else "") + "\n# edited\n")
            import subprocess
            run = subprocess.run([sys.executable, self.tool, "review", "result", "T-A"],
                                 cwd=self.root, capture_output=True, text=True)
            self.assertNotIn("Traceback", run.stderr)
            if not run.returncode:
                self.assertNotEqual(json.loads(run.stdout)["revision"], old, name)
            if initial is None:
                p.unlink()
            else:
                p.write_bytes(initial)

    def test_handoff_does_not_confuse_task_checks_with_approval(self):
        self.focus("--review")
        self.assertIn("review plan", self.cli("status", "T-A", "--handoff"))
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Checked.")
        self.cli("finish", "T-A", ok=False)
        out = self.cli("status", "T-A", "--handoff")
        self.assertIn("review result", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.decide("result", who="Birch")
        self.cli("finish", "T-A")
        fresh = self.cli("status", "T-A", "--handoff")
        self.assertIn("REQUEST VERIFIED", fresh)
        self.assertIn("F-A", fresh)
        self.assertIn("finish.json", fresh)
        self.assertLess(len(fresh), 1800)
        self.put("deliverables/guide.md", "Changed.")
        self.assertNotIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))


    def test_retired_rule_link_follows_current_critical_source(self):
        from chimera_engine.records import Project
        from chimera_engine.verify import critical_sources
        self.rule("R-OLD")
        self.rule("R-NEW", supersedes=["R-OLD"], critical=True)
        self.change("knowledge/R-OLD.md", status="retired")
        criterion = dict(id="AC-1", method="automated", check="no-placeholders", lines=[1],
                         expect="Find a service", source=["R-OLD"])
        self.change("knowledge/T-A.md", acceptance=[criterion])
        self.assertEqual(critical_sources(Project(self.root), criterion), ["R-NEW"])
        self.assertIn("R-NEW", self.focus(ok=False))
        policy = yaml.safe_load((self.root / "chimera.yml").read_text())
        policy["checks"]["known-bad"] = dict(builtin="phrases", files=["samples/bad.md"], require=["Find a service"])
        self.put("samples/bad.md", "Unrelated content")
        self.change("chimera.yml", checks=policy["checks"])
        self.change("knowledge/T-A.md", acceptance=[dict(criterion, sensitivity="known-bad")])
        self.focus()
        self.assertIn("review plan", self.cli("start", "T-A", ok=False))
        self.decide("plan")
        self.cli("start", "T-A")

    def test_cannot_downgrade_explicit_risk_by_replanning(self):
        self.mix()
        self.change("knowledge/T-B.md", mode="rigorous")
        self.cli("plan", "product", "T-A", "T-B", "--also", "security",
                 "--integration", "links-resolve", stdin=self.request)
        self.change("knowledge/T-B.md", mode="standard")
        self.assertIn("route", self.plan(ok=False))

    def test_report_that_is_a_declared_input_still_changes_the_revision(self):
        self.change("chimera.yml", environment={"files": ["evidence/config.txt"]})
        self.put("evidence/config.txt", "a")
        old = self.approve()
        self.put("evidence/config.txt", "b")
        self.assertIn("config.txt", self.cli("review", "result", "T-A", ok=False))
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertNotEqual(old, self.inspect("result")["revision"])

    def test_linked_task_and_code_in_excluded_directories_are_bound(self):
        self.change("knowledge/T-A.md", related_to=["T-B"])
        old = self.approve()
        self.change("knowledge/T-B.md", progress="Related revision.")
        newer = self.inspect("result")["revision"]
        self.assertNotEqual(old, newer)
        self.put("evidence/processor.py", "print('new code')")
        self.assertNotEqual(newer, self.inspect("result")["revision"])

    def test_invalid_component_policy_and_disjoint_risk_paths(self):
        self.risk_policy(risk_paths={"privacy": ["src/**"]})
        self.assertIn("risk_paths", self.cli("validate", ok=False))
        self.change("chimera.yml", coverage={"component_paths": "src/**"})
        self.assertIn("component_paths", self.cli("doctor", ok=False))

    def test_component_requirement_cannot_be_removed_after_plan(self):
        self.change("chimera.yml", coverage={"component_paths": ["deliverables/**"]})
        self.focus()
        self.change("chimera.yml", coverage={})
        self.assertIn("checks changed", self.cli("start", "T-A", ok=False))

    def test_failed_plan_does_not_cancel_roadmap_work(self):
        self.record("F-D", type="feature", status="active")
        self.task("T-OLD", "Proposal", [1])
        self.change("knowledge/T-B.md", depends_on=["T-OLD"])
        self.change("knowledge/T-A.md", supersedes=["T-OLD"])
        self.assertIn("dependencies", self.focus(ok=False))
        self.assertNotIn("cancelled", self.cli("show", "T-OLD"))

    def test_partial_wave_and_approval_still_need_combined_finish(self):
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.cli("finish", "T-A")
        self.assertIn("ready", self.cli("status", "T-A", "--handoff"))
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Find and book.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.decide("result", who="Birch")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-B", "--handoff"))
        self.cli("finish", "T-B", "T-A")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-B", "--handoff"))


    def test_doctor_surfaces_wide_risks_without_rewriting_policy(self):
        self.risk_policy(risks=["security", "privacy"])
        original = (self.root / "knowledge/P-1.md").read_bytes()
        self.assertIn("risk_paths", self.cli("doctor"))
        self.assertEqual(original, (self.root / "knowledge/P-1.md").read_bytes())

    def test_check_covering_a_report_prevents_approval_reuse(self):
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["reports"] = dict(command=[sys.executable, "-c", "pass"], covers=["evidence/**"], reusable=False)
        self.change("chimera.yml", checks=cfg["checks"], always=cfg["always"] + ["reports"])
        self.put("evidence/other.md", "one")
        old = self.approve()
        self.put("evidence/other.md", "two")
        self.assertNotEqual(old, self.inspect("result")["revision"])
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))

    def test_new_risk_in_sibling_is_not_covered_by_request_union(self):
        self.mix()
        self.change("knowledge/T-B.md", owns=["deliverables/art/**"])
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/art/auth/icons.md", "Icon")
        self.assertIn("new risk outside plan", self.cli("finish", "T-B", ok=False))

    def test_roadmap_history_cannot_disappear_on_replan(self):
        self.record("F-D", type="feature", status="active")
        self.task("T-OLD", "Proposal", [1])
        self.change("knowledge/T-A.md", supersedes=["T-OLD"])
        self.focus()
        self.focus()
        self.change("knowledge/T-A.md", supersedes=[])
        self.assertIn("supersedes", self.focus(ok=False))

    def test_coverage_finds_new_files_without_a_second_config(self):
        self.record("ARCH-1", type="component", status="active", paths=["src/stale/**"])
        self.change("chimera.yml", coverage={"code_requires_command_check": True},
                    checks={"unit": dict(command=[sys.executable, "-c", "pass"], covers=["src/**", "tests/**"])},
                    always=["unit"])
        self.put("src/new/module.py", "x = 1")
        self.put("tests/unit.py", "assert True")
        output = self.cli("doctor")
        self.assertIn("src/new/module.py", output)
        self.assertNotIn("tests/unit.py", output)


    def test_amend_keeps_an_inferred_risk_on_its_own_task(self):
        self.mix()
        self.plan()
        for prior, key in [("A", "C"), ("B", "D")]:
            raw = (self.root / f"knowledge/T-{prior}.md").read_text()
            self.put(f"knowledge/T-{key}.md", raw.replace(f"id: T-{prior}", f"id: T-{key}"))
        self.cli("amend", "T-A", "T-C", "T-D", "--reason", "Correct label", "--supersede", "2",
                 stdin="Include the location label.")
        packet = json.loads(self.cli("review", "plan", "T-C"))
        self.assertEqual(packet["task_risks"], {"T-C": ["security"]})
        self.assertIn("allowed", packet["required"])
        self.assertIn("T-A", self.cli("status", "T-D", "--handoff"))

    def test_approval_is_invalidated_by_test_data_under_excluded_reports(self):
        old = self.approve()
        self.put("evidence/tests/fixture.json", "[]")
        self.assertNotEqual(old, self.inspect("result")["revision"])


    def test_noncode_route_cannot_hide_implementation_work(self):
        self.change("chimera.yml", coverage={"code_requires_command_check": True})
        self.change("knowledge/T-A.md", skills=["build/implement", "knowledge/maintain"],
                    owns=["lib/calculator.py", "docs/guide.md"])
        for route in ["document", "process", "research"]:
            self.assertIn("implementation route", self.cli("plan", route, "T-A",
                          stdin="Maintain the calculator and its guide.", ok=False))
        self.cli("plan", "document", "T-A", "--also", "feature", stdin="Add a calculator and its guide.")

    def test_software_project_can_still_plan_documentation_alone(self):
        self.change("chimera.yml", coverage={"code_requires_command_check": True})
        self.change("knowledge/T-A.md", skills=["build/produce"])
        self.cli("plan", "document", "T-A", stdin="Publish the guide.")


    def test_existing_plan_can_finish_and_keeps_full_review_scope(self):
        self.focus("--review")
        path = self.root / ".chimera/local/work/T-A/plan.json"
        saved = json.loads(path.read_text())
        for field in ("explicit_routes", "task_risks"):
            del saved[field]
        path.write_text(json.dumps(saved))
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Legacy guide.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Birch")
        self.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))
        self.put("evidence/other.txt", "Separate report")
        self.assertIn("review result", self.cli("status", "T-A", "--handoff"))

