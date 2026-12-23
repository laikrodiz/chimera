"""Incremental amendments from the installed CLI. Reviewers and observations are fixtures."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_v240
from helpers import PACKAGE
from chimera_engine import cli, install, local_work
from chimera_engine.records import Project, digest


class Amendments(unittest.TestCase):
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

    def folder(self, tid):
        return self.root / ".chimera/local/work" / tid

    def saved(self, tid, name="plan"):
        return json.loads((self.folder(tid) / (name + ".json")).read_text())

    def snapshot(self):
        return {
            p.relative_to(self.root): p.read_bytes()
            for p in self.root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }

    def split(self, *, start=True):
        self.change("knowledge/T-B.md", owns=["deliverables/book.md"], depends_on=[])
        self.plan()
        self.decide("plan")
        if start:
            self.cli("start", "T-A", "T-B")

    def amend(self, *args, line=2, request="Book by phone without exposing notes.", tasks=None, ok=True):
        if tasks is None:
            tasks = [dict(id="T-B", outcome="Book by phone", expect="Book by phone privately")]
        flags = ("--supersede", str(line)) if line else ()
        return self.cli(
            "amend",
            "T-A",
            "--submit",
            "--reason",
            "Changed contact method",
            *flags,
            *args,
            stdin=json.dumps(dict(request=request, tasks=tasks)),
            ok=ok,
        )

    def test_preview_is_read_only_and_an_independent_worker_survives(self):
        self.split()
        copies = json.loads(self.cli("wave", "T-A", "T-B"))
        for key, name in [("T-A", "guide"), ("T-B", "book")]:
            self.put(copies[key]["root"] + "/deliverables/" + name + ".md", "Working draft.")
        original = self.snapshot()
        out = self.amend("--dry-run")
        self.assertIn("Keep: T-A", out)
        self.assertIn("Revise: T-B", out)
        self.assertEqual(self.snapshot(), original)
        self.amend()
        self.assertTrue((self.folder("T-A") / "wave.json").exists())
        self.assertFalse((self.folder("T-B") / "wave.json").exists())
        self.assertTrue(
            any(f.read_text() == "Working draft." for f in (self.root / ".chimera/local").rglob("book.md"))
        )
        self.assertIn("review plan", self.cli("collect", "T-A", ok=False))
        self.decide("plan", "Verifier New")
        self.cli("collect", "T-B", ok=False)
        self.assertIn("VERIFIED", self.cli("collect", "T-A"))
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Working draft.")
        self.assertFalse((self.root / "deliverables/book.md").exists())

    def test_verified_sibling_keeps_proof_but_request_requires_both_reviews_again(self):
        self.split()
        self.put("deliverables/guide.md", "Find a service.")
        self.put("deliverables/book.md", "Book an appointment.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.decide("result", "Verifier Bob")
        self.cli("finish", "T-A", "T-B")
        a = (self.folder("T-A") / "finish.json").read_bytes()
        first = self.saved("T-A", "review-plan")
        old_start = self.saved("T-B", "start")
        self.amend()
        self.assertEqual(a, (self.folder("T-A") / "finish.json").read_bytes())
        self.assertEqual(self.saved("T-B", "start")["files"], old_start["files"])
        self.assertEqual((self.root / "deliverables/book.md").read_text(), "Book an appointment.")
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")
        self.assertEqual(Project(self.root).task("T-B").status, "active")
        self.assertEqual(Project(self.root).task("T-B").meta["acceptance"][0]["expect"], "Book by phone privately")
        self.assertFalse((self.folder("T-A") / "request.json").exists())
        self.assertFalse((self.folder("T-A") / "review-result.json").exists())
        self.assertFalse((self.folder("T-B") / "finish.json").exists())
        self.assertIn("review plan", self.cli("status", "T-A", "--handoff"))
        packet = self.inspect("plan")
        self.assertNotEqual(first["revision"], packet["revision"])
        self.assertIn("Book an appointment", str(packet["amendments"]))
        self.assertIn("review plan", self.cli("finish", "T-B", ok=False))
        self.decide("plan", "Verifier New")
        self.cli("review", "result", "T-A", ok=False)
        self.put("deliverables/book.md", "Book by phone privately.")
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-B"))
        self.cli("review", "result", "T-A", ok=False)
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.decide("result", "Verifier Later")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_transitive_dependents_reopen_and_other_lines_do_not_move(self):
        self.record("F-C", type="feature", status="active")
        self.task("T-C", "Receive reminder", [3], depends_on=["T-B"])
        self.change("knowledge/T-B.md", owns=["deliverables/book.md"])
        self.change("knowledge/T-C.md", owns=["deliverables/reminder.md"])
        self.cli(
            "plan",
            "product",
            "T-A",
            "T-B",
            "T-C",
            "--integration",
            "links-resolve",
            stdin=self.request + "\nReceive a reminder.",
        )
        self.decide("plan")
        for key, name in zip(["T-A", "T-B", "T-C"], ["guide", "book", "reminder"]):
            self.cli("start", key)
            self.put("deliverables/" + name + ".md", "Draft")
            self.cli("finish", key)
        out = self.amend(line=1, request="Find by location.", tasks=[dict(id="T-A", outcome="Find by location")])
        self.assertIn("Recheck: T-B T-C", out)
        self.assertEqual(
            self.saved("T-C")["request"], ["Find by location.", self.request.splitlines()[1], "Receive a reminder."]
        )
        for task in ("T-A", "T-B", "T-C"):
            self.assertEqual(Project(self.root).task(task).status, "active")
            self.assertFalse((self.folder(task) / "finish.json").exists())
        self.decide("plan")
        self.cli("finish", "T-C", ok=False)
        self.assertIn("review result", self.cli("finish", "T-C", "T-B", "T-A", ok=False))

    def test_changed_line_requires_an_updated_contract_for_each_owner(self):
        self.split()
        before = self.snapshot()
        for bad in (
            [dict(id="T-A", outcome="Unrelated")],
            [dict(id="T-B", title="Rename")],
            [dict(id="T-B", status="accepted")],
            [dict(id="T-B", owns=["**"])],
            [dict(id="T-X", outcome="Not a member")],
            [dict(id="T-B", check="not-defined")],
            [dict(id="T-B", outcome="Update")] * 2,
        ):
            self.amend(tasks=bad, ok=False)
        self.amend(request=self.request.splitlines()[1], ok=False)
        self.amend("--supersede", "2", ok=False)
        self.amend(line=9, ok=False)
        self.assertEqual(self.snapshot(), before)

    def test_unstarted_member_cannot_absorb_an_early_edit(self):
        self.split(start=False)
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Authorized")
        self.put("deliverables/book.md", "Premature")
        self.amend(ok=False)
        (self.root / "deliverables/book.md").unlink()
        self.amend()
        self.cli("start", "T-B", ok=False)
        self.decide("plan")
        self.cli("start", "T-B")
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Authorized")

    def test_authorized_changes_survive_but_edits_while_waiting_for_review_block_approval(self):
        self.split()
        self.put("deliverables/book.md", "In progress.")
        self.amend()
        info = self.inspect("plan")
        self.put("deliverables/book.md", "Started early.")
        self.decide("plan", info=info, ok=False)
        self.cli("check", "T-B", ok=False)
        self.put("deliverables/book.md", "In progress.")
        self.decide("plan", info=info)
        self.cli("check", "T-B")

    def test_new_independent_outcome_can_join_without_replacing_existing_work(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Keep this.")
        self.cli("finish", "T-A")
        out = self.amend(
            "--integration",
            "links-resolve",
            line=None,
            request="Print a map.",
            tasks=[
                dict(
                    outcome="Print a map",
                    source=["F-B"],
                    owns=["deliverables/map.md"],
                    lines=[2],
                    check="no-placeholders",
                )
            ],
        )
        self.assertIn("TASK-001", out)
        self.assertEqual(self.saved("T-A")["routes"][0], "product")
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")
        self.assertIn("review plan", self.cli("start", "TASK-001", ok=False))
        self.decide("plan")
        self.cli("start", "TASK-001")

    def test_changed_files_need_documentation_even_across_amendments(self):
        self.record("C-ONE", type="component", status="active", paths=["deliverables/guide.md"])
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "First draft.")
        self.amend(line=1, request="Lookup by word.", tasks=[dict(id="T-A", outcome="Search by word")])
        self.assertIn("C-ONE", self.cli("finish", "T-A", ok=False))
        self.change("knowledge/C-ONE.md", summary="Lookup accepts a word")
        self.cli("finish", "T-A")
        self.amend(line=1, request="Lookup by address.", tasks=[dict(id="T-A", outcome="Search by address")])
        self.assertEqual(len(self.saved("T-A")["amendments"]), 2)
        self.assertIn("Lookup accepts a word", str(self.saved("T-A")["documents"]))
        self.assertIn("C-ONE", self.cli("finish", "T-A", ok=False))
        self.assertIn("Lookup by word.", str(self.saved("T-A")["amendments"]))

    def test_rejection_and_risk_survive_amendments(self):
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    lines=[1],
                    source=["F-A"],
                    expect="Find a service",
                    proves=["exclusion"],
                    check="no-placeholders",
                )
            ],
        )
        self.focus("--also", "privacy")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", "Verifier Bob", approve=False)
        self.amend(line=1, request="Find by city.", tasks=[dict(id="T-A", outcome="Search by city")])
        packet = self.inspect("plan")
        self.assertIn("privacy", packet["routes"])
        self.assertIn("Fixture finding", str(packet["amendments"]))
        self.decide("plan", "Verifier Carol", approve=False)
        self.cli("finish", "T-A", ok=False)
        self.decide("plan", "Verifier Dave", ok=False)

    def test_prior_changes_cannot_silently_replace_locked_inputs(self):
        self.put("tests/acceptance/test.py", "assert True")
        self.split()
        for name, value in [("tests/acceptance/test.py", "assert False"), ("knowledge/T-A.md", "invalid")]:
            path = self.root / name
            old = path.read_bytes()
            path.write_text(value)
            self.amend(ok=False)
            path.write_bytes(old)
        self.change("knowledge/T-A.md", outcome="Undeclared requirement")
        self.amend(ok=False)

    def test_failed_publication_restores_previous_plan_evidence_and_records(self):
        self.split()
        self.put("deliverables/book.md", "Draft")
        before = self.snapshot()
        original = local_work.save

        def fail_second(p, data, **kwargs):
            if p.name == "plan.json" and p.parent.name == "T-B":
                raise OSError("fixture: disk full")
            return original(p, data, **kwargs)

        args = ["--root", str(self.root), "amend", "T-A", "--submit", "--supersede", "2", "--reason", "correction"]
        data = dict(request="Book by region.", tasks=[dict(id="T-B", outcome="Book by region")])
        with (
            patch.object(local_work, "save", side_effect=fail_second),
            patch.object(sys, "stdin", io.StringIO(json.dumps(data))),
            contextlib.redirect_stderr(io.StringIO()),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(args), 2)
        self.assertEqual(self.snapshot(), before)

    def test_explicit_revised_test_reopens_all_tasks_and_requires_review(self):
        self.put("tests/acceptance/script.py", "assert True")
        self.change("chimera.yml", independent_review="off")
        self.change("knowledge/T-B.md", owns=["deliverables/book.md"], depends_on=[])
        self.plan()
        self.cli("start", "T-A", "T-B")
        self.put("tests/acceptance/script.py", "assert 3 > 2")
        before = self.snapshot()
        self.amend("--revise-test", "tests/acceptance/wrong.py", ok=False)
        self.assertEqual(self.snapshot(), before)
        out = self.amend("--revise-test", "tests/acceptance/script.py")
        self.assertIn("Recheck: T-A", out)
        self.assertIn("review plan T-A", out)
        self.assertIn("tests/acceptance/script.py", str(self.inspect("plan")["amendments"]))
        self.put("tests/acceptance/script.py", "assert 5 > 4")
        self.cli("review", "plan", "T-A", ok=False)

    def test_replacements_cannot_mask_unrelated_lines_or_proof(self):
        self.focus()
        self.amend(line=1, request="Lookup a contact.", tasks=[dict(id="T-A", mode="rigorous")], ok=False)
        self.amend(line=1, request="Lookup a contact.", tasks=[dict(id="T-A", expect="Lookup", lines=[])], ok=False)
        self.amend(
            line=1, request="Lookup a contact.", tasks=[dict(id="T-A", outcome="Search", check=[])], ok=False
        )
        self.amend(
            line=1, request="Lookup a contact.", tasks=[dict(id="T-A", outcome="Search", source="F-A")], ok=False
        )
        self.amend(
            line=1,
            request="Lookup a contact.",
            tasks=[dict(id="T-A", outcome="Search", skills="build/migrate")],
            ok=False,
        )
        self.assertEqual(self.saved("T-A")["request"], ["Find a service."])

    def test_shared_resource_requires_new_manual_evidence_only_when_affected(self):
        self.change(
            "knowledge/T-A.md",
            chimera_resources=["directory"],
            acceptance=[
                dict(id="AC-1", method="manual", role="product-owner", source=["F-A"], expect="Readable", lines=[1])
            ],
        )
        self.split()
        self.cli("observe", "T-A", "AC-1", "pass", "Fixture trial", "--by", "Taylor")
        self.cli("finish", "T-A")
        observation = self.folder("T-A") / "observations" / "AC-1.json"
        original = observation.read_bytes()
        self.amend()
        self.assertEqual(original, observation.read_bytes())
        self.decide("plan", "Verifier next")
        out = self.amend(
            request="Book through the same directory without notes.",
            tasks=[
                dict(
                    id="T-B", outcome="Book in directory", expect="Book privately", chimera_resources=["directory"]
                )
            ],
        )
        self.assertIn("Recheck: T-A", out)
        self.assertFalse(observation.exists())
        self.cli("observe", "T-A", "AC-1", "pass", "Too soon", "--by", "Taylor", ok=False)
        self.decide("plan", "Verifier latest")
        self.assertIn("observation required", self.cli("finish", "T-A", ok=False))

    def test_changed_task_cannot_drop_a_local_exclusion_or_expose_detail(self):
        self.record(
            "P-SECRET",
            type="policy",
            status="active",
            source="Owner",
            authority="Owner",
            chimera_resources=["directory"],
            risks=["privacy"],
        )
        self.change(
            "knowledge/T-A.md",
            chimera_resources=["directory"],
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    check="no-placeholders",
                    source=["F-A"],
                    expect="No private notes",
                    lines=[1],
                    proves=["exclusion"],
                )
            ],
        )
        self.focus()
        self.amend(line=1, request="Lookup.", tasks=[dict(id="T-A", expect="Everything", proves=[])], ok=False)
        self.amend(
            line=1,
            request="Lookup.",
            tasks=[dict(id="T-A", expect="Everything", chimera_resources=["other"])],
            ok=False,
        )
        self.assertIn("privacy", self.saved("T-A")["routes"])

    def test_amend_preserves_comments_body_and_metadata_and_reports_impact_on_handoff(self):
        p = self.root / "knowledge/T-A.md"
        p.write_text(
            p.read_text().replace("owner: lead", "owner: lead  # team note")
            + "\n## Background\n\nSource from the product owner.\n"
        )
        self.focus()
        self.amend(line=1, request="Lookup by word.", tasks=[dict(id="T-A", outcome="Search by word")])
        self.assertIn("# team note", p.read_text())
        self.assertIn("Source from the product owner.", p.read_text())
        self.assertIn("Changed contact method", self.cli("status", "T-A", "--handoff"))

    def test_explicit_and_implicit_product_route_have_the_same_impact(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Guide.")
        self.cli("finish", "T-A")
        old = self.saved("T-A", "finish")
        self.amend(
            "--also",
            "product",
            "--integration",
            "links-resolve",
            "--review",
            line=None,
            request="Fetch a receipt.",
            tasks=[
                dict(
                    outcome="Get a receipt.",
                    lines=[2],
                    source=["F-B"],
                    owns=["deliverables/file.md"],
                    check="no-placeholders",
                )
            ],
        )
        self.assertEqual(self.saved("T-A", "finish"), old)
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")

    def test_unknown_stale_inputs_and_their_dependents_are_not_listed_as_kept(self):
        self.split()
        self.put("deliverables/guide.md", "Guide.")
        self.cli("finish", "T-A")
        self.put("deliverables/guide.md", "Changed after verification.")
        out = self.amend("--dry-run")
        self.assertIn("Recheck: T-A", out)
        self.assertNotIn("Keep: T-A", out)

    def test_premature_edit_cannot_be_laundered_with_another_correction(self):
        self.split()
        self.amend()
        self.put("deliverables/book.md", "Before approval.")
        self.amend(line=1, request="Lookup a contact.", tasks=[dict(id="T-A", outcome="Search")], ok=False)
        self.assertEqual(len(self.saved("T-A")["amendments"]), 1)

    def test_affected_criteria_are_individually_scoped_and_original_text_remains(self):
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    check="no-placeholders",
                    source=["F-A"],
                    expect="Use title",
                    lines=[1],
                ),
                dict(
                    id="AC-2",
                    method="automated",
                    check="links-resolve",
                    source=["F-A"],
                    expect="Keep references intact",
                    lines=[2],
                ),
            ],
        )
        self.cli("plan", "feature", "T-A", stdin="Use title.\nKeep references intact.")
        self.cli("start", "T-A")
        self.amend(
            line=1,
            request="Use organization name.",
            tasks=[dict(id="T-A", acceptance=[dict(id="AC-1", expect="Use organization name")])],
        )
        self.assertEqual(Project(self.root).task("T-A").meta["acceptance"][1]["expect"], "Keep references intact")
        self.assertIn("Use title.", str(self.saved("T-A")["amendments"]))

    def test_duplicate_invalid_submission_never_uses_an_old_approval(self):
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        previous = self.saved("T-A", "review-plan")
        self.amend(line=1, request="Find by road.", tasks=[dict(id="T-A", outcome="Find by road")])
        local_work.save(self.folder("T-A") / "review-plan.json", previous)
        self.assertIn("review plan", self.cli("start", "T-A", ok=False))
        self.assertIn("review plan", self.cli("check", "T-A", ok=False))

    def test_hidden_alias_and_duplicate_yamls_fail_before_writing(self):
        self.focus()
        original = self.snapshot()
        for header in [
            "request: Sort #14 now",
            "request: >\n  Sort.\n  Keep favorites.",
            "request: Sort.\nrequest: Search.",
        ]:
            self.cli(
                "amend",
                "T-A",
                "--submit",
                "--reason",
                "Change",
                "--supersede",
                "1",
                stdin=header + "\ntasks: [{id: T-A, outcome: Sort}]\n",
                ok=False,
            )
        self.assertEqual(original, self.snapshot())

    def test_unrelated_task_link_and_revised_shared_contract_force_recheck(self):
        self.change("knowledge/T-B.md", related_to=["T-A"])
        self.split()
        self.assertIn("Recheck: T-A", self.amend("--dry-run"))

    def test_shared_owners_are_rechecked_and_the_original_edit_is_not_rebased(self):
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        self.cli("finish", "T-A")
        out = self.amend()
        self.assertIn("Recheck: T-A", out)
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Find a service.")
        self.decide("plan")
        self.cli("finish", "T-A")
        self.cli("start", "T-B")

    def test_scoped_business_rule_rechecks_the_right_consumer(self):
        self.split()
        self.put("deliverables/guide.md", "Independent work")
        self.cli("finish", "T-A")
        self.record(
            "D-NEW",
            type="decision",
            status="accepted",
            recorded_at="2026-01-03",
            source="Customer",
            authority="Owner",
            paths=["deliverables/guide.md"],
        )
        out = self.amend()
        self.assertIn("Recheck: T-A", out)
        self.assertIn("D-NEW", out)
        self.assertIn("T-A", str(self.inspect("plan")["amendments"][-1]["governing"]))
        self.decide("plan", "Verifier next")
        self.cli("finish", "T-A")

    def test_superseding_business_requirement_keeps_history_and_deliverables(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Local draft.")
        original = (self.root / "knowledge/F-A.md").read_bytes()
        self.record("F-NOW", type="feature", status="active", supersedes=["F-A"])
        out = self.amend(line=1, request="Lookup a contact.", tasks=[dict(id="T-A", outcome="Search")])
        self.assertIn("review plan", out)
        self.assertIn("F-NOW", out)
        self.assertEqual((self.root / "knowledge/F-A.md").read_bytes(), original)
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Local draft.")
        self.decide("plan")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))

    def test_no_silent_rewrite_of_a_frozen_source_or_its_task(self):
        self.focus()
        self.cli("start", "T-A")
        self.change("knowledge/F-A.md", summary="A modified definition")
        self.amend(line=1, request="Search by name.", tasks=[dict(id="T-A", outcome="Search")], ok=False)
        self.assertNotIn("amendments", self.saved("T-A"))

    def test_replacing_a_rule_cannot_weaken_a_task_or_silently_drop_prior_controls(self):
        self.record(
            "R-OLD",
            type="rule",
            status="active",
            source="Owner",
            authority="Owner",
            paths=["deliverables/guide.md"],
            risks=["privacy"],
        )
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    check="no-placeholders",
                    source=["F-A"],
                    expect="No private notes",
                    lines=[1],
                    proves=["exclusion"],
                )
            ],
        )
        self.focus()
        self.decide("plan")
        self.cli("start", "T-A")
        self.record(
            "R-NEW",
            type="rule",
            status="active",
            source="Owner",
            authority="Owner",
            paths=["deliverables/guide.md"],
            supersedes=["R-OLD"],
        )
        self.amend(line=1, request="Find by name.", tasks=[dict(id="T-A", expect="Find with names privately")])
        self.assertIn("privacy", self.saved("T-A")["task_risks"]["T-A"])
        self.assertIn("exclusion", self.inspect("plan")["required"])

    def test_active_amendment_never_retrofits_regression_proof(self):
        self.software()
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=0\n")
        self.amend(
            "--also",
            "bug",
            line=1,
            request="Make this a repair.",
            tasks=[dict(id="T-A", expect="Repair", proves=["reproduction", "cause", "regression"])],
            ok=False,
        )
        self.assertNotIn("amendments", self.saved("T-A"))

    def test_invalid_check_on_an_added_task_cannot_change_existing_work(self):
        self.focus()
        self.cli("start", "T-A")
        self.amend(
            line=1,
            request="Add input.",
            tasks=[
                dict(id="T-A", outcome="Find a new service", expect="New"),
                dict(outcome="Extra", lines=[1], source=["F-B"], check=[], owns=["extra.md"]),
            ],
            ok=False,
        )
        self.assertNotIn("amendments", self.saved("T-A"))

    def test_existing_evidence_and_unreplaced_obligations_cannot_be_weakened(self):
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(
                    id="AC-1",
                    method="manual",
                    role="product-owner",
                    source=["F-A"],
                    expect="Use title",
                    lines=[1],
                    evidence=["sample.txt"],
                ),
                dict(
                    id="AC-2",
                    method="automated",
                    check="links-resolve",
                    source=["F-A"],
                    expect="Keep references intact",
                    lines=[2],
                ),
            ],
        )
        self.cli("plan", "feature", "T-A", stdin="Use title.\nKeep references intact.")
        for changes in [
            [dict(id="AC-1", expect="Company", evidence=[])],
            [dict(id="AC-1", expect="Company"), dict(id="AC-2", expect="No references", check="no-placeholders")],
        ]:
            self.amend(
                line=1, request="Use organization name.", tasks=[dict(id="T-A", acceptance=changes)], ok=False
            )
        self.assertNotIn("amendments", self.saved("T-A"))

    def test_malformed_edits_are_rejected_without_changing_proof(self):
        self.focus()
        self.cli("start", "T-A")
        original = self.snapshot()
        for extras in (
            dict(evidence=True),
            dict(covers=7),
            dict(acceptance=[]),
            dict(acceptance=[{}]),
            dict(acceptance=[dict(id="AC-1", method="manual")]),
        ):
            self.amend(line=1, request="Locate.", tasks=[dict(id="T-A", outcome="Locate", **extras)], ok=False)
        self.assertEqual(self.snapshot(), original)

    def test_changed_critical_source_must_still_be_tested(self):
        self.record("R-KEY", type="rule", status="active", critical=True, source="Owner", authority="Owner")
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    check="no-placeholders",
                    source=["F-A", "R-KEY"],
                    expect="Keep order",
                    lines=[1],
                    sensitivity="links-resolve",
                )
            ],
        )
        self.focus()
        self.amend(line=1, request="Sort.", tasks=[dict(id="T-A", expect="Sort", source=["F-A"])], ok=False)

    def test_existing_task_requires_new_manual_proof_for_a_changed_criterion(self):
        self.change(
            "knowledge/T-A.md",
            acceptance=[
                dict(id="AC-1", method="manual", role="product-owner", source=["F-A"], expect="Readable", lines=[1])
            ],
        )
        self.focus()
        self.cli("start", "T-A")
        self.cli("observe", "T-A", "AC-1", "pass", "Fixture trial", "--by", "Taylor")
        self.cli("finish", "T-A")
        self.amend(line=1, request="Wider lettering.", tasks=[dict(id="T-A", expect="Larger lettering")])
        self.assertIn("observation required", self.cli("finish", "T-A", ok=False))
        self.cli("observe", "T-A", "AC-1", "pass", "New fixture trial", "--by", "Taylor")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_repeated_amendments_keep_policy_and_line_numbers(self):
        self.split()
        out = self.amend(
            "--supersede",
            "1",
            request="Call us.\nUse postcode.\nRetain duplicates.",
            tasks=[dict(id="T-A", outcome="Filter by postcode", lines=[1, 3]), dict(id="T-B", outcome="Call us")],
        )
        self.assertIn("review plan", out)
        self.assertEqual(self.saved("T-A")["request"], ["Use postcode.", "Call us.", "Retain duplicates."])
        self.assertEqual(self.saved("T-B")["amendments"][-1]["superseded"], [2, 1])
        self.decide("plan", "Verifier next")
        self.amend(
            line=3, request="Show unique results.", tasks=[dict(id="T-A", outcome="Filter unique by postcode")]
        )
        self.assertEqual(self.saved("T-A")["request"], ["Use postcode.", "Call us.", "Show unique results."])

    def test_editing_one_of_several_criteria_on_a_line_preserves_the_rest(self):
        first = dict(
            id="AC-1",
            source=["F-A"],
            lines=[1],
            method="automated",
            check="no-placeholders",
            expect="Sort appointments by day.",
        )
        second = dict(first, id="AC-2", check="links-resolve", expect="Keep appointment links.")
        self.change("knowledge/T-A.md", acceptance=[first, second])
        self.cli("plan", "feature", "T-A", stdin="Sort by day. Keep appointment links.")
        self.cli("start", "T-A")
        self.amend(
            line=1,
            request="Sort by doctor. Keep appointment links.",
            tasks=[dict(id="T-A", acceptance=[dict(id="AC-1", expect="Sort appointments by doctor.")])],
        )
        self.assertEqual(Project(self.root).task("T-A").meta["acceptance"][1], second)

    def test_no_integration_while_approval_is_pending(self):
        self.split()
        self.amend()
        with tempfile.TemporaryDirectory(dir=self.root.parent) as temp:
            self.put(temp + "/deliverables/book.md", "Imported too soon.")
            output = self.cli("integrate", temp, "--task", "T-B", ok=False)
        self.assertIn("review plan", output)
        self.assertFalse((self.root / "deliverables/book.md").exists())

    def test_correction_does_not_hide_loss_of_component_coverage(self):
        self.change("knowledge/T-A.md", owns=["deliverables/guide.md", "deliverables/alt.md"])
        self.record(
            "C-ONE", type="component", status="active", paths=["deliverables/guide.md", "deliverables/alt.md"]
        )
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "First draft.")
        self.change("knowledge/C-ONE.md", paths=["deliverables/alt.md"])
        self.amend(line=1, request="Use contact name.", tasks=[dict(id="T-A", outcome="Search by contact")])
        self.assertIn("restore component path", self.cli("finish", "T-A", ok=False))

    def test_two_draft_changes_must_not_cover_a_new_line_by_dropping_an_old_source(self):
        self.focus()
        self.cli("start", "T-A")
        self.amend(
            line=None,
            request="Add a filter.",
            tasks=[dict(id="T-A", lines=[1, 2], expect="Filter it", source=["F-B"])],
            ok=False,
        )

    def upgraded_task(self):
        # Create a matching prior manifest, then exercise the actual upgrade journal.
        engine = self.root / install.INIT
        engine.write_text(engine.read_text().replace(f'VERSION = "{install.VERSION}"', 'VERSION = "2.5.0"'))
        path = self.root / install.MANIFEST
        meta = install.metadata(path)
        meta["version"] = "2.5.0"
        meta["files"][install.INIT] = digest(engine.read_bytes())
        path.write_text(json.dumps(meta))
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Earlier draft.")
        self.cli("finish", "T-A")
        old = self.saved("T-A", "start")
        tool = self.tool
        self.tool = PACKAGE / "tools/chimera.py"
        self.cli("init", "--upgrade")
        self.tool = tool
        return old

    def test_amend_after_a_managed_upgrade_preserves_the_original_file_snapshot(self):
        old = self.upgraded_task()
        self.amend(line=1, request="Search by location.", tasks=[dict(id="T-A", outcome="Find by location")])
        self.assertEqual(self.saved("T-A", "start")["files"], old["files"])
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Earlier draft.")
        self.put("deliverables/guide.md", "Find by location.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_authorized_upgrade_does_not_cover_a_later_manual_checker_change(self):
        self.upgraded_task()
        path = self.root / ".chimera/chimera_engine/builtin.py"
        path.write_text(path.read_text() + "\n# unmanaged edit\n")
        original = self.snapshot()
        self.amend(
            line=1, request="Search by location.", tasks=[dict(id="T-A", outcome="Find by location")], ok=False
        )
        self.assertEqual(self.snapshot(), original)

    def test_lost_upgrade_history_cannot_refresh_an_earlier_checker(self):
        self.upgraded_task()
        (self.root / ".chimera/local/upgrade.previous.zip").unlink()
        self.amend(
            line=1, request="Search by location.", tasks=[dict(id="T-A", outcome="Find by location")], ok=False
        )
