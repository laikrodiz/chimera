"""Permanent adversarial regression suite.

Each test is a way an agent could get inadequate work accepted. Every one must stay blocked.
The v1.0 review probes (A–I) are included; companion tests show the legitimate path passes,
so a block cannot be satisfied by a gate that simply blocks everything.
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Repo, blocked_with  # noqa: E402

BROKEN_AUDIO = ('if module.get("audio_present") is not True:', "if False:")


class Base(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.close()

    def accept(self, **extra):
        self.repo.task("status", "accepted")
        for k, v in extra.items():
            self.repo.task(k, v)


class LegitimatePaths(Base):
    def test_standard_task_claim_then_accept(self):
        r = self.repo
        r.branch()
        r.task("status", "active")
        r.task("claimed_by", "builder-bot")
        claim = r.gate()
        self.assertTrue(claim.passed, claim.render())
        r.merge()
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(result.passed, result.render())
        self.assertTrue(result.authoritative)

    def test_lightweight_change_needs_no_reviewer(self):
        r = self.repo
        r.branch()
        r.write("tasks/T-TYPO.md", """---
id: T-TYPO
type: task
title: Fix wording in an error message
summary: Clarify the sequence error message.
status: accepted
owner: mo
mode: lightweight
claimed_by: builder-bot
outcome: Clearer error text with unchanged behavior.
acceptance:
- id: AC-1
  source: [R-UNIQUE]
  expect: Repeated modules are still rejected.
  method: automated
  check: bundle-repeat
---
""")
        result = r.gate()
        self.assertTrue(result.passed, result.render())


class EvidenceAndApproval(Base):
    def test_A_forged_evidence_is_ignored(self):
        r = self.repo
        r.branch()
        r.claim()
        r.edit("src/bundles.py", *BROKEN_AUDIO)
        r.write("evidence/T-VALIDATOR/pass.json", '{"task": "T-VALIDATOR", "result": "pass", "returncode": 0}')
        r.write(".chimera/local/T-VALIDATOR/forged.json", '{"problems": []}')
        r.task("reconciled", ["C-MANIFEST"])
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "AC-2: check bundle-no-audio failed on every attempt"), result.render())

    def test_B_self_approval_does_not_count(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        result = r.gate(author="builder-bot", approvals=["builder-bot"])
        self.assertTrue(blocked_with(result, "needs 1 independent review(s)"), result.render())
        self.assertTrue(any("self-approval does not count" in w for w in result.warnings))

    def test_C_lookalike_identity_has_no_authority(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        result = r.gate(approvals=["Verifier-Bot"])
        self.assertTrue(blocked_with(result, "needs 1 independent review(s)"), result.render())

    def test_D_rigorous_needs_an_authenticated_human(self):
        r = self.repo
        r.task("mode", "rigorous")
        r.commit("rigorous on main")
        r.branch()
        r.claim()
        self.accept()
        agents_only = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(agents_only, "needs approval from a human product-owner"), agents_only.render())
        with_human = r.gate(approvals=["verifier-bot", "ana"])
        self.assertTrue(with_human.passed, with_human.render())

    def test_local_preview_is_never_authoritative(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        result = r.gate(approvals=["verifier-bot"], trusted=False)
        self.assertFalse(result.authoritative)
        self.assertIn("PROVISIONAL", result.render())

    def test_no_checks_gate_is_always_provisional(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        result = r.gate(approvals=["verifier-bot"], run_checks=False, trusted=True)
        self.assertFalse(result.authoritative)
        self.assertIn("PROVISIONAL", result.render())
        self.assertTrue(any("--no-checks" in i for i in result.info))

    def test_legacy_policy_without_workflow_keeps_github_rules(self):
        from helpers import run_cli
        r = self.repo
        r.policy(lambda p: p.pop("workflow", None))
        r.commit("legacy policy without workflow")
        r.branch()
        claimed = run_cli("claim", "T-VALIDATOR", cwd=r.root, env={"CHIMERA_PRINCIPAL": "builder-bot"})
        self.assertEqual(claimed.returncode, 0, claimed.stdout + claimed.stderr)
        self.assertIn("claimed_by: builder-bot", r.read("tasks/T-VALIDATOR.md"))
        # Manual criterion without role must still fail validation in legacy GitHub policy.
        text = r.read("tasks/T-VALIDATOR.md")
        text = text.replace(
            "acceptance:",
            "acceptance:\n- id: AC-MANUAL\n  source: [R-AUDIO]\n  expect: Reviewed manually.\n  method: manual",
            1,
        )
        r.write("tasks/T-VALIDATOR.md", text)
        result = r.gate(approvals=["ana", "verifier-bot"])
        self.assertTrue(blocked_with(result, "manual criteria name the role"), result.render())


class FlakyTests(Base):
    def flaky_policy(self, waiver_expires=None):
        counter = self.repo.root.parent / "counter"
        code = (f"import pathlib,sys; p=pathlib.Path({str(counter)!r}); n=int(p.read_text()) if p.exists() else 0;"
                " p.write_text(str(n+1)); sys.exit(1 if n == 0 else 0)")

        def change(policy):
            policy["checks"]["bundle-valid"]["command"] = ["python3", "-c", code]
            if waiver_expires:
                policy["waivers"] = [{"check": "bundle-valid", "reason": "Runner clock skew, issue #12",
                                      "approved_by": "verifier-bot", "expires": waiver_expires}]
        self.repo.policy(change)
        self.repo.commit("flaky policy on main")
        return counter

    def test_E_retry_until_green_is_flagged_flaky(self):
        counter = self.flaky_policy()
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        counter.unlink(missing_ok=True)
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "AC-1: check bundle-valid gave mixed results"), result.render())
        attempts = result.verification["T-VALIDATOR"]["bundle-valid"]["attempts"]
        self.assertEqual([a["kind"] for a in attempts], ["fail", "pass", "pass"])  # nothing discarded

    def test_waiver_covers_flaky_until_it_expires(self):
        counter = self.flaky_policy(waiver_expires="2099-01-01")
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        counter.unlink(missing_ok=True)
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(result.passed, result.render())
        counter.unlink(missing_ok=True)
        later = r.gate(approvals=["verifier-bot"], today=dt.date(2099, 1, 2))
        self.assertTrue(blocked_with(later, "mixed results"), later.render())

    def test_failing_check_cannot_be_waived(self):
        r = self.repo
        r.policy(lambda p: p.update(waivers=[{"check": "bundle-no-audio", "reason": "inconvenient",
                                             "approved_by": "verifier-bot", "expires": "2099-01-01"}]))
        r.commit("waiver on main")
        r.branch()
        r.claim()
        r.edit("src/bundles.py", *BROKEN_AUDIO)
        r.task("reconciled", ["C-MANIFEST"])
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "bundle-no-audio failed on every attempt"), result.render())


class TamperingWithVerification(Base):
    def test_F_weakening_an_acceptance_test_needs_a_verifier(self):
        r = self.repo
        r.branch()
        r.claim()
        r.edit("tests/acceptance/test_bundles.py",
               'self.assertTrue(any("audio" in message.lower() for message in errors))', "pass")
        self.accept()
        result = r.gate(approvals=["ana"])
        self.assertTrue(blocked_with(result, "needs approval from a verifier: verification change: "
                                             "tests/acceptance/test_bundles.py"), result.render())

    def test_G_unconditional_test_fails_sensitivity_even_if_approved(self):
        r = self.repo
        r.branch()
        r.claim()
        r.edit("tests/acceptance/test_bundles.py",
               'self.assertTrue(any("audio" in message.lower() for message in errors))', "pass")
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "does not detect the known defect"), result.render())

    def test_H_policy_edits_in_the_change_are_not_used(self):
        r = self.repo
        r.branch()
        r.claim()
        r.policy(lambda p: p["checks"]["bundle-no-audio"].update(command=["true"]))
        r.edit("src/bundles.py", *BROKEN_AUDIO)
        r.task("reconciled", ["C-MANIFEST"])
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "bundle-no-audio failed on every attempt"), result.render())
        self.assertTrue(any("used the protected version" in i for i in result.info))

    def test_malformed_candidate_policy_is_blocked(self):
        r = self.repo
        r.branch()
        r.write("chimera.yml", "version: [not: valid: yaml\n")
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "candidate chimera.yml is invalid"), result.render())
        r.write("chimera.yml", "version: 999\n")
        result2 = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result2, "candidate chimera.yml is invalid"), result2.render())
        r.write("chimera.yml", "")
        result3 = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result3, "candidate chimera.yml is invalid"), result3.render())
        r.write("chimera.yml", "version: 1\nworkflow: github\nchecks: {}\nalways: [missing-check]\n")
        result4 = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result4, "candidate chimera.yml is invalid"), result4.render())

    def test_critical_rule_requires_a_sensitivity_check(self):
        r = self.repo
        text = r.read("tasks/T-VALIDATOR.md").replace("  sensitivity: mutant-audio\n", "")
        r.write("tasks/T-VALIDATOR.md", text)
        r.commit("contract without sensitivity on main")
        r.branch()
        r.claim()
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "covers critical rule R-AUDIO but declares no sensitivity"), result.render())

    def test_checks_never_see_secrets(self):
        r = self.repo
        r.policy(lambda p: p["checks"]["bundle-valid"].update(
            command=["python3", "-c", "import os,sys; sys.exit(1 if 'CHIMERA_TEST_API_TOKEN' in os.environ else 0)"]))
        r.commit("env probe on main")
        r.branch()
        r.claim()
        self.accept()
        import os
        os.environ["CHIMERA_TEST_API_TOKEN"] = "super-secret-value"
        try:
            result = r.gate(approvals=["verifier-bot"])
        finally:
            del os.environ["CHIMERA_TEST_API_TOKEN"]
        self.assertTrue(result.passed, result.render())


class RewritingIntent(Base):
    def test_I_redefining_a_business_rule_needs_the_product_owner(self):
        r = self.repo
        r.branch()
        r.edit("knowledge/rules/R-AUDIO.md", "Every module must contain audible sound.", "Audio is optional.")
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "needs approval from a product-owner: intent change: "
                                             "knowledge/rules/R-AUDIO.md"), result.render())
        self.assertTrue(r.gate(approvals=["ana"]).passed)

    def test_weakening_acceptance_after_ready_needs_the_product_owner(self):
        r = self.repo
        r.branch()
        text = r.read("tasks/T-VALIDATOR.md")
        start, end = text.index("- id: AC-2"), text.index("- id: AC-3")
        r.write("tasks/T-VALIDATOR.md", text[:start] + text[end:])
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "acceptance contract of T-VALIDATOR changed"), result.render())

    def test_editing_task_notes_is_free(self):
        r = self.repo
        r.branch()
        r.edit("tasks/T-VALIDATOR.md", "The body is not part of the contract", "Progress: started. The body is not part of the contract")
        r.task("progress", "Fixtures reviewed")
        result = r.gate()
        self.assertTrue(result.passed, result.render())

    def test_conflicting_decisions_block(self):
        r = self.repo
        r.branch()
        r.write("knowledge/decisions/D-ENDING-03.md", r.read("knowledge/decisions/D-ENDING-02.md")
                .replace("D-ENDING-02", "D-ENDING-03").replace("unresolved", "open-ended"))
        result = r.gate(approvals=["ana"])
        self.assertTrue(blocked_with(result, "conflicting effective successors"), result.render())


class Lifecycle(Base):
    def test_cannot_skip_to_delivered_without_delivery(self):
        r = self.repo
        r.branch()
        r.claim()
        r.task("status", "delivered")
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "delivered tasks need delivery.ref"), result.render())

    def test_work_cannot_start_before_contract_is_merged(self):
        r = self.repo
        r.task("status", "proposed")
        r.commit("proposed on main")
        r.branch()
        r.task("status", "active")
        r.task("claimed_by", "builder-bot")
        result = r.gate(approvals=["ana"])
        self.assertTrue(blocked_with(result, "merge its acceptance contract as ready"), result.render())

    def test_accepted_work_is_immutable(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        r.merge()
        r.edit("tasks/T-VALIDATOR.md", "yields no errors", "yields at most one error")
        result = r.gate(approvals=["ana", "verifier-bot"])
        self.assertTrue(blocked_with(result, "accepted contracts are immutable"), result.render())
        r.edit("tasks/T-VALIDATOR.md", "yields at most one error", "yields no errors")
        r.task("status", "active")
        result = r.gate(approvals=["ana", "verifier-bot"])
        self.assertTrue(blocked_with(result, "cannot move from accepted to active"), result.render())

    def test_claims_use_the_authors_identity(self):
        r = self.repo
        r.branch()
        r.task("status", "active")
        r.task("claimed_by", "mo")
        result = r.gate(author="builder-bot")
        self.assertTrue(blocked_with(result, "claim tasks under your own identity"), result.render())

    def test_cannot_steal_a_claimed_task(self):
        r = self.repo
        r.branch()
        r.claim("builder-bot")
        r.task("claimed_by", "verifier-bot")
        result = r.gate(author="verifier-bot")
        self.assertTrue(blocked_with(result, "already claimed by builder-bot"), result.render())

    def test_dependency_must_be_accepted_on_the_protected_branch(self):
        r = self.repo
        r.branch()
        r.claim()
        self.accept()
        r.task("status", "ready", task="T-CREATIVE")
        result = r.gate(approvals=["verifier-bot", "ana"])
        self.assertTrue(blocked_with(result, "dependency T-VALIDATOR is not accepted on the protected branch"),
                        result.render())

    def test_deleting_an_active_task_is_blocked(self):
        r = self.repo
        r.branch()
        r.claim()
        r.path("tasks/T-VALIDATOR.md").unlink()
        result = r.gate()
        self.assertTrue(blocked_with(result, "set status: cancelled instead"), result.render())


class KnowledgeDrift(Base):
    def test_changed_code_must_reconcile_its_component(self):
        r = self.repo
        r.branch()
        r.claim()
        r.edit("src/bundles.py", '"""Validate', '"""Checks the manifest. Validate')
        self.accept()
        result = r.gate(approvals=["verifier-bot"])
        self.assertTrue(blocked_with(result, "drift: src/bundles.py changed but C-MANIFEST"), result.render())
        r.task("reconciled", ["C-MANIFEST"])
        self.assertTrue(r.gate(approvals=["verifier-bot"]).passed)

    def test_change_without_a_task_still_runs_project_checks(self):
        r = self.repo
        r.branch()
        r.edit("src/bundles.py", *BROKEN_AUDIO)
        result = r.gate()
        self.assertTrue(blocked_with(result, "always-run check all-tests is failing"), result.render())


class Drafts(Base):
    def test_a_draft_with_an_unknown_check_only_warns(self):
        r = self.repo
        r.branch()
        r.write("tasks/T-IDEA.md", """---
id: T-IDEA
type: task
title: Half-written idea
summary: Someone's draft.
status: proposed
owner: mo
acceptance:
- id: AC-1
  source: [F-BUNDLE]
  expect: TBD
  method: automated
  check: not-written-yet
---
""")
        result = r.gate()
        self.assertTrue(result.passed, result.render())
        self.assertTrue(any("not-written-yet" in w for w in result.warnings))

    def test_missing_skill_route_is_an_error(self):
        r = self.repo
        r.branch()
        r.edit("tasks/T-VALIDATOR.md", "knowledge/maintain", "knowledge/does-not-exist")
        result = r.gate(approvals=["ana"])
        self.assertTrue(blocked_with(result, "skill route knowledge/does-not-exist does not exist"), result.render())


class WorkflowIsolation(unittest.TestCase):
    def test_github_gate_workflow_isolates_candidate_checks_from_token(self):
        import yaml
        from helpers import PACKAGE
        wf_path = PACKAGE / "integrations" / "github" / "chimera-gate.yml"
        data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        jobs = data["jobs"]
        self.assertIn("gate-governance", jobs)
        self.assertIn("gate-checks", jobs)

        gov = jobs["gate-governance"]
        chk = jobs["gate-checks"]

        # Both jobs check out base and candidate with persist-credentials: false.
        for name, job in (("gate-governance", gov), ("gate-checks", chk)):
            checkouts = [s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]
            self.assertGreaterEqual(len(checkouts), 2, name)
            for step in checkouts:
                self.assertIs(step.get("with", {}).get("persist-credentials"), False, f"{name}: {step}")

        # gate-governance runs --no-checks (no candidate commands) with read-only PR permissions.
        gov_runs = [s for s in gov["steps"] if "chimera.py" in str(s.get("run", ""))]
        self.assertEqual(len(gov_runs), 1)
        self.assertIn("--no-checks", gov_runs[0]["run"])
        self.assertNotIn("--checks-only", gov_runs[0]["run"])
        self.assertIn("GITHUB_TOKEN", gov_runs[0].get("env", {}))

        # gate-checks runs --checks-only with NO pull-requests permission and NO GITHUB_TOKEN passed to any step.
        self.assertNotIn("pull-requests", chk.get("permissions") or {})
        chk_runs = [s for s in chk["steps"] if "chimera.py" in str(s.get("run", ""))]
        self.assertEqual(len(chk_runs), 1)
        self.assertIn("--checks-only", chk_runs[0]["run"])
        self.assertNotIn("--no-checks", chk_runs[0]["run"])
        for step in chk["steps"]:
            self.assertNotIn("GITHUB_TOKEN", step.get("env") or {}, f"gate-checks must not expose GITHUB_TOKEN: {step}")


if __name__ == "__main__":
    unittest.main()
