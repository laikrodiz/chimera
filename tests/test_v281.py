"""Check the reporting instructions a selective reader gets in a new project."""
import unittest

import test_v182


class LeadReports(unittest.TestCase):
    setUp = test_v182.Startup.setUp
    linked = test_v182.Startup.linked

    def test_only_the_lead_needs_the_table_instructions(self):
        for text in (self.entry, self.linked("build", "implement"),
                     self.linked("cli", "Evidence and reviews")):
            self.assertNotIn("markdown table", text.lower())
        plan = self.linked("plan", "decompose").lower()
        self.assertIn("markdown table", plan)
        self.assertRegex(plan, r"one task|single task")
        self.assertRegex(plan, r"multiple tasks|two or more tasks|2\+ tasks")
        self.assertRegex(plan, r"id *\| *outcome *\| *status")

    def test_progress_uses_recorded_work_without_extra_actions(self):
        plan = self.linked("plan", "decompose").lower()
        self.assertRegex(plan, r"before (?:work|edits|implementation|building)")
        self.assertRegex(plan, r"one line|one-line")
        self.assertIn("blocker", plan)
        self.assertRegex(plan, r"scope change|plan change|replan")
        self.assertRegex(plan, r"no extra|no tools|never call|without extra")

    def test_final_reply_is_self_contained_even_when_progress_is_hidden(self):
        plan = self.linked("plan", "decompose").lower()
        self.assertIn("final reply", plan)
        close = plan.split("final reply", 1)[1]
        for concept in ("verdict", "evidence", "gaps", "next", "elapsed"):
            self.assertIn(concept, close)
        self.assertRegex(close, r"only (if|when|with)|omit .*unknown")
        self.assertIn("request verified", plan)
        self.assertIn("pending", plan)

    def test_next_action_and_expected_result_come_before_the_last_table(self):
        closing = self.linked("plan", "decompose").lower().split("final reply")[-1]
        self.assertIn("resuming", self.entry.lower())
        # A completed request still needs a useful example. Pending work needs a way forward.
        self.assertIn("**try**", closing)
        self.assertIn("**next**", closing)
        self.assertIn("example", closing)
        self.assertRegex(closing, r"expected (result|outcome)|what to expect")
        self.assertIn("block", closing)
        # Examples belong above the rows. They must not replace the status column.
        self.assertRegex(closing, r"both .*?(?:before|above) the table")
        self.assertRegex(closing, r"end .*id *\| *outcome *\| *status.*table")
        self.assertLess(closing.index("next"), closing.rindex("table"))
