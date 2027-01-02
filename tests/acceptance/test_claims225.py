"""Black-box result tests. The command successfully reports even a bad measurement."""
import json
import os
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(os.environ.get("CHIMERA_TARGET_225", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160

METRIC = {"metric": "latency_ms", "direction": "lower", "condition": "large"}
SAMPLE = dict(before=45, after=33, baseline_condition="large", candidate_condition="large", status="met")


class Claims(unittest.TestCase):
    setUp = test_v160.Gates.setUp
    cli, change, put = test_v160.Gates.cli, test_v160.Gates.change, test_v160.Gates.put
    record, task = test_v160.Gates.record, test_v160.Gates.task
    decide, inspect = test_v160.Gates.decide, test_v160.Gates.inspect

    def setup_claim(self, *, sample=None, report=False, review=False, goal=METRIC, submit=False):
        self.put("check.py", """import json, pathlib
payload = pathlib.Path('deliverables/guide.md').read_text()
print('CHIMERA_COMPARE ' + payload)
""")
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["trial"] = dict(command=[sys.executable, "-B", "check.py"],
                                      covers=["deliverables/guide.md"], reusable=False)
        cfg["independent_review"] = "on" if review else "off"
        self.change("chimera.yml", **cfg)
        outcome = "Report service latency." if report else "Cut latency at the large setting."
        criterion = dict(expect=outcome, method="automated", check="trial", source=["F-A"],
                         lines=[1], proves=["baseline", "comparison"])
        if not report:
            criterion["improve"] = goal
        if submit:
            task = dict(outcome=outcome, owns=["deliverables/guide.md"], acceptance=[criterion])
            self.cli("plan", "performance", "--submit", stdin=json.dumps(dict(request=outcome, tasks=[task])))
            self.cli("start", "TASK-001")
        else:
            self.change("knowledge/T-A.md", outcome=outcome, acceptance=[dict(criterion, id="AC-1")])
            self.cli("plan", "performance", "T-A", stdin=outcome)
            if review:
                self.decide("plan")
            self.cli("start", "T-A")
        self.put("deliverables/guide.md", json.dumps({"latency_ms": SAMPLE if sample is None else sample}))

    def refused(self, sample):
        self.setup_claim(sample=sample)
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("latency_ms", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertFalse((self.root / ".chimera/local/work/T-A/request.json").exists())

    def test_equal_is_not_better_even_if_scorer_labels_it_met(self):
        self.refused(dict(SAMPLE, after=SAMPLE["before"]))

    def test_a_small_regression_is_not_a_gain(self):
        self.refused(dict(SAMPLE, after=46))

    def test_lowering_quality_does_not_count(self):
        self.refused(dict(SAMPLE, candidate_condition="low"))

    def test_both_trials_in_wrong_condition_do_not_count(self):
        self.refused(dict(SAMPLE, baseline_condition="low", candidate_condition="low"))

    def test_inconclusive_is_not_a_pass(self):
        self.refused(dict(SAMPLE, status="unproven"))

    def test_boolean_is_not_a_measurement(self):
        self.refused(dict(SAMPLE, after=False))

    def test_missing_values_must_not_pass(self):
        self.refused({})

    def test_no_result_line(self):
        self.setup_claim()
        self.put("deliverables/guide.md", "no data")
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("latency_ms", out)

    def test_unstable_results_do_not_count(self):
        self.refused(dict(SAMPLE, after=float("nan")))

    def test_adding_a_metric_cannot_bypass_the_locked_plan(self):
        self.setup_claim()
        body = yaml.safe_load((self.root / "knowledge/T-A.md").read_text().split("---")[1])
        extra = dict(body["acceptance"][0], id="AC-2", improve=dict(METRIC, metric="ram"))
        # A changed acceptance contract must not inherit the earlier test's result.
        self.change("knowledge/T-A.md", acceptance=body["acceptance"]+[extra])
        self.assertNotIn("REQUEST VERIFIED", self.cli("finish", "T-A", ok=False))

    def test_real_gain(self):
        self.setup_claim()
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_higher_target_via_submission(self):
        self.setup_claim(goal=dict(METRIC, direction="higher", metric="throughput"), submit=True)
        self.put("deliverables/guide.md", json.dumps({"throughput": dict(SAMPLE, after=56)}))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "TASK-001"))

    def result(self, finding, ok, *, approve=True):
        info = self.inspect("result")
        notes = {k: "Inspected " + k for k in info["required"]}
        notes["comparison"] = finding
        return self.cli("review", "result", "T-A", "--by", "Verifier Ash", "--revision", info["revision"],
                        "--approve" if approve else "--reject", stdin=json.dumps(notes), ok=ok)

    def test_an_unstructured_doubt_cannot_approve_an_obligation(self):
        self.setup_claim(review=True)
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.result("Required gain remains unproven. No consistent slowdown.", False)

    def test_review_requires_evidence_per_comparison(self):
        self.setup_claim(review=True)
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        def note(status):
            return {"T-A/AC-1": dict(status=status, evidence="trial recorded 45 to 33 ms at large.")}
        self.result(note("unproven"), False)
        self.result(note("unmet"), False)
        self.result({"T-A/AC-2": note("met")["T-A/AC-1"]}, False)
        self.result({"T-A/AC-1": dict(status="met", evidence="")}, False)
        self.result(note("met"), True)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_uncertainty_can_be_recorded_as_a_blocker(self):
        self.setup_claim(review=True)
        self.cli("finish", "T-A", ok=False)
        self.result({"T-A/AC-1": dict(status="unproven", evidence="No large fixture.")}, True, approve=False)
        self.assertNotIn("REQUEST VERIFIED", self.cli("finish", "T-A", ok=False))

    def test_reporting_a_tie_is_valid_when_only_measurement_requested(self):
        self.setup_claim(report=True, sample=dict(SAMPLE, after=45))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))


if __name__ == "__main__":
    unittest.main()
