"""Public regressions for local acceptance. All observations and reviewers are fixtures."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
import test_v260
from chimera_engine import local_work, records


class Acceptance(unittest.TestCase):
    fixture = test_v260.Amendments
    setUp, put, change = fixture.setUp, fixture.put, fixture.change
    cli, record, task, plan = fixture.cli, fixture.record, fixture.task, fixture.plan
    focus, decide, inspect = fixture.focus, fixture.decide, fixture.inspect
    folder, saved, split = fixture.folder, fixture.saved, fixture.split
    software, criterion = fixture.software, fixture.criterion
    pair = ("T-A", "T-B")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=t@example.invalid",
                        *args], cwd=self.root, check=True, capture_output=True)

    def commit(self):
        if not (self.root / ".git").exists():
            self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "reference")

    def policy(self):
        return yaml.safe_load((self.root / "chimera.yml").read_text())

    def start(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1\n")

    def test_lead_can_avoid_duplicate_work_from_the_selected_sections(self):
        refs = self.root / ".agents/skills/chimera/references"

        def section(name, heading):
            return (refs / (name + ".md")).read_text().split("## " + heading + "\n")[1].split("\n## ")[0]

        for guide in (section("build", "implement"), section("plan", "decompose")):
            with self.subTest(guide=guide[:20]):
                self.assertIn("cli.md#scratch", guide)
                self.assertIn("finish", guide)
        rolling = section("cli", "Rolling work")
        for term in ("REQUEST VERIFIED", "Storage kept", "worktree"):
            self.assertIn(term, rolling)
        release = section("deliver", "release")
        for term in ("finish", "rebuild", "digest", "live", "permission"):
            self.assertIn(term, release)

    def test_collection_to_review_without_extra_checks_or_workspace(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["reusable"] = True
        self.change("chimera.yml", checks=checks)
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/a.py')['value'] == 1\n")
        self.focus("--review")
        self.decide("plan")
        assignment = json.loads(self.cli("wave", "--prepare", "T-A").splitlines()[0])["T-A"]
        root = Path(assignment["root"])
        with self.subTest(role="engineer"):
            brief = assignment["brief"]
            for term in ("focused", "collect", ".chimera/local/scratch/", "stop"):
                self.assertIn(term, brief.lower())
        self.put(root / "src/a.py", "value=1\n")
        self.put(root / ".chimera/local/scratch/build.log", "diagnostics")
        self.assertIn("review result", self.cli("collect", "T-A", ok=False))
        self.assertTrue(root.exists())
        packet = self.inspect("result")
        with self.subTest(role="verifier"):
            self.assertRegex(packet["instructions"], r"witness [^.]*independent trial")
            self.assertIn("doubt", packet["instructions"])
        self.decide("result", "Cedar", ok=False)
        self.cli("witness", "T-A", "--by", "Cedar", "--revision", packet["revision"],
                 stdin="from runpy import run_path\nvalue = run_path('src/a.py')['value']\nassert type(value) is int and value == 1")
        self.decide("result", "Cedar")
        done = self.cli("finish", "T-A")
        self.assertIn("0 run · 1 reused", done)
        self.assertIn("REQUEST VERIFIED", done)
        self.assertFalse(root.exists())

    def test_exclusion_cannot_hide_unowned_change(self):
        self.software()
        self.start()
        self.put("src/outside.py", "value=2")
        self.cli("finish", "T-A", ok=False)
        self.change("chimera.yml", artifacts={"exclude": ["src/outside.py"]})
        self.cli("finish", "T-A", ok=False)

    def test_new_exclusion_cannot_skip_second_restoration(self):
        self.software()
        self.put("src/a.py", "value=0")
        self.put("src/b.py", "value=0")
        self.change("knowledge/T-A.md", owns=["src/**"],
                    acceptance=[self.criterion(proves=["cause", "reproduction", "regression"])])
        self.put("tests/verify-a.py", self.replay)
        self.cli("plan", "bug", "T-A", stdin="Correct the counters.")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.put("src/b.py", "value=1")
        self.change("chimera.yml", artifacts={"exclude": ["src/b.py"]})
        self.cli("finish", "T-A", ok=False)

    def direct(self):
        self.software()
        self.put("src/a.py", "value=1")
        self.change("chimera.yml", always=["verify-a"])
        self.commit()

    def test_direct_does_not_weaken_committed_policy(self):
        self.direct()
        cfg = self.policy()
        cfg.pop("planning")
        cfg.update(independent_review="off", artifacts={"exclude": ["src/**", "tests/**"]})
        self.put("chimera.yml", yaml.safe_dump(cfg))
        self.put("src/a.py", "value=2")
        self.put("tests/verify-a.py", "pass")
        self.cli("finish", ok=False)

    def test_clean_git_does_not_claim_scope(self):
        self.direct()
        report = self.cli("finish")
        self.assertIn("no changes assessed", report)
        self.assertNotIn("gaps: none", report)
        self.assertNotIn("VERIFIED", report)

    def test_direct_test_edits_require_plan(self):
        self.direct()
        self.put("tests/verify-a.py", "pass")
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"].append("tests/**")
        self.change("chimera.yml", checks=checks)
        self.commit()
        self.put("tests/verify-a.py", "assert True")
        self.cli("finish", ok=False)

    def test_quick_component_edit_but_not_feature_edit(self):
        self.record("C-1", type="component", status="active", paths=["src/**"])
        self.direct()
        self.put("src/a.py", "# Clarification\nvalue=1")
        self.assertIn("C-1", self.cli("finish"))
        self.change("knowledge/F-A.md", paths=["src/**"])
        self.commit()
        self.put("src/a.py", "value=1")
        self.cli("finish", ok=False)

    def test_impact_catches_zero_depth_rule(self):
        self.software()
        self.record("RULE-X", type="rule", status="active", authority="Owner", source="Policy",
                    paths=["src/**/*.py"], risks=["security"])
        self.assertIn("RULE-X", self.cli("impact", "--path", "src/a.py"))
        self.assertIn("allowed", self.focus(ok=False))
        for pattern in ("**/a.py", "src/**/*.py", "src/**/**/*.py"):
            self.assertTrue(records.patterns_overlap(["src/a.py"], [pattern]))
            self.assertTrue(records.matches("src/sub/a.py", [pattern]))
        self.assertFalse(records.matches("src/sub/a.txt", ["src/**/*.py"]))

    def test_task_freshness_includes_declared_unowned_inputs(self):
        self.software()
        self.put("lib/prefix.txt", "A")
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"].append("lib/prefix.txt")
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('lib/prefix.txt').read_text()=='A'")
        self.start()
        self.cli("finish", "T-A")
        self.put("lib/prefix.txt", "B")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.cli("move", "T-A", "delivered", ok=False)
        self.put("lib/prefix.txt", "A")
        self.cli("move", "T-A", "delivered")

    def test_ignored_input_cannot_replay_earlier_pass(self):
        self.software()
        self.put(".gitignore", ".chimera/local/\nprivate/\n")
        self.put("private/width", "20")
        checks = self.policy()["checks"]
        checks["verify-a"].update(reusable=True, covers=["src/a.py", "private/width"])
        self.change("chimera.yml", checks=checks)
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('private/width').read_text()=='20'")
        self.commit()
        self.start()
        self.cli("finish", "T-A")
        self.put("private/width", "10")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.cli("finish", "T-A", ok=False)

    def test_dirty_nested_repository_blocks_reuse(self):
        self.software()
        self.put("vendor/numbers/n", "1")
        self.git("init", "-q", "vendor/numbers")
        self.git("-C", "vendor/numbers", "add", "n")
        self.git("-C", "vendor/numbers", "commit", "-qm", "one")
        checks = self.policy()["checks"]
        checks["verify-a"].update(reusable=True, covers=["src/a.py", "vendor/numbers/**"])
        self.change("chimera.yml", checks=checks)
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('vendor/numbers/n').read_text()=='1'")
        self.commit()
        self.start()
        self.cli("finish", "T-A")
        self.put("vendor/numbers/n", "2")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.cli("finish", "T-A", ok=False)

    def test_multi_feature_requires_independent_commands(self):
        self.software()
        self.change("knowledge/T-B.md", acceptance=[self.criterion("B", check="verify-a")])
        self.assertIn("independent check", self.cli("plan", "feature", *self.pair,
                      "--integration", "together", stdin=self.request, ok=False))

    def test_each_repair_needs_restoration(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["reproduction", "cause", "regression"])])
        self.assertIn("T-B", self.cli("plan", "bug", *self.pair,
                      "--integration", "together", stdin=self.request, ok=False))

    def test_crash_is_not_sensitivity(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(sensitivity="mutant")])
        self.put("tests/mutant.py", "import fixture_missing_from_trial")
        self.start()
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("CHIMERA_SENSITIVITY AC-1", out)
        self.assertNotIn("REQUEST VERIFIED", out)

    def test_intentional_failure_is_sensitive(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(sensitivity="mutant")])
        self.put("tests/mutant.py", "print('CHIMERA_SENSITIVITY AC-1')\nraise SystemExit(1)")
        self.start()
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_review_reopens_only_after_substantive_correction(self):
        self.change("knowledge/T-A.md", acceptance=[dict(id="AC-1", source=["F-A"], lines=[1],
                    expect="Read both rows", method="manual", role="verifier",
                    proves=["live"], evidence=["evidence/trial.txt"])])
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Read both rows.")
        def trial(rows, name):
            self.put("evidence/trial.txt", rows)
            rev = re.search("Tested revision: ([0-9a-f]+)", self.cli("brief", "T-A", "--role", "verifier"))[1]
            self.cli("observe", "T-A", "AC-1", "pass", rows, "--by", name + " (verifier)", "--revision", rev)
            self.cli("finish", "T-A", ok=False)
        trial("First row", "A")
        self.decide("result", "Reviewer B", approve=False)
        trial("First row", "C")
        self.decide("result", "Reviewer D", ok=False)
        trial("Both rows", "E")
        self.decide("result", "Reviewer F")
        self.cli("finish", "T-A")

    replay = """from runpy import run_path
if run_path('src/a.py')['value'] != 1:
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
"""

    def test_isolated_trial_with_relative_link_and_local_python(self):
        self.software()
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", ".venv"], cwd=self.root, check=True)
        self.put("README.md", "Hello")
        (self.root / "docs").mkdir(exist_ok=True)
        (self.root / "docs/latest.md").symlink_to("../README.md")
        self.put("src/a.py", "value=2")
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('docs/latest.md').read_text()=='Hello'\n"+self.replay)
        checks = self.policy()["checks"]
        checks["verify-a"]["command"][0] = ".venv/bin/python"
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["cause", "reproduction", "regression"])])
        self.cli("plan", "bug", "T-A", stdin="Fix count")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.cli("finish", "T-A")

    def test_restart_hint_and_unowned_test(self):
        self.software()
        self.start()
        self.put("src/b.py", "value=1")
        self.assertIn("amend", self.cli("finish", "T-A", ok=False))
        (self.root / "src/b.py").unlink()
        self.put("tests/verify-a.py", "pass")
        self.cli("finish", "T-A", ok=False)

    def test_submit_does_not_echo_its_own_yaml(self):
        spec = dict(request="Find a guide.", tasks=[dict(outcome="Find a guide", source=["F-A"],
                    owns=["deliverables/search.md"], check="no-placeholders")])
        out = self.cli("plan", "feature", "--submit", stdin=json.dumps(spec))
        self.assertNotIn("## Task (full)", out)
        for token in ("TASK-001", "F-A", "Find a guide.", "no-placeholders"):
            self.assertIn(token, out)

    def test_initial_start_does_not_repeat_all_checker_hashes(self):
        self.focus()
        self.cli("start", "T-A")
        raw = self.saved("T-A", "start")
        self.assertFalse(raw.get("checker_files"))
        self.assertTrue(local_work.load(self.folder("T-A") / "start.json")["files"])

    def test_submit_guard_exposes_changed_wildcards(self):
        self.software()
        self.put("src/a.py", "value=0")
        self.change("chimera.yml", artifacts={"exclude": ["src/**/*.py"]})
        for args in (("doctor",), ("init", "--upgrade", "--dry-run")):
            out = self.cli(*args)
            self.assertIn("src/**/*.py", out)
            self.assertIn("src/a.py", out)

    def test_refactor_cannot_weaken_its_only_test(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"].append("tests/verify-a.py")
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", owns=["src/a.py", "tests/verify-a.py"],
                    acceptance=[self.criterion(proves=["equivalence"])])
        self.put("src/a.py", "value=3")
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/a.py')['value']==3")
        self.cli("plan", "refactor", "T-A", stdin="Simplify the counter without changing behavior")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=4")
        self.put("tests/verify-a.py", "assert True")
        self.cli("finish", "T-A", ok=False)
        self.put("src/a.py", "value=1+2")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_existing_owned_feature_test_may_change_with_disclosure(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"].append("tests/verify-a.py")
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", owns=["src/a.py", "tests/verify-a.py"])
        self.start()
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/a.py')['value']==1")
        out = self.cli("finish", "T-A")
        self.assertIn("tests/verify-a.py", out)
        self.assertIn("REQUEST VERIFIED", out)

    def test_ignored_glob_change_blocks_reuse(self):
        self.software()
        self.put(".gitignore", ".chimera/local/\nprivate/\n")
        self.put("private/width", "20")
        checks = self.policy()["checks"]
        checks["verify-a"].update(reusable=True, covers=["src/a.py", "private/**"])
        self.change("chimera.yml", checks=checks)
        self.put("tests/verify-a.py", "from pathlib import Path\nassert Path('private/width').read_text()=='20'")
        self.start()
        self.cli("finish", "T-A")
        self.put("private/width", "10")
        self.cli("finish", "T-A", ok=False)

    def test_changed_command_operand_invalidates_nonreusable_evidence(self):
        self.software()
        self.start()
        self.cli("finish", "T-A")
        self.put("tests/verify-a.py", "assert False")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))

    def test_changed_integration_input_invalidates_handoff(self):
        self.software()
        self.put("config/rate", "1")
        checks = self.policy()["checks"]
        checks["together"]["covers"].append("config/rate")
        self.change("chimera.yml", checks=checks, independent_review="off")
        self.cli("plan", "product", *self.pair, "--integration", "together", stdin=self.request)
        self.cli("start", *self.pair)
        self.put("src/a.py", "value=1")
        self.put("src/b.py", "value=1")
        self.cli("finish", *self.pair)
        self.put("config/rate", "2")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))

    def test_administrative_edit_and_unknown_input_are_distinct(self):
        self.split()
        self.put("deliverables/book.md", "Booking")
        self.put("deliverables/guide.md", "Service")
        self.cli("finish", *self.pair, ok=False)
        self.decide("result", "Fern")
        self.cli("finish", *self.pair)
        self.put("README.md", "Internal navigation links")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.pair))
        self.put("NOTES.md", "Unknown input")
        self.assertIn("review result", self.cli("finish", *self.pair, ok=False))

    def test_isolation_does_not_copy_external_links(self):
        from chimera_engine.rolling import copy_inputs
        import tempfile
        self.put("a", "source")
        (self.root / "link").symlink_to(self.root / "a")
        with tempfile.TemporaryDirectory() as dest:
            with self.assertRaises(records.ChimeraError):
                copy_inputs(self.root.resolve(), ["link", "a"], Path(dest).resolve())

    def test_wrong_sensitivity_marker_blocks(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(sensitivity="mutant")])
        self.put("tests/mutant.py", "print('CHIMERA_SENSITIVITY AC-2')\nraise SystemExit(1)")
        self.start()
        self.assertIn("CHIMERA_SENSITIVITY AC-1", self.cli("finish", "T-A", ok=False))

    def test_unreadable_sample_is_not_proof(self):
        from chimera_engine.verify import run_sensitivity
        (self.root / "bad.md").write_bytes(b"\xff")
        spec = dict(builtin="phrases", files=["bad.md"], require=["OK"])
        self.assertEqual(run_sensitivity(self.root, "invalid", spec).state, "invalid")

    def test_nested_links_and_editable_env_abort(self):
        from chimera_engine.rolling import isolated_checks
        self.software()
        self.put(".venv/pyvenv.cfg", "include-system-site-packages = false")
        self.put(".venv/bin/python", "test")
        self.put(".venv/lib/python3.12/site-packages/pkg.pth", str(self.root))
        checks = self.policy()["checks"]
        checks["verify-a"]["command"][0] = ".venv/bin/python"
        self.change("chimera.yml", checks=checks)
        with self.assertRaises(records.ChimeraError):
            isolated_checks(records.Project(self.root), self.root, ["verify-a"])

    def test_repeat_rereads_shared_inventory_only_at_acceptance(self):
        for i in range(260):
            self.put(f"reference/{i}.txt", str(i))
        from chimera_engine import cli
        self.split()
        self.put("deliverables/book.md", "Book")
        self.put("deliverables/guide.md", "Guide")
        self.cli("finish", *self.pair, ok=False)
        self.decide("result", "Fern")
        self.cli("finish", *self.pair)
        running = local_work._parse
        reads = []
        def record(p):
            if p.parent.name == "baselines":
                reads.append(p)
            return running(p)
        with patch.object(local_work, "_parse", record):
            self.assertEqual(cli.main(["--root", str(self.root), "finish", *self.pair]), 0)
        self.assertEqual(len(reads), 2)


    def test_import_outside_coverage_invalidates_delivery(self):
        self.software()
        self.put("src/rate.py", "rate = 1")
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/rate.py')['rate']==1")
        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.start()
        self.cli("finish", "T-A")
        self.put("src/rate.py", "rate = 2")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.cli("move", "T-A", "delivered", ok=False)
        self.cli("finish", "T-A", ok=False)

    def test_dependency_can_start_after_unrelated_work(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"] = ["src/**"]
        self.change("chimera.yml", checks=checks)
        self.start()
        self.cli("finish", "T-A")
        self.put("src/new.py", "value=3")
        self.change("knowledge/T-B.md", depends_on=["T-A"], acceptance=[self.criterion("B", lines=[1])])
        self.cli("plan", "feature", "T-B", stdin="Book")
        self.cli("start", "T-B")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))

    def test_exclusion_after_completed_request_preserves_prerequisite(self):
        self.software()
        self.start()
        self.cli("finish", "T-A")
        self.change("chimera.yml", artifacts={"exclude": [*self.policy()["artifacts"]["exclude"], "logs/**"]})
        self.change("knowledge/T-B.md", depends_on=["T-A"], acceptance=[self.criterion("B", lines=[1])])
        self.cli("plan", "feature", "T-B", stdin="Book")
        self.cli("start", "T-B")

    def test_clean_submodule_across_repeat_and_unrelated_dirty_copy(self):
        self.software()
        self.put("vendor/test/ref", "1")
        self.git("init", "-q", "vendor/test")
        self.git("-C", "vendor/test", "add", "ref")
        self.git("-C", "vendor/test", "commit", "-qm", "test")
        (self.root / "manual").symlink_to("knowledge", target_is_directory=True)
        checks = self.policy()["checks"]
        for spec in checks.values():
            spec.update(reusable=True)
        self.change("chimera.yml", checks=checks, independent_review="off")
        self.commit()
        self.cli("plan", "product", *self.pair, "--integration", "together", stdin=self.request)
        self.cli("start", *self.pair)
        self.put("src/a.py", "value=1")
        self.put("src/b.py", "value=1")
        for _ in range(2):
            self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.pair))
        self.put("vendor/test/ref", "2")
        out = self.cli("finish", *self.pair)
        self.assertIn("0 reused", out)

    def test_unrelated_ignored_and_excluded_build_output(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"] = ["src/**"]
        self.change("chimera.yml", checks=checks)
        self.put(".gitignore", ".chimera/local/\nsrc/build/\n")
        self.put("tests/verify-a.py", """from pathlib import Path
assert Path('src/a.py').read_text().strip()=='value=1'
for p in ('src/build/file','evidence/result.txt'):
 f=Path(p)
 f.parent.mkdir(exist_ok=True)
 f.write_text('done')
""")
        self.commit()
        self.start()
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_completed_refactor_test_revision_is_usable(self):
        self.software()
        checks = self.policy()["checks"]
        checks["verify-a"]["covers"].append("tests/verify-a.py")
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", owns=["src/a.py", "tests/verify-a.py"],
                    acceptance=[self.criterion(proves=["equivalence"])])
        self.put("src/a.py", "old_name=3")
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/a.py')['old_name']==3")
        self.cli("plan", "refactor", "T-A", stdin="Rename internal counter.")
        self.cli("start", "T-A")
        self.put("src/a.py", "counter=3")
        self.put("tests/verify-a.py", "from runpy import run_path\nassert run_path('src/a.py')['counter']==3")
        self.cli("finish", "T-A", ok=False)
        self.cli("amend", "T-A", "--submit", "--supersede", "1", "--reason", "counter renamed",
                 "--revise-test", "tests/verify-a.py", stdin=json.dumps(dict(
                 request="Use the new name for the internal counter.",
                 tasks=[dict(id="T-A", outcome="Rename internal counter", expect="Preserve the counter value")])))
        self.decide("plan")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.put("tests/verify-a.py", "pass")
        self.assertNotIn("review result", self.cli("finish", "T-A", ok=False))

    def test_shared_negative_control_reports_all_criteria(self):
        self.software()
        self.change("knowledge/T-A.md",
                    acceptance=[self.criterion(sensitivity="mutant"), self.criterion(id="AC-2", sensitivity="mutant")])
        self.put("tests/mutant.py", "print('CHIMERA_SENSITIVITY AC-1 AC-2')\nraise SystemExit(1)")
        self.start()
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_mapped_quick_path_excludes_new_or_governed_edits(self):
        self.record("C-1", type="component", status="active", paths=["src/a.py"])
        self.direct()
        self.put("src/a.py", "value=2")
        self.put("src/other.py", "value=3")
        self.cli("finish", ok=False)
        (self.root / "src/other.py").unlink()
        self.change("knowledge/F-A.md", summary="Change product policy")
        self.cli("finish", ok=False)

    def test_plain_node_probe_ignores_unneeded_linked_modules(self):
        import shutil
        self.assertIsNotNone(shutil.which("node"), "the source regression suite requires Node.js")
        self.software()
        self.put("node_modules/one/index.js","module.exports = 2")
        (self.root / "node_modules/two").symlink_to("one", target_is_directory=True)
        self.put("src/a.js", "module.exports=2")
        self.put("tests/one.js", "if(require('../src/a.js')!==1){console.log('CHIMERA_REGRESSION AC-1');process.exit(1)}")
        checks = self.policy()["checks"]
        checks["verify-a"].update(command=["node", "tests/one.js"], covers=["src/a.js"])
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md", owns=["src/a.js"],
                    acceptance=[self.criterion(proves=["cause", "reproduction", "regression"])])
        self.cli("plan", "bug", "T-A", stdin="Fix count")
        self.cli("start", "T-A")
        self.put("src/a.js", "module.exports=1")
        self.cli("finish", "T-A")

    def generator(self, command, *, reusable=True, name="a", literal=False):
        self.put("tests/verify-" + name + ".py", "from pathlib import Path\n"
                 "p=Path('src/gen/" + name + "')\np.parent.mkdir(exist_ok=True)\n" + command)
        cfg = self.policy()["checks"]
        cfg["verify-" + name].update(covers=["src/**"] + (["src/gen/" + name] if literal else []),
                                      reusable=reusable)
        self.change("chimera.yml", checks=cfg)
        self.put(".gitignore", ".chimera/local/\nsrc/gen/\n")

    def test_ignored_timestamp_reruns_on_repeat(self):
        self.software()
        self.generator("p.write_text(str(int(p.read_text())+1) if p.exists() else '1')")
        self.start()
        self.cli("finish", "T-A")
        self.cli("finish", "T-A")
        self.assertEqual((self.root / "src/gen/a").read_text(), "2")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))

    def test_literal_input_change_inside_command_stays_blocked(self):
        self.software()
        self.generator("p.write_text('mutated')", literal=True)
        self.put("src/gen/a", "original")
        self.start()
        self.cli("finish", "T-A", ok=False)

    def test_edit_regenerates_ignored_build(self):
        self.software()
        self.generator("p.write_bytes(Path('src/a.py').read_bytes())", reusable=False)
        self.start()
        self.cli("finish", "T-A")
        self.put("src/a.py", "value=3")
        self.cli("finish", "T-A")
        self.assertEqual((self.root / "src/gen/a").read_text(), "value=3")

    def test_shared_ignored_outputs_reach_review(self):
        self.software()
        for letter in "ab":
            self.generator("p.write_text('new' if not p.exists() else p.read_text()+'!')", name=letter)
        self.cli("plan", "product", *self.pair, "--integration", "together", stdin=self.request)
        self.decide("plan")
        self.cli("start", *self.pair)
        for letter in "ab":
            self.put("src/" + letter + ".py", "value=1")
        self.assertIn("review result", self.cli("finish", *self.pair, ok=False))
        packet = self.inspect("result")
        self.cli("witness", "T-A", "--by", "Cedar", "--revision", packet["revision"],
                 stdin="from runpy import run_path\nfor letter in 'ab':\n assert run_path(f'src/{letter}.py')['value']==1")
        self.decide("result", "Cedar")
        self.cli("finish", *self.pair)
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))
        self.put("src/gen/b", "invalidated")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))

    def local_runner(self, tool, pth=""):
        self.software()
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", ".venv"], cwd=self.root, check=True)
        exe = self.root / ".venv/bin/python"
        if pth:
            site = next((self.root / ".venv/lib").glob("python*/site-packages"))
            (site / "trial.pth").write_text(pth + "\n")
        if tool == "pytest":
            script = exe.with_name("pytest")
            script.write_text(f'#!/bin/sh\nexec "{exe}" "$@"\n')
            script.chmod(0o755)
        self.put("src/a.py", "value=0")
        self.put("tests/verify-a.py", self.replay)
        checks = self.policy()["checks"]
        checks["verify-a"]["command"][0] = ".venv/bin/" + tool
        self.change("chimera.yml", checks=checks)
        self.change("knowledge/T-A.md",
                    acceptance=[self.criterion(proves=["cause", "reproduction", "regression"])])
        self.cli("plan", "bug", "T-A", stdin="Correct count")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")

    def test_local_runner_script(self):
        self.local_runner("pytest")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_ordinary_python_site_hook(self):
        self.local_runner("python", "import os; os.getenv('COV_CORE_SOURCE')")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_live_import_through_test_launcher_is_rejected(self):
        self.local_runner("pytest", str(self.root.resolve()))
        self.assertIn("live code", self.cli("finish", "T-A", ok=False))
