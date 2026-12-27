"""Count real command launches. A cache entry is never a verdict or an approval."""

import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import yaml
import test_v240
from helpers import FakePlatform, Repo, run_gate
from chimera_engine.policy import Policy
from chimera_engine.records import ChimeraError


class Executions(unittest.TestCase):
    fixture = test_v240.Release
    cli, change, put, focus = fixture.cli, fixture.change, fixture.put, fixture.focus
    decide, inspect, witness = fixture.decide, fixture.inspect, fixture.witness
    record, task, criterion, plan = fixture.record, fixture.task, fixture.criterion, fixture.plan
    software, set_probe, report = fixture.software, fixture.set_probe, fixture.report

    def setUp(self):
        self.fixture.setUp(self)
        self.log = self.root.with_suffix(".calls211")
        self.addCleanup(self.log.unlink, missing_ok=True)
        self.script = f"from pathlib import Path\nwith open({str(self.log)!r},'a') as f: print('ran', file=f)\n"

    def calls(self):
        return len(self.log.read_text().splitlines()) if self.log.exists() else 0

    def setup_check(self, *, extra="", also=None, reviewed=False, reusable=True, **spec):
        self.software()
        self.put("tests/verify-a.py", self.script + extra)
        checks = yaml.safe_load((self.root / "chimera.yml").read_text())["checks"]
        checks["verify-a"].update(reusable=reusable, **spec)
        self.change("chimera.yml", checks={**checks, **(also or {})}, always=list(also or {}))
        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.focus(*(["--review"] if reviewed else []))
        if reviewed:
            self.decide("plan")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")

    def check(self, key="verify-a"):
        return json.loads(self.report.read_text())["checks"][key]

    def test_preview_still_needs_finish_and_two_decisions(self):
        self.setup_check(reviewed=True)
        self.cli("check", "T-A")
        self.assertFalse(self.report.exists())
        self.cli("move", "T-A", "delivered", ok=False)
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertFalse(self.report.with_name("request.json").exists())
        info = self.inspect("result")
        self.decide("result", who="Verifier Bob", info=info, ok=False)
        self.witness(
            "from pathlib import Path\np=Path('src/a.py')\nassert p.read_text()=='value=1'", rev=info["revision"]
        )
        self.decide("result", who="Verifier Bob", info=info)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertEqual(self.calls(), 1)
        self.assertEqual(self.check()["execution"]["reason"], "unchanged")
        self.assertEqual(self.check()["execution"]["source"], "check")
        self.assertEqual(len(self.check()["attempts"]), 1)
        self.cli("move", "T-A", "delivered")

    def test_inputs_including_noncovered_files_and_permissions(self):
        self.put("data", "one")
        mode = (self.root / "data").stat().st_mode
        self.setup_check(extra="assert Path('data').read_text()!='bad'\n")
        for _ in range(2):
            self.cli("check", "T-A")
        self.assertEqual(self.calls(), 1)
        self.put("data", "bad")
        self.cli("check", "T-A", ok=False)
        self.put("data", "two")
        self.cli("check", "T-A")
        (self.root / "data").chmod(0o755)
        self.cli("check", "T-A")
        (self.root / "data").chmod(mode)
        self.put("data", "one")
        self.put("src/a.py", "value=2")
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 5)
        self.assertEqual(self.check()["execution"]["reason"], "inputs_changed")

    def test_program_environment_and_probe_changes(self):
        self.set_probe()
        self.setup_check(env=["TEST_INPUT_211"])
        with patch.dict(os.environ, TEST_INPUT_211="private-one"):
            self.cli("finish", "T-A")
            before = len(self.marker.read_text())
            self.cli("finish", "T-A")
            self.assertEqual(len(self.marker.read_text()) - before, 1)
            self.version.write_text("different")
            self.cli("finish", "T-A")
            self.assertEqual(self.check()["execution"]["reason"], "environment_changed")
            os.environ["TEST_INPUT_211"] = "private-two"
            self.cli("move", "T-A", "delivered", ok=False)
            self.cli("finish", "T-A")
            self.assertEqual(self.calls(), 3)
        self.assertNotIn("private-two", self.report.read_text())

    def test_flaky_or_failed_check_cannot_supply_a_later_pass(self):
        self.setup_check(
            extra=f"raise SystemExit(len(Path({str(self.log)!r}).read_text().splitlines())==1)", retries=1
        )
        self.cli("finish", "T-A", ok=False)
        self.assertEqual(self.check()["state"], "flaky")
        self.cli("finish", "T-A")
        self.assertIn("verify-a", json.loads(self.report.read_text())["unstable"])
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 4)

    def test_parallel_safety_does_not_imply_reuse(self):
        self.setup_check(parallel_safe=True, reusable=False)
        self.cli("check", "T-A")
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 2)
        self.assertEqual(self.check()["execution"]["reason"], "reuse_disabled")

    def test_identical_reusable_aliases_share_execution_but_keep_names(self):
        other = dict(command=[sys.executable, "-B", "tests/verify-a.py"], covers=["src/**"], reusable=True)
        self.setup_check(also={"alias": other})
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 1)
        self.assertEqual(self.check("always/alias")["check"], "alias")
        self.assertEqual(self.check("always/alias")["execution"]["reason"], "shared")
        self.assertEqual(self.check()["execution"]["reason"], "first_run")

    def test_edited_task_must_not_inherit_approval(self):
        self.setup_check(reviewed=True)
        self.cli("finish", "T-A", ok=False)
        info = self.inspect("result")
        self.witness(
            "from pathlib import Path\np=Path('src/a.py')\nassert p.read_text()=='value=1'", rev=info["revision"]
        )
        self.decide("result", who="Verifier Bob", info=info)
        self.put("src/a.py", "value=2")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertEqual(self.calls(), 2)

    @unittest.skipUnless(os.name == "posix", "requires file locking")
    def test_coincident_previews_share_one_success(self):
        self.setup_check(extra="import time\ntime.sleep(.25)\n")
        cmds = [
            subprocess.Popen(
                [sys.executable, str(self.tool), "check", "T-A"],
                cwd=self.root,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            for _ in range(2)
        ]
        for p in cmds:
            output = p.communicate(timeout=10)[0]
            self.assertEqual(p.returncode, 0, output)
        self.assertEqual(self.calls(), 1)

    def test_delivering_a_prerequisite_preserves_dependent_verification(self):
        for tid, name in (("T-A", "guide"), ("T-B", "index")):
            self.change(f"knowledge/{tid}.md", owns=[f"deliverables/{name}.md"], delivery={"ref": "release-1"})
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.cli("finish", "T-A")
        self.cli("start", "T-B")
        self.put("deliverables/index.md", "Book.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.decide("result", who="Birch")
        self.cli("finish", "T-A", "T-B")
        self.put("deliverables/guide.md", "Edited.")
        self.assertIn("run finish T-A T-B", self.cli("move", "T-A", "delivered", ok=False))
        self.put("deliverables/guide.md", "Find.")
        self.cli("move", "T-A", "delivered")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-B", "--handoff"))
        path = self.root / "knowledge/T-A.md"
        delivered = path.read_bytes()
        self.change("knowledge/T-A.md", delivery={"ref": "different"})
        self.cli("move", "T-B", "delivered", ok=False)
        path.write_bytes(delivered)
        self.cli("move", "T-B", "delivered")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-B", "--handoff"))

    def test_github_runs_once_per_gate_never_across_gates(self):
        repo = Repo()
        self.addCleanup(repo.close)
        cmd = [sys.executable, "-B", "tests/count.py"]
        repo.policy(
            lambda p: (p["checks"].update({"bundle-valid": dict(command=cmd)}), p.update(always=["bundle-valid"]))
        )
        repo.write("tests/count.py", self.script)
        ids = ("T-VALIDATOR", "T-SIBLING")
        for tid in ids:
            data = yaml.safe_load(repo.read("tasks/T-VALIDATOR.md").split("---")[1])
            data.update(id=tid, acceptance=[data["acceptance"][0]], status="active", claimed_by="builder-bot")
            repo.write(f"tasks/{tid}.md", "---\n" + yaml.safe_dump(data) + "---\n")
        repo.commit("two active project tasks")
        repo.branch()
        for tid in ids:
            repo.task("status", "verified", tid)
        repo.commit("review")
        for n, mode in enumerate((True, False), 1):
            result = run_gate(repo.root, FakePlatform("builder-bot"), "main", run_checks=True, checks_only=mode)
            self.assertEqual(set(result.verification), {*ids, "always"})
            self.assertEqual(self.calls(), n)
        repo.write("tests/count.py", self.script + "Path('tests/count.py').write_text('raise SystemExit(1)')")
        result = run_gate(repo.root, FakePlatform("builder-bot"), "main", run_checks=True, checks_only=True)
        self.assertIn("changed during", " ".join(result.blocked))

    def test_only_changed_record_is_reparsed_after_each_member(self):
        from chimera_engine import local_work, records
        import contextlib
        import io

        for tid, name in (("T-A", "guide"), ("T-B", "index")):
            self.change(f"knowledge/{tid}.md", owns=[f"deliverables/{name}.md"], depends_on=[])
        self.record("F-EXTRA", type="feature", status="active")
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/guide.md", "Find.")
        self.put("deliverables/index.md", "Book.")
        with (
            patch.object(records, "parse", wraps=records.parse) as parse,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            local_work.finish_many(records.Project(self.root), ["T-A", "T-B"])
        self.assertEqual(sum(call.args[0] == "knowledge/F-EXTRA.md" for call in parse.call_args_list), 1)
        self.assertEqual(sum(call.args[0] == "knowledge/T-B.md" for call in parse.call_args_list), 2)

    def test_malformed_reusable_is_an_error(self):
        for value in (1, "true", None, {}, []):
            with self.subTest(value=value), self.assertRaisesRegex(ChimeraError, "reusable"):
                Policy(dict(version=1, checks={"x": dict(command=["true"], reusable=value)}))

    def test_build_once_recheck_generated_files_on_reuse_and_delivery(self):
        path = self.root / "dist/demo.txt"
        self.put(".gitignore", "dist/\n")
        build = (
            "p=Path('dist/demo.txt')\np.parent.mkdir(exist_ok=True)\np.write_bytes(Path('src/a.py').read_bytes())\n"
        )
        consumer = dict(
            command=[
                sys.executable,
                "-c",
                "import sys; from pathlib import Path; assert Path(sys.argv[1]).read_text()=='value=1'",
                "dist/demo.txt",
            ],
            reusable=True,
        )
        self.setup_check(extra=build, outputs=["dist/demo.txt"], also={"smoke": consumer})
        self.cli("check", "T-A")
        self.cli("finish", "T-A")
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 1)
        self.assertEqual(self.check("always/smoke")["execution"]["reason"], "unchanged")
        for broken in ("tamper", None):
            if broken:
                path.write_text(broken)
            else:
                path.unlink()
            self.cli("move", "T-A", "delivered", ok=False)
            self.cli("finish", "T-A")
            self.assertEqual(path.read_text(), "value=1")
            self.assertEqual(self.check()["execution"]["reason"], "outputs_changed")
        self.assertEqual(self.calls(), 3)
        self.cli("move", "T-A", "delivered")

    def test_missing_build_or_edit_by_consumer_never_passes(self):
        self.put(".gitignore", "dist/\n")
        self.setup_check(
            outputs=["dist/demo.txt"],
            also={
                "rewrite": dict(
                    reusable=False,
                    command=[
                        sys.executable,
                        "-c",
                        "from pathlib import Path; Path('dist').mkdir(exist_ok=True); Path('dist/demo.txt').write_text('2')",
                    ]
                )
            },
        )
        self.assertIn("dist/demo.txt", self.cli("finish", "T-A", ok=False))
        self.put("dist/demo.txt", "1")
        self.assertIn("dist/demo.txt", self.cli("finish", "T-A", ok=False))

    def test_witness_receives_the_measured_build_and_review_binds_its_bytes(self):
        self.put(".gitignore", "dist/\n")
        # Simulate a misdeclared build whose bytes differ when its damaged output is rebuilt.
        self.setup_check(
            reviewed=True,
            outputs=["dist/demo.txt"],
            extra=(
                "p=Path('dist/demo.txt')\np.parent.mkdir(exist_ok=True)\n"
                "p.write_text('other' if p.exists() else 'first')\n"
            ),
        )
        self.cli("finish", "T-A", ok=False)
        info = self.inspect("result")
        trial = "from pathlib import Path\np=Path('dist/demo.txt')\nassert p.read_text()=='first'\np.unlink()"
        self.witness(trial, rev=info["revision"])
        self.decide("result", who="Verifier Bob", info=info)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertEqual(self.calls(), 1)
        self.put("dist/demo.txt", "tampered")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertNotEqual(info["revision"], self.inspect("result")["revision"])

    def test_approval_is_never_a_cache_hit_for_failed_witness(self):
        self.setup_check(reviewed=True)
        self.cli("finish", "T-A", ok=False)
        info = self.inspect("result")
        self.witness("value = 1\nassert value == 2", rev=info["revision"], ok=False)
        self.decide("result", who="Verifier Bob", info=info, ok=False)
        self.cli("finish", "T-A", ok=False)
        self.assertFalse(self.report.with_name("request.json").exists())

    def test_bad_output_contract_rejected(self):
        for outputs in ("x", [], [False], ["."], ["../out"], ["/out"], ["dist/*"], [".chimera/local/key"]):
            with self.subTest(outputs=outputs), self.assertRaisesRegex(ChimeraError, "outputs"):
                Policy(
                    dict(
                        version=1,
                        workflow="local",
                        checks={"build": dict(command=["true"], reusable=True, outputs=outputs)},
                    )
                )

    def test_incomplete_or_modified_cache_reruns(self):
        self.setup_check()
        path = self.report.with_name("runs.json")
        self.cli("check", "T-A")
        path.write_text("{")
        self.cli("check", "T-A")
        path.write_text(path.read_text().replace('"pass"', '"fail"'))
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 3)

    def test_inputs_also_bound_on_status_and_delivery(self):
        self.put("data", "one")
        self.setup_check(extra="assert Path('data').read_text()=='one'")
        self.cli("finish", "T-A")
        self.put("data", "two")
        self.assertNotIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))
        self.cli("move", "T-A", "delivered", ok=False)
        self.assertEqual(self.calls(), 1)

    def test_directory_permissions_are_inputs(self):
        private = self.root / "private"
        self.put("private/data", "unchanged")
        private.chmod(0o700)
        self.setup_check(
            extra="assert Path('private').stat().st_mode & 0o777 == 0o700", covers=["src/a.py", "private/**"]
        )
        self.cli("finish", "T-A")
        private.chmod(0o755)
        self.cli("move", "T-A", "delivered", ok=False)
        self.cli("finish", "T-A", ok=False)
        self.assertEqual(self.calls(), 2)

    def test_unstable_preview_and_mixed_checks(self):
        self.setup_check(extra=f"raise SystemExit(len(Path({str(self.log)!r}).read_text().splitlines())==1)")
        self.cli("check", "T-A", ok=False)
        self.cli("check", "T-A")
        self.cli("finish", "T-A")
        self.assertEqual(self.calls(), 3)

    def test_ignored_input_script_is_not_reused(self):
        self.put(".gitignore", "tests/verify-a.py\n")
        self.setup_check()
        self.cli("check", "T-A")
        self.put("tests/verify-a.py", self.script + "raise SystemExit(1)")
        self.cli("finish", "T-A", ok=False)
        self.assertEqual(self.calls(), 2)

    def test_ignored_script_edit_after_finish_blocks_delivery(self):
        self.put(".gitignore", "tests/verify-a.py\n")
        self.setup_check()
        self.cli("finish", "T-A")
        self.put("tests/verify-a.py", self.script + "raise SystemExit(1)")
        self.cli("move", "T-A", "delivered", ok=False)


class RegressionControls(unittest.TestCase):
    def test_review_uses_the_same_distinct_restoration_controls(self):
        import test_v190

        f = test_v190.Regression()
        f.setUp()
        self.addCleanup(f.doCleanups)
        log = f.root.with_suffix(".control211")
        self.addCleanup(log.unlink, missing_ok=True)
        code = f"""from pathlib import Path
v = [Path('src', f).read_text() for f in ('a', 'b')]
with open({str(log)!r},'a') as log:
    print(*v, file=log)
if 'old' in v:
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""
        f.setup_files({"probe": code}, {"probe": ["src/**"]}, [("probe", f.proof)], start=False)
        checks = yaml.safe_load((f.root / "chimera.yml").read_text())["checks"]
        checks["probe"]["reusable"] = True
        f.change("chimera.yml", checks=checks)
        f.cli("plan", "bug", "T-A", "--review", stdin="Repair both values.")
        f.decide("plan")
        f.cli("start", "T-A")
        f.put("src/a", "new")
        f.put("src/b", "new")
        f.cli("finish", "T-A", ok=False)
        info = f.inspect("result")
        test_v240.Release.witness(
            f,
            "from pathlib import Path\nv=[Path('src',k).read_text() for k in 'ab']\nassert v==['new','new']",
            rev=info["revision"],
        )
        f.decide("result", who="Verifier Bob", info=info)
        self.assertIn("REQUEST VERIFIED", f.cli("finish", "T-A"))
        self.assertCountEqual(log.read_text().splitlines(), ["new new", "new new", "old new", "new old"])
        f.put(".chimera/local/work/T-A/original/src/a", "bad")
        f.cli("finish", "T-A", ok=False)

    @unittest.skipUnless(os.name == "posix", "uses executable permissions")
    def test_replaced_tool_and_removed_permission_in_ignored_directory(self):
        for external in (True, False):
            with self.subTest(external=external):
                f = Executions()
                f.setUp()
                self.addCleanup(f.doCleanups)
                tool = f.root.with_suffix(".tool211") if external else f.root / ".venv/check"
                tool.parent.mkdir(exist_ok=True)
                self.addCleanup(tool.unlink, missing_ok=True)
                tool.write_text("#!/bin/sh\nexit 0\n")
                tool.chmod(0o755)
                f.setup_check(command=[str(tool)])
                f.cli("finish", "T-A")
                if external:
                    before = tool.stat()
                    tool.write_text("#!/bin/sh\nexit 1\n")
                    os.utime(tool, ns=(before.st_atime_ns, before.st_mtime_ns))
                else:
                    tool.chmod(0o644)
                f.cli("move", "T-A", "delivered", ok=False)
                f.cli("finish", "T-A", ok=False)
                self.assertIn(f.check()["state"], ("failing", "invalid"))
