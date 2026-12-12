"""The fast path has the same authority and proof gates as the full interface."""

import json
import unittest

import test_precision


class Efficient(unittest.TestCase):
    setUp = test_precision.Precision.setUp
    file = test_precision.Precision.file
    cli = test_precision.Precision.cli
    start = test_precision.Precision.start
    build = test_precision.Precision.build
    approve = test_precision.Precision.approve
    reviewed_start = test_precision.Precision.reviewed_start
    ready = test_precision.Precision.ready

    def test_idle_brief_reads_project_once_without_side_effects(self):
        self.env["CHIMERA_INTENT"] = "discuss"
        out = self.cli("brief", "--inspect")
        self.assertIn("unit", out["checks"])
        self.assertEqual(out["status"], "IDLE")
        self.assertEqual(
            out["guide"], (self.root / ".agents/skills/chimera/SKILL.md").read_text()
        )
        self.assertEqual(out["files"]["src/f.py"], "def add(x): return x\n")
        self.assertFalse((self.root / ".chimera/local").exists())

    def test_over_budget_binary_and_private_inputs_are_explicit(self):
        self.file("src/secrets.py", "do not return this value")
        self.file("src/large.py", "a" * 40000)
        self.file("src/raw.py", "x\0y")
        out = self.cli("brief", "--inspect")
        self.assertNotIn("do not return this value", json.dumps(out))
        for name in ("src/secrets.py", "src/large.py", "src/raw.py"):
            self.assertIn(name, out["omitted"])
            self.assertNotIn(name, out["files"])
        self.assertLess(len(json.dumps(out)), 20000)

    def test_brief_does_not_read_unrequested_files_by_default(self):
        out = self.cli("brief")
        self.assertNotIn("def add(", json.dumps(out))
        self.assertIn("src/f.py", out["paths"])

    def test_review_uses_exact_baseline_not_current_git_head(self):
        self.reviewed_start()
        self.build()
        self.cli("check", "--short")
        full = self.cli("review")
        view = self.cli("review", "--inspect")
        for key in (
            "messages",
            "required",
            "risks",
            "policies",
            "revision",
            "rules",
            "changed",
            "anchors",
            "restored",
        ):
            self.assertEqual(full[key], view[key])
        self.assertEqual(
            view["files"]["src/f.py"], (self.root / "src/f.py").read_text()
        )
        self.assertIn("-def add(x): return x", view["diff"]["src/f.py"])
        self.assertIn("test_two", view["diff"]["tests/test_f.py"])
        self.cli("decide", "--short", body=self.approve(view), error=True)
        self.cli("witness", "external", "--check", "unit")
        self.cli("decide", "--short", body=self.approve(view))
        self.assertEqual("VERIFIED", self.cli("finish", "--short")["status"])
        self.file("src/f.py", "def add(x):return x")
        self.cli("finish", "--short", error=True)

    def test_short_receipt_does_not_drop_failure_or_retry_a_failed_check(self):
        self.start()
        self.file("src/f.py", "def add(x): return 3")
        message = self.cli("check", "--short", error=True)
        self.assertIn("FAILED", message)
        self.assertIn("unit", message)
        self.cli("finish", "--short", error=True)

    def test_checks_only_receipt_claims_no_review(self):
        self.start(route="direct", owns=["src/f.py"])
        self.file("src/f.py", "def add(x):return 2*x")
        out = self.cli("check", "--short")
        self.assertEqual(out["status"], "CHECKED")
        self.assertIn("no independent review", out["next"].lower())
        self.assertEqual(self.cli("finish", "--short")["status"], "CHECKED")

    def test_inspection_is_scoped_and_plan_still_requires_distinct_reviewers(self):
        self.file("src/unrelated.py", "unrelated_content")
        self.start(
            risks=["privacy"],
            plan="Trace callers, apply the rule and test both outcomes.",
        )
        plan = self.cli("review", "--inspect")
        self.assertNotIn("unrelated_content", json.dumps(plan))
        self.assertIn("exclusion", plan["required"])
        self.cli("decide", "--short", body=self.approve(plan, by="one"))
        self.build()
        self.cli("check", "--short")
        p = self.cli("review", "--inspect")
        self.cli("witness", "one", "--check", "unit", error=True)
        self.cli("witness", "second", "--check", "unit", error=True)
        self.cli("decide", "--short", body=self.approve(p, by="one"), error=True)

    def test_stale_review_and_failed_witness_remain_blocking(self):
        p = self.ready()
        self.cli(
            "witness",
            "external",
            body="from src.f import add\nassert add(1)==9",
            error=True,
        )
        self.cli("decide", "--short", body=self.approve(p), error=True)
        self.cli("check", "--short", error=True)
        self.cli("finish", "--short", error=True)

    def test_summary_cost_and_retained_proof(self):
        self.reviewed_start(request="Deliver this. " + "unchanged constraint " * 200)
        self.build()
        brief = self.cli("check", "--short")
        self.assertLess(len(json.dumps(brief)), 750)
        self.assertEqual(brief["checks"], {"unit": "passing"})
        self.assertEqual(brief["restored"], ["src/f.py"])
        self.assertIn("src/f.py", self.cli("evidence")["proof"]["restored"])
        self.assertIn("unchanged constraint", self.cli("review")["messages"][0])

    def test_symbolic_inputs_refused(self):
        (self.root / "src/link.py").symlink_to(self.root / "src/f.py")
        self.cli("brief", "--inspect", error=True)

    def test_short_start_retains_the_contract(self):
        plan = self.cli(
            "start",
            "--short",
            body=dict(
                self.job,
                risks=["privacy"],
                plan="Review exposure, restrict output and test exclusions.",
                rules=[["signature", "src/f.py", "add"]],
                requirements=[
                    {"quote": "Double", "expect": "Double any signed integer"}
                ],
            ),
        )
        full = self.cli("status")
        for field in (
            "revision",
            "status",
            "guidance",
            "policies",
            "rules",
            "owns",
            "risks",
            "messages",
            "origin",
            "anchors",
            "required",
        ):
            self.assertEqual(full[field], plan[field])
        self.assertNotIn("playbooks", plan)
        self.assertEqual(plan["status"], "PLAN")
        self.assertIn("exclusion", plan["required"])

    def test_secret_review_is_explicit_only(self):
        p = self.start(
            risks=["secrets"],
            plan="Trace callers, apply the rule and test both outcomes.",
        )
        q = self.cli("review", "--inspect")
        self.assertEqual(q["revision"], p["revision"])
        self.assertFalse(q["files"])
        self.assertIn("src/f.py", q["omitted"])

    def test_large_project_brief_only_lists_paths(self):
        for i in range(65):
            self.file("lib/mod" + str(i) + ".py", "print(123)\n")
        p = self.cli("brief", "--inspect")
        self.assertTrue(p["more_paths"])
        self.assertFalse(p["files"])
        self.assertNotIn("print(123)", json.dumps(p))

    def test_review_omissions_do_not_invalidate_required_manual_inspection(self):
        self.reviewed_start(
            route="document", owns=["article.md"], request="Deliver a chapter."
        )
        self.file("article.md", "a" * 40000)
        self.cli("check", "--short")
        q = self.cli("review", "--inspect")
        self.assertEqual("REVIEW", q["status"])
        self.assertIn("article.md", q["omitted"])
        self.assertIn("content", q["required"])
        self.assertIn("omission", q["next"])

    def test_upgrade_cannot_drop_review_in_progress(self):
        manifest = self.root / ".chimera/precision-manifest.json"
        old = json.loads(manifest.read_text())
        old["version"] = "3.0.0"
        manifest.write_text(json.dumps(old))
        self.reviewed_start(route="direct", owns=["src/f.py"])
        self.assertIn("pending reviews", self.cli("init", "--upgrade", error=True))
        self.file("src/f.py", "def add(x): return x*2")
        self.assertEqual("REVIEW", self.cli("check", "--short")["status"])
        self.assertIn("pending reviews", self.cli("init", "--upgrade", error=True))
        self.assertEqual(old, json.loads(manifest.read_text()))

    def test_inspection_is_read_only_on_repeated_calls(self):
        self.ready()
        history = self.cli("history")
        evidence = self.cli("evidence")
        for _ in range(2):
            self.assertEqual(self.cli("brief", "--inspect")["status"], "REVIEW")
            self.assertEqual(self.cli("review", "--inspect")["status"], "REVIEW")
        self.assertEqual(history, self.cli("history"))
        self.assertEqual(evidence, self.cli("evidence"))

    def test_plan_cannot_be_empty_or_missing_when_review_is_mandatory(self):
        for change in (
            dict(route="incident"),
            dict(route="release"),
            dict(route="dependency"),
            dict(owns=["src/auth.py"]),
            dict(risks=["migration"]),
            dict(risks=["privacy"]),
            dict(risks=["secrets"]),
            dict(route="feature"),
        ):
            for plan in ("", "  ", None, 12):
                with self.subTest(change=change, plan=plan):
                    err = self.cli(
                        "start",
                        "--short",
                        body=dict(self.job, plan=plan, **change),
                        error=True,
                    )
                    self.assertIn("plan", err.lower())
                    self.assertEqual(self.cli("status")["status"], "IDLE")

    def test_amendment_needs_a_plan_before_inviting_a_reviewer(self):
        original = self.start()
        self.cli(
            "amend", body=dict(reason="New constraint", risks=["auth"]), error=True
        )
        self.assertEqual(self.cli("status")["revision"], original["revision"])
        upgraded = self.cli(
            "amend",
            "--short",
            body=dict(
                reason="New constraint",
                risks=["auth"],
                plan="Trace callers, enforce permissions and test both outcomes.",
            ),
        )
        self.assertEqual(upgraded["status"], "PLAN")
        self.assertIn("denied", upgraded["required"])
        self.assertTrue(upgraded["plan"])
