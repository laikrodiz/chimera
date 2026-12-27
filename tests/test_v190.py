"""Public CLI regression contracts. All review decisions here are fixtures."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import test_v160


class Regression(unittest.TestCase):
    setUp = test_v160.Gates.setUp
    cli = test_v160.Gates.cli
    record = test_v160.Gates.record
    task = test_v160.Gates.task
    change = test_v160.Gates.change
    put = test_v160.Gates.put
    inspect = test_v160.Gates.inspect
    decide = test_v160.Gates.decide
    bug = test_v160.Gates.bug
    focus = test_v160.Gates.focus

    def report(self):
        return json.loads((self.root / ".chimera/local/work/T-A/finish.json").read_text())

    def setup_files(self, scripts, checks, criteria, *, review=False, retries=0, start=True):
        self.change("chimera.yml", coverage={"code_requires_command_check": True},
                    checks={k: dict(command=[sys.executable, f"tests/{k}.py"], covers=v,
                                    retries=retries, reusable=False) for k, v in checks.items()}, always=list(checks))
        self.change("knowledge/T-A.md", owns=["src/**", "out/**", "tests/**"],
                    acceptance=[dict(id=f"AC-{i}", method="automated", source=["F-A"],
                                     expect=f"Check {key}", check=key, lines=[1], proves=proof)
                                for i, (key, proof) in enumerate(criteria, 1)])
        for k, body in scripts.items():
            self.put(f"tests/{k}.py", body)
        self.put("src/a", "old")
        self.put("src/b", "old")
        if start:
            self.cli("plan", "bug", "T-A", *(["--review"] if review else []), stdin="Repair both values.")
            if review:
                self.decide("plan")
            self.cli("start", "T-A")
            self.put("src/a", "new")
            self.put("src/b", "new")

    proof = ["reproduction", "cause", "regression"]

    def test_generic_exit_one_is_not_behavior_evidence(self):
        self.bug("import runpy\nassert runpy.run_path('src/sum.py')['result'] == 2\n")
        self.assertIn("CHIMERA_REGRESSION", self.cli("finish", "T-A", ok=False))
        self.assertEqual(self.report()["result"], "unverified")

    def test_bundle_drift_without_a_behavior_defect_is_not_a_regression(self):
        self.setup_files({"bundle": """from pathlib import Path
assert Path('src/a').read_bytes() == Path('out/export').read_bytes()
assert Path('src/b').read_bytes() == Path('out/export').read_bytes()
"""}, {"bundle": ["src/**", "out/**"]}, [("bundle", self.proof)])
        self.put("out/export", "new")
        self.assertIn("CHIMERA_REGRESSION", self.cli("finish", "T-A", ok=False))

    def test_failures_must_name_the_right_criterion_and_be_stable(self):
        for line, status in [("CHIMERA_REGRESSION AC-2", 1), ("CHIMERA_REGRESSION AC-1", 2),
                             ("CHIMERA_INTEGRITY AC-1", 1), ("note CHIMERA_REGRESSION AC-1", 1),
                             ("CHIMERA_REGRESSION AC-1\nunrelated failure", 1)]:
            with self.subTest(line=line, status=status):
                self.setUp()
                self.bug("import runpy, sys\nif runpy.run_path('src/sum.py')['result'] == 1:\n"
                         f"    print({line!r}); sys.exit({status})\n")
                self.cli("finish", "T-A", ok=False)

    def test_unconditional_marker_cannot_pass_the_control(self):
        self.bug("import runpy\nprint('CHIMERA_REGRESSION AC-1')\n"
                 "raise SystemExit(runpy.run_path('src/sum.py')['result'] == 1)\n")
        self.cli("finish", "T-A", ok=False)

    def test_each_file_is_probed_but_clean_control_runs_once_per_finish(self):
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td) / "runs"
            self.setup_files({"probe": f"""from pathlib import Path
v = [Path('src', f).read_text() for f in ('a', 'b')]
with open({str(audit)!r},'a') as log:
    print(*v, file=log)
if 'old' in v:
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""}, {"probe": ["src/**"]}, [("probe", self.proof)])
            for count in (1, 2):
                out = self.cli("finish", "T-A")
                self.assertIn("REQUEST VERIFIED", out)
                self.assertIn("project checks", out)
                lines = audit.read_text().splitlines()
                self.assertEqual(lines.count("new new"), 2 * count)
                self.assertEqual(lines.count("old new"), count)
                self.assertEqual(lines.count("new old"), count)
                self.assertEqual(set(self.report()["restored"]), {"src/a", "src/b"})

    def test_one_good_target_cannot_hide_a_second_undetected_change(self):
        self.setup_files({"probe": """from pathlib import Path
if Path('src/a').read_text() == 'old':
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""}, {"probe": ["src/**"]}, [("probe", self.proof)])
        self.assertIn("src/b", self.cli("finish", "T-A", ok=False))

    def test_integrity_is_separate_and_visible_to_review(self):
        self.setup_files({
            "values": """from pathlib import Path
if any(Path('src', f).read_text() == 'old' for f in ('a','b')):
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
""", "archive": """from pathlib import Path
if not Path('out/export').exists():
    print('CHIMERA_INTEGRITY AC-2')
    raise SystemExit(1)
"""}, {"values": ["src/**"], "archive": ["out/**"]},
                         [("values", self.proof), ("archive", ["integrity"])], review=True)
        self.put("out/export", "new")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        info = self.inspect("result")["inspection"]["results"]["T-A"]
        self.assertEqual(info["proof"]["AC-1"], ["src/a", "src/b"])
        self.assertEqual(info["proof"]["AC-2"], ["out/export"])
        self.assertNotIn("attempts", json.dumps(info))
        self.assertEqual(self.report()["restored"]["out/export"]["kind"], "integrity")
        self.assertEqual(self.report()["restored"]["src/a"]["kind"], "regression")

    def test_missing_regression_proof_blocks_integrity_only(self):
        self.setup_files({"behavior": "pass", "bundle": """from pathlib import Path
if any(Path('src', f).read_text() == 'old' for f in ('a','b')):
    print('CHIMERA_INTEGRITY AC-2')
    raise SystemExit(1)
"""}, {"behavior": ["src/**"], "bundle": ["src/**"]},
                         [("behavior", self.proof), ("bundle", ["integrity"])])
        self.assertIn("AC-1", self.cli("finish", "T-A", ok=False))

    def test_isolated_control_failure_is_not_reused(self):
        self.bug(f"from pathlib import Path\nif Path.cwd() != Path({str(self.root.resolve())!r}):\n"
                 "    print('CHIMERA_REGRESSION AC-1'); raise SystemExit(1)\n")
        self.assertIn("isolated", self.cli("finish", "T-A", ok=False))

    def test_flaky_probe_cannot_count_as_caught(self):
        self.setup_files({"probe": """from pathlib import Path
if 'old' in [Path('src', f).read_text() for f in ('a','b')] and not Path('second').exists():
    Path('second').touch()
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""}, {"probe": ["src/**"]}, [("probe", self.proof)], retries=1)
        self.cli("finish", "T-A", ok=False)

    def test_deleted_original_restored_and_tampering_detected(self):
        self.bug("from pathlib import Path\np = Path('src/sum.py')\n"
                 "if p.exists():\n    print('CHIMERA_REGRESSION AC-1'); raise SystemExit(1)\n")
        (self.root / "src/sum.py").unlink()
        self.cli("finish", "T-A")
        self.put(".chimera/local/work/T-A/original/src/sum.py", "changed")
        self.assertIn("original input changed", self.cli("finish", "T-A", ok=False))

    def test_automated_check_cannot_claim_a_live_trial(self):
        self.change("knowledge/T-A.md", acceptance=[dict(
            id="AC-1", method="automated", check="no-placeholders", source=["F-A"],
            expect="Check deployed behavior", lines=[1], proves=["live"])])
        self.assertIn("manual", self.focus(ok=False))

    def test_plan_points_to_checks_without_repeating_test_bodies(self):
        self.put("tests/check.py", "print('private fixture contents')")
        self.change("knowledge/T-A.md", owns=["deliverables/**", "tests/check.py"])
        self.put("tests/unrelated.py", "pass")
        self.focus("--review")
        packet = self.inspect("plan")
        self.assertIn("tests/check.py", packet["inspection"]["test_files"])
        self.assertNotIn("tests/unrelated.py", json.dumps(packet))
        self.assertNotIn("private fixture contents", json.dumps(packet))
        self.assertIn("omitted", packet["instructions"])
        self.assertIn("scope", packet["required"])


    def test_live_trial_uses_existing_observation_gate_and_expires(self):
        self.change("knowledge/T-A.md", acceptance=[
            dict(id="AC-1", method="automated", check="no-placeholders", source=["F-A"],
                 expect="No draft notes", lines=[1]),
            dict(id="AC-2", method="manual", role="product-owner", source=["F-A"],
                 expect="Confirm in the target application.", lines=[1], proves=["live"])])
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        self.cli("finish", "T-A", ok=False)
        self.cli("observe", "T-A", "AC-2", "pass", "Saw it", "--by", "Lead", ok=False)
        self.cli("observe", "T-A", "AC-2", "pass", "Synthetic owner fixture", "--by", "Casey")
        self.assertIn("live observations: T-A/AC-2", self.cli("finish", "T-A"))
        self.put("deliverables/guide.md", "Different revision.")
        self.assertNotIn("REQUEST VERIFIED", self.cli("finish", "T-A", ok=False))

    def test_multi_check_isolation_and_disjoint_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td) / "runs"
            prefix = f"""from pathlib import Path
assert not Path('from-control').exists()
"""
            def script(name, cid):
                return prefix + f"""
if Path('src/{name}').read_text() == 'old':
    print('CHIMERA_REGRESSION {cid}')
    raise SystemExit(1)
if Path.cwd() != Path({str(self.root.resolve())!r}):
    with open({str(audit)!r},'a') as log: print('{name}',file=log)
    Path('from-control').touch()
"""
            self.setup_files({"one": script("a", "AC-1"), "two": script("b", "AC-2")},
                             {"one": ["src/a"], "two": ["src/b"]},
                             [("one", self.proof), ("two", ["regression"])])
            self.cli("finish", "T-A")
            self.assertCountEqual(audit.read_text().splitlines(), ["a", "b"])
            self.assertFalse((self.root / "from-control").exists())

    def test_retries_must_agree_on_the_failure_signal(self):
        self.setup_files({"probe": """from pathlib import Path
if any(Path('src', f).read_text() == 'old' for f in ('a','b')):
    print('CHIMERA_REGRESSION AC-1' if not Path('retry').exists() else 'other failure')
    Path('retry').touch()
    raise SystemExit(1)
"""}, {"probe": ["src/**"]}, [("probe", self.proof)], retries=1)
        self.cli("finish", "T-A", ok=False)

    def test_approval_is_bound_to_the_actual_failure_mapping(self):
        self.setup_files({"probe": """from pathlib import Path
if any(Path('src', f).read_text() == 'old' for f in ('a','b')):
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""}, {"probe": ["src/**"]}, [("probe", self.proof)], review=True)
        self.cli("finish", "T-A", ok=False)
        packet = self.inspect("result")
        self.assertEqual(packet["inspection"]["changed"], ["src/a", "src/b"])
        self.cli("witness", "T-A", "--by", "Verifier Casey", "--revision", packet["revision"],
                 stdin="from pathlib import Path\nassert Path('src/a').read_text() == 'new'")
        self.decide("result", who="Verifier Casey", info=packet)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        report = self.report()
        report["restored"]["src/a"]["criterion"] = "AC-2"
        self.put(".chimera/local/work/T-A/finish.json", json.dumps(report))
        self.assertNotEqual(self.inspect("result")["revision"], packet["revision"])

    def test_multiple_criteria_on_one_file_need_separate_proof(self):
        def probe(n):
            return f"""from pathlib import Path
if Path('src/a').read_text() == 'old':
    print('CHIMERA_REGRESSION AC-{n}')
    raise SystemExit(1)
"""
        self.setup_files({"one": probe(1), "two": probe(2)}, {"one": ["src/**"], "two": ["src/**"]},
                         [("one", self.proof), ("two", ["regression"])], review=True)
        self.put("src/b", "old")
        self.cli("finish", "T-A", ok=False)
        self.assertEqual(self.inspect("result")["inspection"]["results"]["T-A"]["proof"],
                         {"AC-1": ["src/a"], "AC-2": ["src/a"]})

    def test_reject_ambiguous_proof_at_plan_time(self):
        self.setup_files({"probe": "pass"}, {"probe": ["src/**"]},
                         [("probe", [*self.proof, "integrity"])], start=False)
        self.assertIn("separate", self.cli("plan", "bug", "T-A", stdin="Repair both.", ok=False))

    def test_mixed_workflows_and_handoffs_have_one_source_of_truth(self):
        references = self.root / ".agents/skills/chimera/references"
        plan = (references / "plan.md").read_text()
        cli = (references / "cli.md").read_text()
        for text in ("parent", "link", "proves: [live]", "regression"):
            self.assertIn(text, plan)
        for text in ("CHIMERA_REGRESSION", "CHIMERA_INTEGRITY", "test_files", "changed"):
            self.assertIn(text, cli)
        self.assertIn("omitted", cli)


    def test_old_code_cannot_supply_a_generic_error_for_another_check(self):
        self.setup_files({"behavior": """from pathlib import Path
if Path('src/a').read_text() == 'old':
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
if Path('src/b').read_text() == 'old':
    raise ImportError("bad setup")
""", "bundle": """from pathlib import Path
if Path('src/b').read_text() == 'old':
    print('CHIMERA_INTEGRITY AC-2')
    raise SystemExit(1)
"""}, {"behavior": ["src/**"], "bundle": ["src/b"]},
                         [("behavior", self.proof), ("bundle", ["integrity"])])
        self.assertIn("behavior", self.cli("finish", "T-A", ok=False))

    def test_aliased_integrity_and_behavior_commands_rejected(self):
        self.setup_files({"probe": "pass"}, {"probe": ["src/**"]},
                         [("probe", self.proof), ("probe", ["integrity"])], start=False)
        self.assertIn("separate", self.cli("plan", "bug", "T-A", stdin="Repair both.", ok=False))

    def test_clean_marker_followed_by_text_is_not_clean(self):
        self.bug("import runpy\nprint('CHIMERA_REGRESSION AC-1')\n"
                 "if runpy.run_path('src/sum.py')['result'] == 1: raise SystemExit(1)\nprint('ok' * 1000)\n")
        self.cli("finish", "T-A", ok=False)

    def test_bad_signal_on_one_restoration_does_not_count_for_another(self):
        self.bug("import runpy\nif runpy.run_path('src/sum.py')['result'] == 1:\n"
                 "    print('CHIMERA_REGRESSION AC-2'); print('CHIMERA_REGRESSION AC-1'); raise SystemExit(1)\n")
        self.cli("finish", "T-A", ok=False)
