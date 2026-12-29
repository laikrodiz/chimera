"""Review convergence for 2.18. Reviewer names and findings are synthetic fixtures."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v160  # noqa: E402

DISPATCH = "fresh Verifier"


class ReviewConvergence(unittest.TestCase):
    base = test_v160.Gates
    setUp = base.setUp
    cli = base.cli
    record = base.record
    task = base.task
    plan = base.plan
    change = base.change
    put = base.put
    inspect = base.inspect
    decide = base.decide
    focus = base.focus

    def submit(self, outcome=None, *flags):
        if outcome:
            self.change("knowledge/T-A.md", outcome=outcome)
        return self.focus("--review", *flags)

    def send(self, notes, *, stage="plan", who="Verifier Alice", approve=False, ok=True):
        rev = self.inspect(stage)["revision"]
        return self.cli("review", stage, "T-A", "--by", who, "--revision", rev,
                        "--approve" if approve else "--reject", stdin=json.dumps(notes), ok=ok)

    def saved(self, name):
        return json.loads((self.root / ".chimera/local/work/T-A" / name).read_text())

    def build(self):
        self.submit()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        return self.cli("finish", "T-A", ok=False)

    # Plan dispatch

    def test_first_plan_asks_for_a_verifier(self):
        self.assertIn(DISPATCH, self.submit())

    def test_unchanged_approved_plan_points_to_start(self):
        self.submit()
        self.decide("plan")
        before = self.saved("review-plan.json")
        out = self.submit()
        self.assertNotIn(DISPATCH, out)
        self.assertIn("start T-A", out.splitlines()[-1])
        self.assertEqual(self.saved("review-plan.json"), before)
        self.cli("start", "T-A")

    def test_unchanged_approved_group_needs_no_new_verifier(self):
        self.plan()
        self.decide("plan")
        self.assertNotIn(DISPATCH, self.plan())
        self.cli("start", "T-A")

    def test_unchanged_rejected_plan_shows_the_finding(self):
        self.submit()
        self.send({"scope": "Opening hours are untested."})
        out = self.submit()
        self.assertNotIn(DISPATCH, out)
        self.assertIn("Opening hours are untested.", out)
        self.cli("start", "T-A", ok=False)

    def test_changed_plan_asks_again_after_either_decision(self):
        for approve in (True, False):
            with self.subTest(approve=approve):
                self.submit(f"Find a service, case {approve}")
                self.decide("plan", approve=approve)
                self.assertIn(DISPATCH, self.submit(f"Find a service by type, case {approve}"))
                self.cli("start", "T-A", ok=False)

    def test_return_to_an_older_rejected_plan_is_still_rejected(self):
        self.submit("Find by city")
        self.send({"scope": "City is ambiguous."})
        self.submit("Find by region")
        self.send({"scope": "Region is undefined."})
        out = self.submit("Find by city")
        self.assertNotIn(DISPATCH, out)
        self.assertIn("City is ambiguous.", out)
        self.assertIn("City is ambiguous.", self.cli("start", "T-A", ok=False))

    # Result review stays separate

    def test_plan_approval_never_hides_a_pending_result(self):
        out = self.build()
        self.assertIn("review result T-A", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertIn("review result T-A", self.cli("status", "T-A", "--handoff"))
        self.decide("result", who="Verifier Alice", ok=False)
        self.send({"scope": "The guide omits hours."}, stage="result", who="Verifier Bob")
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("The guide omits hours.", out)
        self.assertNotIn(DISPATCH, out)
        self.put("deliverables/guide.md", "Find a service and its hours.")
        self.assertIn("review result T-A", self.cli("finish", "T-A", ok=False))
        self.decide("result", who="Verifier Bob")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_any_plan_reviewer_is_excluded_from_the_result(self):
        self.submit()
        self.send({"scope": "Wrong hours."}, who="Verifier Iris")
        self.submit("Find a service with hours")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find opening hours.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Iris", ok=False)
        self.decide("result", who="Oak")

    def test_unassessed_only_is_not_a_finding(self):
        self.submit()
        self.send({"scope": "Unassessed: no files"}, ok=False)
        self.cli("start", "T-A", ok=False)

    # Complete sweep

    def test_packets_ask_for_every_gap(self):
        self.submit()
        packets = [self.inspect("plan")]
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        self.cli("finish", "T-A", ok=False)
        packets.append(self.inspect("result"))
        for packet in packets:
            with self.subTest(stage=packet["stage"]):
                text = packet["instructions"]
                self.assertRegex(text, r"(?i)\b(all|every)\b[^.]*\bgaps?\b")
                self.assertRegex(text, r"(?i)unassessed:")
                self.assertNotIn("a failing key", text)

    def test_plan_packet_asks_when_evidence_can_exist(self):
        self.submit()
        self.assertRegex(self.inspect("plan")["instructions"],
                         r"(?i)(evidence|proof)[^.]*\b(exists?|available|produced)\b")

    def test_unassessed_items_never_support_approval(self):
        self.submit()
        keys = self.inspect("plan")["required"]
        notes = {k: f"Checked {k}." for k in keys}
        for text in ("Unassessed: the source is unavailable.", " UNASSESSED: later"):
            self.send(dict(notes, scope=text), approve=True, ok=False)
        self.cli("start", "T-A", ok=False)
        # Ordinary use of the word is not a marker.
        self.send(dict(notes, scope="No item was left unassessed: all were read."), approve=True)

    def test_unassessed_items_need_a_reason_and_reach_the_next_review(self):
        self.submit()
        self.send({"T-A": "Hours are untested.", "scope": "Unassessed: "}, ok=False)
        self.assertFalse((self.root / ".chimera/local/work/T-A/review-plan.json").exists())
        self.send({"T-A": "Hours are untested.", "scope": "Unassessed: the check deletes files."})
        self.cli("start", "T-A", ok=False)
        self.submit("Find a service and its hours")
        self.assertIn("Unassessed: the check deletes files.", json.dumps(self.inspect("plan")))

    def test_partial_rejection_without_a_marker_still_blocks(self):
        self.submit()
        self.send({"scope": "Hours are untested."})
        saved = self.saved("review-plan.json")
        self.assertEqual((saved["approved"], saved["findings"]), (False, {"scope": "Hours are untested."}))
        self.cli("start", "T-A", ok=False)
        self.decide("plan", who="Verifier Bob", ok=False)

    # Repeated rejection

    def test_second_rejection_keeps_both_findings(self):
        self.submit("Find by city")
        first = self.send({"scope": "City is ambiguous."})
        self.submit("Find by region")
        second = self.send({"scope": "Region is undefined."})
        self.assertNotRegex(first, r"(?i)whole plan")
        self.assertRegex(second, r"(?i)whole plan")
        self.submit("Find by postcode")
        packet = json.dumps(self.inspect("plan"))
        for text in ("City is ambiguous.", "Region is undefined."):
            self.assertIn(text, packet)
        self.decide("plan")  # Same independent Verifier, new revision, no quota.
        self.cli("start", "T-A")

    def test_amendment_keeps_findings_from_earlier_replans(self):
        self.submit("Find by city")
        self.send({"scope": "City is ambiguous."})
        self.submit("Find by region")
        self.send({"scope": "Region is undefined."})
        self.cli("amend", "T-A", "--submit", "--supersede", "1", "--reason", "Owner correction",
                 stdin=json.dumps(dict(request="Find by postcode.", tasks=[
                     dict(id="T-A", outcome="Find by postcode", expect="Find by postcode")])))
        packet = json.dumps(self.inspect("plan"))
        for text in ("City is ambiguous.", "Region is undefined."):
            self.assertIn(text, packet)

    # Repair without inventing requirements

    def test_correcting_a_rejected_plan_keeps_the_request(self):
        self.plan()
        request = self.inspect("plan")["request"]
        self.decide("plan", approve=False)
        out = self.plan()
        self.assertRegex(out, r"(?i)same request")
        self.change("knowledge/T-A.md", outcome="Find a service by type")
        self.plan()
        packet = self.inspect("plan")
        self.assertEqual(packet["request"], request)
        self.assertEqual(packet["amendments"], [])
        self.assertIn("Fixture finding", json.dumps(packet["previous_rejection"]))

    def test_guidance_separates_plan_repair_from_amendment(self):
        guides = Path(test_v160.__file__).resolve().parents[1] / ".agents/skills/chimera/references"
        text = (guides / "amend.md").read_text() + (guides / "plan.md").read_text()
        self.assertRegex(text, r"(?i)same request")
        review = (guides / "cli.md").read_text().split("## Evidence and reviews")[1].split("\n## ")[0]
        self.assertNotIn("per required stage and revision", review)
        self.assertRegex(review, r"(?i)same Verifier")
        self.assertRegex(review, r"(?i)fresh")


if __name__ == "__main__":
    unittest.main()
