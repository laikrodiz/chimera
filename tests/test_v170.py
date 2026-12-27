"""Public command regressions for local 1.7. Review identities are test fixtures."""

import json
import sys
import unittest

import test_v160


class Protections(unittest.TestCase):
    setUp = test_v160.Gates.setUp
    cli = test_v160.Gates.cli
    task = test_v160.Gates.task
    change = test_v160.Gates.change
    record = test_v160.Gates.record
    plan = test_v160.Gates.plan
    focus = test_v160.Gates.focus
    put = test_v160.Gates.put
    decide = test_v160.Gates.decide
    inspect = test_v160.Gates.inspect

    def test_rejected_plan_requires_substantive_revision(self):
        self.plan()
        self.decide("plan", approve=False)
        self.plan()
        self.decide("plan", who="Other", ok=False)
        self.change("knowledge/T-A.md", outcome="Find by service type")
        self.plan()
        self.decide("plan", who="Other")

    def result(self, software=False):
        if software:
            self.change(
                "chimera.yml",
                coverage={"code_requires_command_check": True},
                checks={"unit": dict(command=[sys.executable, "-c", "assert True"], reusable=False, covers=["deliverables/**"])},
                always=["unit"],
            )
            self.change(
                "knowledge/T-A.md",
                acceptance=[
                    dict(id="AC-1", method="automated", source=["F-A"], expect="Find it", check="unit", lines=[1])
                ],
            )
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find it.")
        self.cli("finish", "T-A", ok=False)

    def test_rejection_survives_repeat_finish_and_new_reviewer(self):
        self.result()
        self.decide("result", who="Bob", approve=False)
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Charlie", ok=False)
        self.put("deliverables/guide.md", "Search by location.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Charlie")
        self.cli("finish", "T-A")

    def test_rejection_survives_edit_and_revert(self):
        self.result()
        self.decide("result", who="Bob", approve=False)
        for text in ("Different.", "Find it."):
            self.put("deliverables/guide.md", text)
            self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Charlie", ok=False)

    def test_software_requires_executed_assertion(self):
        self.result(True)
        self.decide("result", who="Bob", ok=False)
        for probe in ("assert 1 == 1", "if False: assert x", "x = 0\nassert x", "raise SystemExit(0)\nassert x"):
            self.witness(probe, ok=False)
        self.decide("result", who="Bob", ok=False)
        self.witness()
        self.decide("result", who="Charlie", ok=False)
        self.decide("result", who="Bob")
        self.cli("finish", "T-A")

    def witness(self, source=None, ok=True, rev=None):
        return self.cli(
            "witness",
            "T-A",
            "--by",
            "Verifier Bob",
            "--revision",
            rev or self.inspect("result")["revision"],
            stdin=source
            or "from pathlib import Path\np=Path('deliverables/guide.md')\nassert 'Find' in p.read_text()\np.unlink()",
            ok=ok,
        )

    def test_witness_isolated_and_bound_to_result(self):
        self.result(True)
        rev = self.inspect("result")["revision"]
        self.witness()
        self.put("deliverables/guide.md", "Find by region.")
        self.cli("finish", "T-A", ok=False)
        self.witness(ok=False, rev=rev)
        self.decide("result", who="Bob", ok=False)
        self.witness()
        self.assertTrue((self.root / "deliverables/guide.md").exists())
        self.witness("x = 0\nassert x", ok=False)
        self.decide("result", who="Bob", ok=False)

    def test_wildcard_feature_needs_decomposition_review(self):
        self.change("knowledge/T-A.md", owns=["deliverables/**", "tests/check.py"])
        self.focus()
        self.cli("start", "T-A", ok=False)
        self.assertIn("decomposition", self.inspect("plan")["required"])

    def test_product_review_must_address_split(self):
        self.plan()
        self.decide("plan", omit="decomposition", ok=False)

    def components(self):
        for key, name in (("A", "guide"), ("B", "booking")):
            self.record(
                "ARCH-" + key,
                type="component",
                status="active",
                paths=["deliverables/" + name + ".md"],
                implements=["F-" + key],
            )

    def test_linked_scopes_need_distinct_tasks_even_when_review_off(self):
        self.components()
        self.change("chimera.yml", independent_review="off")
        self.change("knowledge/T-A.md", owns=["deliverables/guide.md", "deliverables/booking.md"])
        self.assertIn("F-B", self.focus(ok=False))

    def test_dynamic_scope_growth(self):
        self.components()
        self.change("chimera.yml", independent_review="off")
        self.change("knowledge/T-A.md", owns=["deliverables/**"], reconciled=["ARCH-A", "ARCH-B"])
        self.focus()
        self.cli("start", "T-A")
        for name in ("guide", "booking"):
            self.put("deliverables/" + name + ".md", "Sample")
        self.assertIn("split", self.cli("finish", "T-A", ok=False))

    def test_common_cause_can_stay_one_task(self):
        self.components()
        self.change("knowledge/T-A.md", owns=["deliverables/guide.md", "deliverables/booking.md"])
        test_v160.Gates.controls(self, "reproduction", "cause", "regression")
        self.cli("plan", "bug", "T-A", stdin="Correct the shared formatting error.")

    def docs(self):
        self.components()
        self.change("knowledge/T-A.md", reconciled=["ARCH-A"])
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Directory")

    def test_record_ids_are_insufficient_and_reasons_expire(self):
        self.docs()
        self.assertIn("F-A", self.cli("finish", "T-A", ok=False))
        self.cli("reconcile", "T-A", stdin='{"ARCH-A":"Still accurate"}', ok=False)
        self.cli("reconcile", "T-A", stdin='{"ARCH-A":" ", "F-A":"."}', ok=False)
        self.cli(
            "reconcile",
            "T-A",
            stdin=json.dumps(
                {"ARCH-A": "The file format is unchanged.", "F-A": "Readers still find services by location."}
            ),
        )
        self.cli("finish", "T-A")
        self.put("deliverables/guide.md", "Directory v2")
        self.cli("finish", "T-A", ok=False)

    def test_updated_description_counts_but_linked_feature_still_needs_reason(self):
        self.docs()
        self.change("knowledge/ARCH-A.md", summary="Directory entry format and lookup behavior.")
        self.cli("reconcile", "T-A", stdin='{"F-A":"The lookup contract still applies."}')
        self.cli("finish", "T-A")

    def test_removing_links_cannot_hide_affected_documents(self):
        self.docs()
        self.change("knowledge/ARCH-A.md", implements=[])
        self.assertIn("F-A", self.cli("finish", "T-A", ok=False))

    def amend(self, *args, text="Filter by region.", ok=True):
        return self.cli("amend", "T-A", "T-C", "--reason", "Customer correction", *args, stdin=text, ok=ok)

    def next_task(self, key, lines):
        self.record("F-" + key, type="feature", status="active")
        self.task("T-" + key, "Find regional services", lines)

    def test_amend_preserves_old_lines_and_review(self):
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.next_task("C", [2])
        self.assertIn("line 1", self.amend(ok=False))
        self.cli("start", "T-A")
        self.next_task("C", [1, 2])
        self.amend()
        self.cli("finish", "T-A", ok=False)
        self.cli("start", "T-C", ok=False)
        packet = json.loads(self.cli("review", "plan", "T-C"))
        self.assertEqual(packet["request"], ["Find a service.", "Filter by region."])
        self.assertIn("Customer correction", str(packet["amendments"]))

    def test_correction_retains_non_superseded_duties_and_history(self):
        self.task("T-A", "Find", [1, 2])
        self.cli("plan", "feature", "T-A", "--review", stdin="Search by city.\nExclude private notes.")
        self.next_task("C", [1, 2])
        self.amend("--supersede", "3", ok=False)
        self.amend("--supersede", "1")
        self.next_task("D", [1, 2, 3])
        self.cli("amend", "T-C", "T-D", "--reason", "Keep order", stdin="Sort by title.")
        packet = json.loads(self.cli("review", "plan", "T-D"))
        self.assertEqual(packet["request"], ["Exclude private notes.", "Filter by region.", "Sort by title."])
        self.assertIn("Search by city.", str(packet["amendments"]))
        self.assertEqual(len(packet["amendments"]), 2)

    def test_amend_cannot_silently_drop_risk(self):
        test_v160.Gates.controls(self, "exclusion")
        self.focus("--also", "privacy")
        self.next_task("C", [1, 2])
        self.assertIn("exclusion", self.amend(ok=False))

    def test_unrelated_task_notes_do_not_resolve_rejection(self):
        self.result()
        self.decide("result", who="Bob", approve=False)
        self.change("knowledge/T-A.md", progress="Waiting for another opinion.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Charlie", ok=False)

    def test_noop_amendment_does_not_clear_rejection(self):
        self.focus("--review")
        self.decide("plan", approve=False)
        self.next_task("C", [1])
        self.amend("--supersede", "1", text="Find a service.", ok=False)

    def test_amend_preserves_uncollected_changes(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Local edit")
        self.next_task("C", [1, 2])
        self.amend(ok=False)
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Local edit")
        self.cli("finish", "T-A")

    def test_aliases_are_not_independent_checks(self):
        spec = dict(command=[sys.executable, "-c", "assert True"], covers=["deliverables/**"])
        self.change(
            "chimera.yml",
            coverage={"code_requires_command_check": True},
            checks={"no-placeholders": spec, "second": spec, "links-resolve": spec},
            always=[],
        )
        self.change(
            "knowledge/T-B.md",
            acceptance=[
                dict(id="AC-1", method="automated", check="second", expect="Book", source=["F-B"], lines=[2])
            ],
        )
        self.assertIn("independent check", self.plan(ok=False))

    def test_reasons_bound_to_affected_documents(self):
        self.docs()
        self.cli("reconcile", "T-A", stdin='{"ARCH-A":"Still a list", "F-A":"Same lookup"}')
        self.cli("finish", "T-A")
        self.change("knowledge/ARCH-A.md", summary="Entirely different format.")
        self.cli("finish", "T-A", ok=False)

    def test_direct_path_cannot_skip_documentation(self):
        self.components()
        self.put("deliverables/guide.md", "New guide")
        self.assertIn("ARCH-A", self.cli("finish", ok=False))

    def test_preparing_engineer_brief_does_not_claim_dispatch(self):
        self.focus()
        self.cli("start", "T-A")
        out = self.cli("brief", "T-A", "--role", "engineer")
        self.assertIn("prepared a brief for Engineer T-A", out)
        self.assertNotIn("dispatching Engineer", out)

    def test_corrected_result_does_not_report_old_failure_as_current(self):
        self.result()
        self.decide("result", who="Bob", approve=False)
        self.put("deliverables/guide.md", "Find by region.")
        out = self.cli("finish", "T-A", ok=False)
        self.assertNotIn("Fixture finding", out)
        packet = self.inspect("result")
        self.assertIsNone(packet["rejection"])
        self.assertIn("Fixture finding", str(packet["previous_rejection"]))

    def test_scope_and_text_preserved_on_failed_amendment(self):
        self.focus()
        self.next_task("C", [1])
        self.amend(ok=False)
        self.cli("start", "T-A")
        self.assertFalse((self.root / ".chimera/local/work/T-C/plan.json").exists())

    def test_software_witness_follows_recorded_route_on_recheck(self):
        self.result(True)
        self.witness()
        self.decide("result", who="Bob")
        self.cli("finish", "T-A")
        proof = json.loads((self.root / ".chimera/local/work/T-A/review-result.json").read_text())
        self.assertEqual(proof["witness"]["by"], proof["by"])
        self.assertEqual(proof["witness"]["revision"], proof["revision"])
        self.assertEqual(proof["witness"]["report"]["state"], "passing")

    def test_repair_rejected_acceptance_test_preserves_request(self):
        self.put("tests/acceptance/test_scope.py", "assert True")
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find it.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Bob", approve=False)
        (self.root / "deliverables/guide.md").unlink()
        self.next_task("C", [1])
        self.amend(text="", ok=False)
        self.put(
            "tests/acceptance/test_scope.py",
            "from pathlib import Path\nassert 'Find' in Path('deliverables/guide.md').read_text()",
        )
        self.amend(text="")
        info = json.loads(self.cli("review", "plan", "T-C"))
        self.assertEqual(info["request"], ["Find a service."])
        self.assertIn("Fixture finding", str(info["amendments"]))
        self.cli("start", "T-C", ok=False)

    def test_verifier_brief_distinguishes_review_from_observation(self):
        self.focus("--review")
        out = self.cli("brief", "T-A", "--role", "verifier")
        self.assertIn("manual observations only", out)
        self.assertIn("review plan T-A", out)
        self.assertIn("review result T-A", out)
