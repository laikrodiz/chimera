"""Policy, adversarial changes and host authority through the public CLI."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import test_precision


class Selective(unittest.TestCase):
    cli = test_precision.Precision.cli
    file = test_precision.Precision.file
    start = test_precision.Precision.start
    build = test_precision.Precision.build
    approve = test_precision.Precision.approve

    def setUp(self):
        test_precision.Precision.setUp(self)
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.host = Path(td.name)
        self.env.pop("CHIMERA_CONTRACT_FILE", None)

    def bind(self, work, impact="bounded", **extra):
        msg = self.job["request"]
        req = self.host / "original"
        req.write_bytes(msg.encode())
        self.env["CHIMERA_REQUEST_FILE"] = str(req)
        spec = self.host / "contract"
        spec.write_text(
            json.dumps(
                dict(
                    request_sha256=hashlib.sha256(msg.encode()).hexdigest(),
                    work=work,
                    impact=impact,
                    **extra,
                )
            )
        )
        self.env["CHIMERA_CONTRACT_FILE"] = str(spec)
        return spec

    def literal(self, path="print.txt", **extra):
        self.target = self.file(path, "old\n")
        self.output = "Exclude values below 12 ms.\n"
        self.job = dict(
            request=json.dumps(
                dict(
                    operation="replace-text",
                    path=path,
                    before="old\n",
                    after=self.output,
                    **extra,
                )
            ),
            route="document",
            owns=[path],
        )
        return self.bind(["document"])

    def test_lead_cannot_select_level_or_submit_own_proof(self):
        self.cli("start", body=dict(self.job, verification="V1"), error=True)
        self.literal()
        self.env.pop("CHIMERA_CONTRACT_FILE")
        self.assertEqual(
            self.start(rules=[["equals", "print.txt", self.output]])["verification"][
                "candidate"
            ],
            "CHECKS",
        )

    def test_shadow_needs_real_acceptance(self):
        self.literal()
        p = self.start()
        self.assertEqual(p["verification"]["candidate"], "V1")
        self.target.write_text(self.output)
        q = self.cli("check")
        self.assertEqual(q["status"], "REVIEW")
        self.cli("finish", error=True)
        self.assertEqual(self.cli("evidence")["verification"]["would_skip"], ["REVIEW"])
        self.cli("decide", body=self.approve(q))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")
        self.target.write_text("changed")
        self.cli("finish", error=True)

    def test_faulty_result_blocks_even_after_later_repair(self):
        self.literal()
        self.start()
        for bad in [
            "Exclude values above 12 ms.\n",
            "Exclude values below 12 s.\n",
            self.output.rstrip(),
            self.output + "Optional exception.\n",
            "",
        ]:
            self.target.write_text(bad)
            self.cli("check", error=True)
            self.cli("finish", error=True)
        self.target.write_text(self.output)
        self.assertEqual(self.cli("check")["verification"]["candidate"], "V2")
        self.assertFalse(self.cli("evidence")["verification"]["would_skip"])

    def test_mode_change_is_not_exact(self):
        self.literal()
        self.start()
        self.target.write_text(self.output)
        self.target.chmod(0o755)
        self.cli("check", error=True)

    def test_extra_scope_blocks_exact(self):
        self.literal()
        self.start()
        self.target.write_text(self.output)
        self.file("unasked.txt", "extra")
        self.cli("check", error=True)
        self.cli("finish", error=True)

    def test_ambiguous_request_ineligible(self):
        self.literal(unless="Do not edit on holidays")
        self.assertEqual(self.start()["verification"]["candidate"], "V2")

    def test_code_or_test_cannot_qualify(self):
        for name in ["src/new.py", "tests/data.txt", "test_fixture.txt", "foo.json"]:
            self.literal(name)
            self.assertNotEqual(self.start()["verification"]["candidate"], "V1")
            self.cli("cancel", "next case")

    def test_policy_disqualifies(self):
        self.literal()
        self.file(
            "knowledge/rules/RULE-1.md",
            "---\nid: RULE-1\ntype: rule\nstatus: active\ntitle: Frozen\npaths: [print.txt]\n---\nDo not change behavior.",
        )
        self.assertNotEqual(
            self.start(plan="Check policy.")["verification"]["candidate"], "V1"
        )

    def test_contract_must_match_external_original(self):
        spec = self.literal()
        spec.write_text(spec.read_text().replace("request_sha256", "bad"))
        self.cli("start", body=self.job, error=True)
        self.literal()
        self.job["request"] += " "
        (self.host / "original").write_text(self.job["request"])
        self.cli("start", body=self.job, error=True)

    def test_bound_inputs_cannot_disappear_or_change_at_acceptance(self):
        spec = self.literal()
        self.start()
        self.target.write_text(self.output)
        q = self.cli("check")
        saved = spec.read_bytes()
        spec.write_text("{}")
        self.cli("decide", body=self.approve(q), error=True)
        spec.write_bytes(saved)
        self.cli("decide", body=self.approve(q))
        self.env.pop("CHIMERA_CONTRACT_FILE")
        self.cli("finish", error=True)

    def test_correction_invalidates_literal(self):
        self.literal()
        self.start()
        self.job["request"] = "Use the new unit instead."
        self.bind(["document"])
        q = self.cli(
            "amend",
            body=dict(
                reason="Correction", request=self.job["request"], supersede=["R1"]
            ),
        )
        self.assertNotEqual(q["verification"]["candidate"], "V1")
        self.assertIn("R2", q["required"])

    def test_host_work_is_additive(self):
        self.bind(["bug", "performance", "privacy"])
        p = self.start(
            route="privacy",
            plan="Test the original and exclusion. Compare measurements.",
        )
        self.assertEqual(p["verification"]["candidate"], "V3")
        self.assertTrue(
            {
                "reproduction",
                "cause",
                "regression",
                "exclusion",
                "baseline",
                "comparison",
            }
            <= set(p["required"])
        )
        self.cli("decide", body=self.approve(p, "one"))
        self.build()
        q = self.cli("check")
        self.assertIn("src/f.py", q["restored"])
        self.cli("witness", "two", "--check", "unit", error=True)
        self.cli("witness", "two", body="from src.f import add\nassert add(2)==4")
        a = self.approve(q, "two")
        del a["findings"]["comparison"]
        self.cli("decide", body=a, error=True)

    def test_weak_regression_blocks_mixed_repair(self):
        p = self.start(route="performance", also=["bug"])
        self.cli("permit", "src/f.py")
        self.file("src/f.py", "def add(x): return x*2\n")
        self.assertIn("restoring", self.cli("check", error=True))
        self.assertIn("cause", p["required"])

    def test_host_product_needs_tasks_regardless_of_route(self):
        self.bind(["product"])
        self.cli(
            "start", body=dict(self.job, route="document", plan="Build it."), error=True
        )

    def test_bound_feature_still_gets_plan_in_shadow(self):
        self.bind(["feature"])
        p = self.start(
            route="feature", plan="Bounded change, preserve callers, check acceptance."
        )
        self.assertEqual((p["verification"]["candidate"], p["status"]), ("V2", "PLAN"))
        self.cli("permit", "src/f.py", error=True)
        self.assertEqual(self.cli("evidence")["verification"]["would_skip"], ["PLAN"])

    def test_risk_or_uncertainty_never_skips_plan(self):
        for label in ["controlled", "uncertain"]:
            self.bind(["document"], label)
            p = self.start(route="document", plan="Resolve impact, check result.")
            self.assertEqual(
                (p["verification"]["candidate"], p["status"]), ("V3", "PLAN")
            )
            self.cli("cancel", "next")

    def test_emergent_dependency_must_be_restored_and_reviewed(self):
        self.start(route="maintenance", owns=["src/**"])
        self.cli("permit", "src/package.json", error=True)
        path = self.file("src/package.json", "{}")
        self.cli("check", error=True)
        data = dict(
            reason="New dependency", risks=["dependency"], plan="Review supplier."
        )
        self.cli("amend", body=data, error=True)
        path.unlink()
        p = self.cli("amend", body=data)
        self.assertEqual((p["verification"]["candidate"], p["status"]), ("V3", "PLAN"))
        self.cli("permit", "src/package.json", error=True)

    def test_host_release_cannot_be_routed_as_maintenance(self):
        self.env["CHIMERA_INTENT"] = "release"
        p = self.start(route="maintenance", plan="Review readiness and authority.")
        self.assertEqual(p["status"], "PLAN")
        self.assertIn("authorization", p["required"])

    def test_incomplete_classification_rejected(self):
        for also in [["discuss"], ["no_such_work"], ["direct"], "bug"]:
            self.cli("start", body=dict(self.job, also=also), error=True)

    def test_original_alone_remains_bound(self):
        self.literal()
        self.env.pop("CHIMERA_CONTRACT_FILE")
        self.start()
        self.target.write_text(self.output)
        q = self.cli("check")
        (self.host / "original").write_text("Cancel change.")
        self.cli("decide", body=self.approve(q), error=True)
        self.cli("finish", error=True)

    def test_new_instruction_does_not_erase_unsuperseded_literal(self):
        self.literal()
        self.start()
        self.job["request"] = "Also preserve permissions."
        self.bind(["document"])
        self.cli(
            "amend", body=dict(reason="New constraint", request=self.job["request"])
        )
        self.target.write_text("Wrong.")
        self.cli("check", error=True)

    def test_work_before_plan_cannot_be_laundered_by_amendment(self):
        p = self.start(
            route="feature", plan="Test the boundary", independent_review="on"
        )
        self.cli("decide", body=self.approve(p, "one"))
        self.cli(
            "amend", body=dict(reason="Scope clarification", plan="Test two boundaries")
        )
        self.file("src/f.py", "def add(x): return x*2")
        self.cli("amend", body=dict(reason="New edit", plan="New proposal"), error=True)

    def test_rejection_retains_skipped_phase_for_audit(self):
        self.literal()
        self.start()
        self.target.write_text(self.output)
        p = self.cli("check")
        self.cli(
            "decide",
            body=self.approve(
                p, verdict="unknown", findings={"R1": "Unresolved scope."}
            ),
        )
        evidence = self.cli("evidence")
        self.assertEqual(evidence["verification"]["candidate"], "V2")
        self.assertEqual(evidence["shadow"][0]["phase"], "REVIEW")
        self.assertEqual(evidence["shadow"][0]["verdict"], "unknown")
        self.cli("finish", error=True)

    def test_approval_cannot_downgrade_after_undo(self):
        self.start(route="document", owns=["src/**"])
        f = self.file("src/auth.py", "")
        self.cli("check", error=True)
        self.assertEqual(self.cli("status")["status"], "ESCALATED")
        f.unlink()
        self.cli("permit", "src/f.py", error=True)
        q = self.cli(
            "amend", body=dict(reason="Risk identified", plan="Protect access.")
        )
        self.assertEqual(q["status"], "PLAN")
        self.assertIn("denied", q["required"])

    def test_existing_host_tasks_can_be_added_during_amendment(self):
        self.start(route="document")
        self.env["CHIMERA_REQUIRE_TASKS"] = "1"
        self.cli("permit", "src/f.py", error=True)
        from test_product import Product

        fixture = Product()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        data = dict(fixture.job, reason="New task scope")
        del data["route"]
        self.assertEqual(self.cli("amend", body=data)["status"], "PLAN")

    def test_critical_policy_requires_plan(self):
        self.literal()
        self.file(
            "knowledge/rules/RULE-1.md",
            "---\nid: RULE-1\ntype: rule\nstatus: active\ntitle: Frozen\ncritical: true\npaths: [print.txt]\n---\nControlled text.",
        )
        self.cli("start", body=self.job, error=True)
        p = self.start(plan="Obtain independent review.")
        self.assertEqual(p["verification"]["candidate"], "V3")
        self.assertEqual(p["status"], "PLAN")

    def test_reviewer_does_not_receive_skip_suggestion(self):
        self.literal()
        self.start()
        self.target.write_text(self.output)
        self.cli("check")
        self.assertNotIn("verification", self.cli("review", "--inspect"))

    def test_project_cannot_supply_trusted_contract(self):
        path = self.literal()
        self.env["CHIMERA_CONTRACT_FILE"] = str(
            self.file("local.json", path.read_text())
        )
        self.cli("start", body=self.job, error=True)
