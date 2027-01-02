"""Result evidence, late measurement drift and the installed skill contract."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import test_claims225 as claims
from test_restore225 import run

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))


def install():
    import product_skills
    import release
    data = json.loads((ROOT / "docs/trials2261.json").read_text())
    with tempfile.TemporaryDirectory() as td:
        home = Path(td).resolve()
        release.invoke(home, home, ROOT / "tools/chimera.py", "update", "--install")
        if (release.VERSION != data["version"]
                or product_skills.installed_identity(home / ".agents/skills") != data["builds"]["final"]):
            print("CHIMERA_INTEGRITY AC-2")
            raise SystemExit(1)


def verdict():
    case = claims.Claims()
    try:
        case.setUp()
        case.setup_claim(review=True)
        case.assertIn("review result", case.cli("finish", "T-A", ok=False))
        packet = case.inspect("result")
        notes = {k: "Inspected " + k for k in packet["required"]}
        notes["comparison"] = "Improvement has not been demonstrated."
        rc, out = run(case, "review", "result", "T-A", "--by", "Verifier Olive", "--revision",
                      packet["revision"], "--approve", data=json.dumps(notes))
        if rc == 0 and "result approved" in out:
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
        case.assertNotEqual(rc, 0)
        case.assertIn("comparison", out)
    finally:
        case.doCleanups()


class MoreClaims(unittest.TestCase):
    def setUp(self):
        self.case = claims.Claims()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_bad_evidence_or_duplicate_findings(self):
        g = self.case
        g.setup_claim(review=True)
        g.cli("finish", "T-A", ok=False)
        packet = g.inspect("result")
        self.assertEqual(packet["comparison"], {"T-A/AC-1": "trial"})
        for value in (" ", "trial", "wishful thinking", "nontrial", "unassessed: trial skipped", "trial-v2 passed"):
            g.result({"T-A/AC-1": dict(status="met", evidence=value)}, False)
        notes = {k: "Observed " + k for k in packet["required"]}
        notes["comparison"] = {"T-A/AC-1": dict(status="met", evidence="trial shows 45 to 33 ms")}
        bad = json.dumps(notes).replace('"status": "met"', '"status": "unmet", "status": "met"')
        self.assertIn("duplicate", g.cli("review", "result", "T-A", "--approve", "--by", "Verifier Pine",
                                        "--revision", packet["revision"], stdin=bad, ok=False))
        g.result(notes["comparison"], True)
        receipt = g.root / ".chimera/local/work/T-A/review-result.json"
        self.assertEqual(json.loads(receipt.read_text())["outcomes"], {"T-A/AC-1":"met"})

    def test_duplicate_measurements_fail_even_across_a_long_log(self):
        g = self.case
        g.setup_claim()
        valid = json.dumps({"latency_ms": claims.SAMPLE})
        g.put("deliverables/guide.md", '{}\n' + 'x'*2000 + '\nCHIMERA_COMPARE ' + valid)
        self.assertIn("latency_ms", g.cli("finish", "T-A", ok=False))

    def test_log_separators_cannot_hide_a_contradictory_outcome(self):
        from chimera_engine.verify import run_once
        valid = "CHIMERA_COMPARE " + json.dumps({"latency_ms": claims.SAMPLE})
        for raw in ("CHIMERA_COMPARE {}\r"+valid, "CHIMERA_COMPARE {}\f"+valid,
                    "rejected sample: "+valid+" "*(1499-len(valid))):
            a = run_once(self.case.root, {"command":[sys.executable, "-c", f"print({raw!r})"]})
            self.assertIn("Invalid or multiple", a.tail)

    def test_contradictory_values_do_not_hide_in_the_same_object(self):
        g = self.case
        g.setup_claim()
        raw = json.dumps({"latency_ms": claims.SAMPLE}).replace('"after": 33', '"after": 50, "after": 33')
        g.put("deliverables/guide.md", raw)
        self.assertIn("latency_ms", g.cli("finish", "T-A", ok=False))

    def test_fresh_comparison_after_approval_can_revoke_a_gain(self):
        g = self.case
        with tempfile.TemporaryDirectory() as td:
            sample = Path(td)/"measurement"
            sample.write_text(json.dumps({"latency_ms": claims.SAMPLE}))
            put = g.put
            def write(rel, body):
                if rel == "check.py":
                    body = body.replace("'deliverables/guide.md'", repr(str(sample)))
                put(rel, body)
            g.put = write
            g.setup_claim(review=True)
            self.assertIn("review result", g.cli("finish", "T-A", ok=False))
            g.result({"T-A/AC-1": dict(status="met", evidence="trial observed 45 to 33 ms")}, True)
            sample.write_text(json.dumps({"latency_ms": dict(claims.SAMPLE, after=45)}))
            out = g.cli("finish", "T-A", ok=False)
            self.assertIn("latency_ms", out)
            self.assertNotIn("REQUEST VERIFIED", out)
            self.assertFalse((g.root / ".chimera/local/work/T-A/request.json").exists())


if __name__ == "__main__":
    if sys.argv[1:] == ["verdict"]:
        verdict()
    elif sys.argv[1:] == ["install"]:
        install()
    else:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(MoreClaims)
        suite.addTests(claims.Claims(name) for name in (
            "test_an_unstructured_doubt_cannot_approve_an_obligation",
            "test_review_requires_evidence_per_comparison",
            "test_uncertainty_can_be_recorded_as_a_blocker"))
        sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
