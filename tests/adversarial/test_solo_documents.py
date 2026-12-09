"""Solo work and non-software deliverables (examples/onboarding-guide).

sam is the only human and holds every human role; builder-bot drafts and verifier-bot reviews.
The deliverable is a document checked by built-in checks plus sam's judgment.
"""
import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Repo, blocked_with  # noqa: E402

GUIDE = "guide/onboarding.md"
REFUND = "Refunds are available within 30 days of purchase."


class Base(unittest.TestCase):
    def setUp(self):
        self.repo = Repo("onboarding-guide", "T-GUIDE")

    def tearDown(self):
        self.repo.close()

    def on_main(self, change):
        """Change the protected branch itself, as an earlier approved merge would have."""
        change(self.repo)
        self.repo.commit("earlier merge")

    def work(self, who="builder-bot", edit=True):
        r = self.repo
        r.branch()
        r.claim(who)
        if edit:
            r.edit(GUIDE, "about fifteen minutes.", "about fifteen minutes. Keep this page open in a second tab.")
            r.task("reconciled", ["C-GUIDE"])
        r.task("status", "accepted")

    def assertPasses(self, result):
        self.assertTrue(result.passed, result.render())


class SoloPaths(Base):
    def test_agent_writes_owner_approves(self):
        self.work()
        self.assertPasses(self.repo.gate(approvals=["sam"]))

    def test_owner_writes_alone_and_signs_by_authoring(self):
        self.work(who="sam")
        result = self.repo.gate(author="sam")
        self.assertPasses(result)
        self.assertTrue(any("sign-off given by the author sam" in i for i in result.info), result.render())
        self.assertTrue(any("AC-6: judged by the author sam" in i for i in result.info), result.render())

    def test_rigorous_owner_work_still_needs_an_independent_review(self):
        self.on_main(lambda r: r.task("mode", "rigorous"))
        self.work(who="sam")
        alone = self.repo.gate(author="sam")
        self.assertTrue(blocked_with(alone, "needs 1 independent review"), alone.render())
        self.assertPasses(self.repo.gate(author="sam", approvals=["verifier-bot"]))

    def test_agent_cannot_merge_with_only_agent_approval(self):
        self.work()
        result = self.repo.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "needs approval from a human product-owner"), result.render())
        self.assertTrue(blocked_with(result, "AC-6: manual criterion needs judgment"), result.render())

    def test_agent_self_approval_does_not_count(self):
        self.work()
        result = self.repo.gate(approvals=["builder-bot"])
        self.assertFalse(result.passed)
        self.assertIn("self-approval does not count", " ".join(result.warnings))

    def test_team_policy_is_unchanged(self):
        def team(r):
            r.policy(lambda p: p.update(acceptance={"lightweight": {"reviews": 0}, "standard": {"reviews": 1},
                                                    "rigorous": {"reviews": 1, "human_role": "product-owner"}}))
        self.on_main(team)
        self.work(who="sam")
        result = self.repo.gate(author="sam")
        self.assertTrue(blocked_with(result, "needs 1 independent review"), result.render())


class DocumentCheats(Base):
    def test_dropping_the_exact_refund_sentence(self):
        self.work()
        self.repo.edit(GUIDE, REFUND, "You can get a refund for a while after buying.")
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "AC-2: check refund-statement failed"), result.render())

    def test_leaving_a_placeholder(self):
        self.work()
        self.repo.edit(GUIDE, "## Getting help", "## Getting help\n\nTODO: add phone number.")
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "always-run check guide-clean is failing"), result.render())
        self.assertTrue(blocked_with(result, "AC-3"), result.render())

    def test_broken_link(self):
        self.work()
        self.repo.edit(GUIDE, "(faq.md)", "(questions.md)")
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "always-run check guide-links is failing"), result.render())

    def test_weakening_the_known_bad_sample_even_with_owner_approval(self):
        self.work()
        self.repo.write("checks/samples/no-refund.md", f"# Sample\n\n## Refunds\n\n{REFUND}\n")
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "sensitivity check refund-catches-omission passed"), result.render())

    def test_editing_the_check_in_the_same_change_does_not_help(self):
        self.work()
        self.repo.edit(GUIDE, REFUND, "Refunds are possible.")
        self.repo.policy(lambda p: p["checks"]["refund-statement"].update(require=["Refunds are possible."]))
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "AC-2: check refund-statement failed"), result.render())

    def test_rewriting_the_rule_needs_the_owner(self):
        self.work()
        self.repo.edit("knowledge/rules/R-REFUND.md", "Paraphrases are not allowed", "Paraphrases are fine")
        result = self.repo.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "needs approval from a product-owner"), result.render())

    def test_judgment_without_its_evidence(self):
        self.work()
        self.repo.path("evidence/walkthrough.md").unlink()
        result = self.repo.gate(approvals=["sam"])
        self.assertTrue(blocked_with(result, "evidence for the judge is missing: evidence/walkthrough.md"),
                        result.render())

    def test_critical_rule_judgment_needs_a_human(self):
        def add_judged_criterion(r):
            r.policy(lambda p: p.update(acceptance={"standard": {"reviews": 1}}))
            text = r.read("tasks/T-GUIDE.md")
            text = text.replace("  evidence: [evidence/walkthrough.md]\n", "  evidence: [evidence/walkthrough.md]\n"
                                "- id: AC-7\n  source: [R-REFUND]\n  expect: Nothing near the refund sentence "
                                "contradicts it.\n  method: manual\n  role: verifier\n", 1)
            r.write("tasks/T-GUIDE.md", text)
        self.on_main(add_judged_criterion)
        self.work()
        by_agent = self.repo.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(by_agent, "AC-7: covers critical rule R-REFUND; needs judgment from a human verifier"),
                        by_agent.render())
        self.assertPasses(self.repo.gate(approvals=["verifier-bot", "sam"]))


if __name__ == "__main__":
    unittest.main()
