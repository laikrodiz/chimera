"""Black box tests for actual omissions under a pinned external contract."""

import hashlib
import json
import unittest

import test_selective


class Active(unittest.TestCase):
    setUp = test_selective.Selective.setUp
    cli = test_selective.Selective.cli
    file = test_selective.Selective.file
    start = test_selective.Selective.start
    literal = test_selective.Selective.literal
    bind = test_selective.Selective.bind
    approve = test_selective.Selective.approve

    def prepare(self, audit=False, impact="bounded", pin=True, work=None):
        path = self.bind(work or [self.job["route"]], impact)
        if pin:
            self.cli("init", "--upgrade", "--host-contract", str(path))
        data = self.cli(
            "prepare",
            body=dict(
                work=work or [self.job["route"]],
                impact=impact,
                scope=self.job["owns"],
                audit=audit,
            ),
        )
        path.write_text(json.dumps(data))
        return path

    def feature(self, **kw):
        self.job = dict(
            request="Add a total function. Include tests.",
            route="feature",
            owns=["src/totals.py", "tests/test_totals.py"],
            plan="New independent module and test for signed integers.",
        )
        return self.prepare(**kw)

    def changes(self):
        self.file("src/totals.py", "def total(xs):return sum(xs)\n")
        self.file(
            "tests/test_totals.py",
            "import unittest\nfrom src.totals import total\nclass T(unittest.TestCase):\n def test_total(self): self.assertEqual(total([3,-1]),2)\n",
        )

    def test_exact_omits_result_and_can_finish(self):
        self.literal()
        self.prepare()
        self.assertEqual(self.start()["verification"]["enforced"], "V1")
        self.target.write_text(self.output)
        self.assertEqual(self.cli("check", "--short")["status"], "AUTO_VERIFIED")
        self.assertEqual(self.cli("finish")["verification"]["skipped"], ["REVIEW"])
        self.assertNotIn("next", self.cli("finish", "--short"))
        e = self.cli("evidence")
        self.assertFalse(e["decisions"])
        self.assertFalse(e["witnesses"])
        self.assertTrue(e["proof"]["exact"])
        self.cli("review", error=True)
        self.target.write_text(self.output.rstrip())
        self.cli("finish", error=True)
        self.cli("check", error=True)

    def test_feature_keeps_original_plan_and_result_witness(self):
        self.feature()
        p = self.start()
        self.assertEqual(p["status"], "BUILD")
        self.assertTrue(p["plan"])
        self.assertEqual(p["verification"]["skipped"], ["PLAN"])
        self.changes()
        q = self.cli("check")
        self.assertEqual(q["status"], "REVIEW")
        self.cli("finish", error=True)
        self.cli("decide", body=self.approve(q), error=True)
        self.cli(
            "witness",
            "external",
            body="from src.totals import total\nassert total([])==0",
        )
        self.cli("decide", body=self.approve(q))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")
        self.assertEqual(list(self.cli("evidence")["decisions"]), ["REVIEW"])

    def test_cannot_omit_plan_text_or_change_scope(self):
        self.feature()
        for change in (
            dict(plan=""),
            dict(owns=["src/**"]),
            dict(owns=["src/totals.py"]),
            dict(owns=self.job["owns"] + ["src/x.py"]),
        ):
            self.cli("start", body=dict(self.job, **change), error=True)
        self.assertEqual(self.start(risks=["migration"])["status"], "PLAN")

    def test_failed_or_wrong_literal_requires_review_after_repair(self):
        self.literal()
        self.prepare()
        self.start()
        self.target.write_text(self.output + " ")
        self.cli("check", error=True)
        self.target.write_text(self.output)
        self.assertEqual(self.cli("check")["status"], "REVIEW")
        self.cli("finish", error=True)

    def test_project_command_failure_blocks_automatic(self):
        self.literal()
        self.file("tests/test_bad.py", "raise ValueError('bad')\n")
        self.prepare()
        self.start()
        self.target.write_text(self.output)
        self.cli("check", error=True)
        self.cli("finish", error=True)

    def test_no_unpinned_activation(self):
        self.literal()
        self.prepare(pin=False)
        self.cli("start", body=self.job, error=True)

    def test_host_files_and_baseline_are_fixed(self):
        self.literal()
        p = self.prepare()
        self.file("unrelated.txt", "drift")
        self.cli("start", body=self.job, error=True)
        (self.root / "unrelated.txt").unlink()
        self.start()
        self.target.write_text(self.output)
        self.cli("check")
        other = self.host / "substitute"
        other.write_bytes(p.read_bytes())
        self.env["CHIMERA_CONTRACT_FILE"] = str(other)
        self.cli("finish", error=True)
        self.env.pop("CHIMERA_CONTRACT_FILE")
        self.cli("finish", error=True)

    def test_forced_audit_and_legacy_behavior(self):
        self.literal()
        self.prepare(audit=True)
        self.start()
        self.target.write_text(self.output)
        self.assertEqual(self.cli("check")["status"], "REVIEW")
        self.cli("finish", error=True)

    def test_feature_audit(self):
        self.feature(audit=True)
        self.assertEqual(self.start()["status"], "PLAN")

    def test_automatic_audit_cannot_be_disabled(self):
        self.literal()
        for i in range(500):
            data = json.loads(self.job["request"])
            data["after"] = str(i)
            msg = json.dumps(data)
            if int(hashlib.sha256(msg.encode()).hexdigest(), 16) % 10 == 0:
                self.job["request"] = msg
                break
        self.prepare()
        self.start()
        self.target.write_text(str(i))
        self.assertEqual(self.cli("check")["status"], "REVIEW")

    def test_existing_code_keeps_plan(self):
        self.file("src/totals.py", "# Preserve callers\n")
        self.feature()
        self.assertEqual(self.start()["status"], "PLAN")

    def test_high_risk_and_uncertainty(self):
        self.feature(impact="uncertain")
        self.assertEqual(self.start()["status"], "PLAN")
        self.cli("cancel", "new case")
        self.feature(work=["feature", "privacy"])
        self.assertEqual(self.start()["status"], "PLAN")

    def test_missing_files_fail_before_result_review(self):
        self.feature()
        self.start()
        self.file("src/totals.py", "def total(xs):return sum(xs)\n")
        self.cli("check", error=True)
        self.cli("finish", error=True)

    def test_amending_scope_revokes_reduction(self):
        self.feature()
        self.start()
        self.cli(
            "amend", body=dict(reason="New caller", owns=["src/caller.py"]), error=True
        )
        self.assertEqual(
            self.cli("amend", body=dict(reason="New risk", risks=["auth"]))["status"],
            "PLAN",
        )

    def test_critical_route_cannot_be_relabeled(self):
        self.feature(work=["product"])
        self.cli("start", body=self.job, error=True)

    def test_bad_witness_never_counts(self):
        self.feature()
        self.start()
        self.changes()
        self.cli("check")
        self.cli(
            "witness",
            "external",
            body="from src.totals import total\nassert total([])==8",
            error=True,
        )
        self.cli("finish", error=True)

    def test_disallow_project_host_pin(self):
        self.cli(
            "init",
            "--upgrade",
            "--host-contract",
            str(self.root / "untrusted.json"),
            error=True,
        )

    def test_on_overrides_automatic_proof_but_preserves_exact_bytes(self):
        self.literal()
        self.prepare()
        p = self.start(independent_review="on", plan="Check the exact replacement.")
        self.assertEqual(p["status"], "PLAN")
        self.cli("decide", body=self.approve(p, "planner"))
        self.target.write_text(self.output + "extra")
        self.cli("check", error=True)
        self.target.write_text(self.output)
        self.assertEqual(self.cli("check")["status"], "REVIEW")
        self.cli("finish", error=True)

    def test_off_cannot_override_a_host_audit(self):
        p = self.root / "chimera.yml"
        p.write_text(
            p.read_text().replace("independent_review: auto", "independent_review: off")
        )
        self.feature(audit=True)
        self.assertEqual(self.start()["status"], "PLAN")
