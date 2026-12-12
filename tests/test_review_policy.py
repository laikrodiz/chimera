"""Public CLI regression cases for independent review and scope clarification."""

import unittest

import test_precision


class ReviewPolicy(unittest.TestCase):
    setUp = test_precision.Precision.setUp
    cli = test_precision.Precision.cli
    file = test_precision.Precision.file
    start = test_precision.Precision.start
    build = test_precision.Precision.build
    approve = test_precision.Precision.approve
    plan = "Check callers, double the value, and exercise positive and negative inputs."

    def mode(self, mode):
        p = self.root / "chimera.yml"
        self.assertIn("independent_review: auto", p.read_text())
        p.write_text(
            p.read_text().replace(
                "independent_review: auto", "independent_review: " + mode
            )
        )

    def test_default_and_omitted_setting(self):
        self.assertEqual(self.cli("brief")["independent_review"], "auto")
        p = self.root / "chimera.yml"
        p.write_text(p.read_text().replace("independent_review: auto\n", ""))
        self.assertEqual(self.cli("brief")["independent_review"], "auto")

    def test_invalid_is_not_off(self):
        self.mode("disabled")
        self.cli("start", body=self.job, error=True)

    def test_default_keeps_routes_and_feature_plan(self):
        for route in (
            "bug",
            "feature",
            "document",
            "refactor",
            "maintenance",
            "performance",
            "rule",
            "research",
            "process",
        ):
            with self.subTest(route=route):
                if route == "feature":
                    self.cli("start", body=dict(self.job, route=route), error=True)
                result = self.start(route=route, plan=self.plan)
                self.assertEqual(result["status"], "BUILD")
                self.assertEqual(result["verification"]["enforced"], "CHECKS")
                self.assertIn("R1", result["required"])
                self.assertTrue(result["guidance"])
                self.cli("cancel", "next case")

    def test_risks_combine_and_escalate(self):
        for route in (
            "auth",
            "privacy",
            "secrets",
            "dependency",
            "migration",
            "incident",
            "release",
        ):
            with self.subTest(route=route):
                packet = self.start(also=[route], plan=self.plan)
                self.assertEqual(packet["status"], "PLAN")
                self.assertIn("regression", packet["required"])
                self.assertIn(route, packet["work"])
                self.cli("permit", "src/f.py", error=True)
                self.cli("cancel", "next case")
        self.assertEqual(self.start(owns=["src/**", "tests/**"])["status"], "BUILD")
        path = self.file("src/permissions.py", "x = 0\n")
        self.assertIn("ESCALATED", self.cli("check", error=True))
        path.unlink()
        self.assertEqual(
            self.cli("amend", body=dict(reason="New risk", plan=self.plan))["status"],
            "PLAN",
        )

    def test_checks_only_finish_is_bound_to_actual_proof(self):
        self.start()
        self.cli("finish", error=True)
        self.file("src/f.py", "def add(x): return x*2\n")
        self.cli("check", error=True)
        self.build()
        p = self.cli("check", "--short")
        self.assertEqual(p["status"], "CHECKED")
        self.assertIn("finish", p["next"])
        self.assertEqual(self.cli("finish", "--short")["status"], "CHECKED")
        self.cli("review", error=True)
        self.cli("witness", "observer", body="assert True", error=True)
        self.cli("decide", body=self.approve(self.cli("status")), error=True)
        self.assertFalse(self.cli("evidence")["decisions"])
        self.file("src/f.py", "def add(x): return x\n")
        self.cli("finish", error=True)

    def test_off_keeps_plan_rules_scope_and_regressions(self):
        self.mode("off")
        self.job.update(risks=["privacy"], rules=[["signature", "src/f.py", "add"]])
        self.cli("start", body=self.job, error=True)
        p = self.start(plan=self.plan)
        self.assertEqual(p["status"], "BUILD")
        self.assertIn("exclusion", p["required"])
        self.build()
        extra = self.file("extra.txt", "no")
        self.cli("check", error=True)
        extra.unlink()
        self.file("src/f.py", "def add(y): return 2*y\n")
        self.cli("check", error=True)
        self.file("src/f.py", "def add(x): return 2*x\n")
        self.assertEqual(self.cli("check")["status"], "CHECKED")
        self.assertTrue(self.cli("finish")["restored"])

    def test_off_still_requires_product_steps(self):
        self.mode('"off"')
        self.cli(
            "start", body=dict(self.job, route="product", plan=self.plan), error=True
        )

    def test_on_requires_both_reviews_and_independent_measurement(self):
        self.mode("on")
        self.cli("start", body=self.job, error=True)
        p = self.start(plan=self.plan)
        self.assertEqual(p["status"], "PLAN")
        self.cli("decide", body=self.approve(p, "planner"))
        self.build()
        self.assertEqual(self.cli("check")["status"], "REVIEW")
        self.cli("finish", error=True)
        p = self.cli("review")
        self.cli("decide", body=self.approve(p), error=True)
        self.cli("witness", "planner", body="assert True", error=True)
        self.cli(
            "witness", "external", body="from src.f import add\nassert add(-2)==-4"
        )
        self.cli("decide", body=self.approve(p))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")

    def test_user_can_raise_review_and_cannot_downgrade(self):
        self.mode("off")
        self.cli("start", body=dict(self.job, independent_review="off"), error=True)
        p = self.start(independent_review="on", plan=self.plan)
        self.assertEqual(p["status"], "PLAN")
        self.cli(
            "amend", body=dict(reason="skip", independent_review="off"), error=True
        )
        self.assertEqual(
            self.cli(
                "amend",
                body=dict(reason="clarify", plan=self.plan + " Inspect callers."),
            )["status"],
            "PLAN",
        )

    def test_ambiguity_pauses_both_phases_until_new_message(self):
        self.mode('"on"')
        p = self.start(plan=self.plan)
        for stage in ("PLAN", "REVIEW"):
            self.assertEqual(p["status"], stage)
            ask = self.approve(
                p,
                "reader",
                verdict="clarify",
                findings={"R1": "Which input types are supported?"},
            )
            packet = self.cli("decide", "--short", body=ask)
            self.assertEqual(packet["status"], "CLARIFY")
            self.assertIn("input types", str(packet))
            self.cli("permit", "src/f.py", error=True)
            self.cli("check", error=True)
            self.cli("finish", error=True)
            self.cli("review", error=True)
            self.cli("amend", body=dict(reason="guess", plan="expand"), error=True)
            self.cli(
                "amend",
                body=dict(reason="repeat", request=self.job["request"]),
                error=True,
            )
            new = (
                "Support integers only."
                if stage == "PLAN"
                else "Exclude boolean values."
            )
            p = self.cli("amend", body=dict(reason="user answer", request=new))
            self.assertIn(new, p["messages"])
            self.assertEqual(p["status"], "PLAN")
            if stage == "PLAN":
                self.cli("decide", body=self.approve(p, "planner"))
                self.build()
                p = self.cli("check")

    def test_clarification_can_restore_baseline_for_expanded_scope(self):
        p = self.start(independent_review="on", plan=self.plan)
        self.cli("decide", body=self.approve(p, "planner"))
        original = {name: (self.root / name).read_bytes() for name in self.job["owns"]}
        self.build()
        q = self.cli("check")
        self.cli(
            "decide",
            body=self.approve(
                q,
                verdict="clarify",
                findings={"scope": "Does the change affect access rules?"},
            ),
        )
        answer = dict(
            reason="user answer",
            request="Enforce access rules too.",
            risks=["auth"],
            plan="Test both outcomes.",
        )
        self.file("src/f.py", "def add(x): return 3*x\n")
        self.cli("amend", body=answer, error=True)
        for name, saved in original.items():
            (self.root / name).write_bytes(saved)
        self.assertEqual(self.cli("amend", body=answer)["status"], "PLAN")

    def test_off_escalation_still_needs_restore_and_plan(self):
        self.mode("off")
        self.start(owns=["src/**", "tests/**"])
        path = self.file("src/permissions.py", "x = 0\n")
        self.assertIn("ESCALATED", self.cli("check", error=True))
        self.cli("amend", body=dict(reason="New risk", plan=self.plan), error=True)
        path.unlink()
        self.cli("amend", body=dict(reason="New risk"), error=True)
        p = self.cli("amend", body=dict(reason="New risk", plan=self.plan))
        self.assertEqual(p["status"], "BUILD")
        self.assertIn("denied", p["required"])
