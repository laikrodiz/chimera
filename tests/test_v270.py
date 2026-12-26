"""2.7 changes presentation, not what counts as evidence. Identities are test fixtures."""
import json
import runpy
import sys
import unittest
from unittest.mock import patch

from helpers import PACKAGE
import test_v181
import test_v170


class Workflow(unittest.TestCase):
    _Fixture = test_v181.LeanExecution
    setUp = _Fixture.setUp
    cli = _Fixture.cli
    put = _Fixture.put
    focus = _Fixture.focus
    change = _Fixture.change
    decide = _Fixture.decide
    inspect = _Fixture.inspect
    plan = _Fixture.plan
    independent = _Fixture.independent
    begin = _Fixture.begin
    result = test_v170.Protections.result
    witness = test_v170.Protections.witness
    record = _Fixture.record
    task = _Fixture.task

    def test_plan_challenges_dependency_order_and_weak_tests(self):
        self.plan()
        review = self.inspect("plan")
        self.assertIn("prerequisites", review["instructions"])
        self.assertIn("wrong", review["instructions"])
        self.assertFalse(review["witness_required"])
        self.assertIn("decomposition", review["required"])
        self.assertIn("review plan", self.cli("start", "T-A", ok=False))

    def test_result_prioritizes_independent_predictions_and_preserves_every_gate(self):
        self.result(True)
        packet = self.inspect("result")
        text = packet["instructions"]
        self.assertRegex(text, "expected.*batch")
        for term in ("omitted", "callers", "witness", "revision", "doubt", "reject"):
            self.assertIn(term, text.lower())
        self.assertIn("trial", packet["required"])
        self.assertTrue(packet["witness_required"])
        self.assertIn("results", packet["inspection"])
        self.decide("result", who="Bob", ok=False)
        self.witness()
        self.decide("result", who="Bob", omit="trial", ok=False)
        self.decide("result", who="Bob")
        receipt = self.root / ".chimera/local/work/T-A/request.json"
        self.assertFalse(receipt.exists())
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertTrue(receipt.is_file())

    def test_nonsoftware_exceptions_and_omissions_still_visible(self):
        self.change("chimera.yml", context={"max_chars": 1600})
        self.change("knowledge/F-A.md", summary="Owner and exceptions. " * 120)
        self.focus("--review", "--max-chars", "9000")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.cli("finish", "T-A", ok=False)
        packet = self.inspect("result")
        self.assertFalse(packet["witness_required"])
        self.assertIn("knowledge/F-A.md", packet["inspection"]["omitted"])
        self.assertIn("trial", packet["required"])
        self.assertIn("omitted", packet["instructions"])
        self.assertIn("independent", packet["instructions"].lower())

    def test_brief_preserves_full_contract_and_boundaries(self):
        self.independent()
        self.change("knowledge/T-A.md", out_of_scope=["Do not change the fee."])
        self.plan()
        self.decide("plan")
        start = self.cli("start", "T-A", "T-B")
        self.assertIn("F-A", start)
        self.assertNotIn("Saved the local requirements", start)
        brief = self.cli("brief", "T-A", "--role", "engineer")
        self.assertIn(self.cli("context", "T-A").strip(), brief)
        header = brief.split("# Context for")[0]
        self.assertLess(len(header), 630)
        for word in ("Engineer T-A", "Lead", "effort", "ports", "worktree", "permission",
                     "deliverables/guide.md", "T-B", "Do not change the fee.", "assumptions"):
            self.assertIn(word, header)
        self.cli("wave", "T-A", "T-B")
        rolling = self.cli("brief", "T-A", "--role", "engineer")
        self.assertIn("No commits", rolling)
        self.assertIn("collect", rolling)
        self.assertIn("workflow commands", rolling)

    def test_only_the_whole_request_can_claim_verification(self):
        self.begin()
        pending = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertNotIn("VERIFIED", pending)
        self.assertIn("REQUEST PENDING", pending)
        self.assertIn("review result T-A", pending)
        self.assertIn("AC-1", pending)
        self.assertEqual(pending.count("always/links-resolve: passing"), 1)
        for key in ("T-A", "T-B"):
            self.assertIn(f"{key}/finish.json", pending)
            proof = json.loads((self.root / f".chimera/local/work/{key}/finish.json").read_bytes())
            self.assertEqual(proof["checks"]["AC-1"]["state"], "passing")
        self.decide("result", who="Birch")
        done = self.cli("finish", "T-A", "T-B")
        self.assertEqual(done.count("VERIFIED"), 1)
        self.assertIn("REQUEST VERIFIED", done)
        self.put("deliverables/b.md", "[wrong](missing.md)")
        failed = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("failing", failed)
        self.assertIn("missing.md", failed)
        self.assertNotIn("REQUEST VERIFIED", failed)

    def test_unchanged_governing_file_notes_do_not_hide_new_evidence(self):
        self.begin()
        self.put("checks/demo.py", "pass")
        pending = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("governing file changed: checks/demo.py", pending)
        self.decide("result", who="Birch")
        done = self.cli("finish", "T-A", "T-B")
        self.assertNotIn("AC-1", done)
        self.assertIn("unchanged", done)
        self.assertIn("governing", done)
        for key in ("T-A", "T-B"):
            proof = json.loads((self.root / f".chimera/local/work/{key}/finish.json").read_bytes())
            self.assertTrue(any("demo.py" in n for n in proof["notes"]))
        self.put("checks/other.py", "pass")
        changed = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("governing file changed: checks/other.py", changed)
        self.assertIn("AC-1", changed)
        self.assertIn("REQUEST PENDING", changed)

    def test_cost_counts_every_invocation_including_reviews(self):
        # Count characters so the regression suite needs no optional tokenizer.
        with patch.dict(sys.modules, tiktoken=unittest.mock.Mock()) as modules:
            modules["tiktoken"].get_encoding.return_value.encode_ordinary = lambda text: text
            with patch.object(sys, "path", list(sys.path)):
                bench = runpy.run_path(str(PACKAGE / "evals/workflow_cost.py"))
        calls = []
        cli = self.cli

        def measured(*args, **kwargs):
            result = cli(*args, **kwargs)
            calls.append((args, len(result)))
            return result

        self.cli = measured
        result = bench["workflow"](self)
        self.assertEqual(len(calls), 13)
        self.assertEqual(result["total"], sum(n for _, n in calls))
        self.assertEqual(result["total"], sum(result["tokens"].values()))
        for stage in ("plan", "result"):
            self.assertEqual(result["tokens"][f"review_{stage}"],
                             sum(n for args, n in calls if args[:2] == ("review", stage)))
