"""Local workflow through the same command line any coding agent uses."""
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import PACKAGE, run_cli, legacy_policy

from chimera_engine import local_work
from chimera_engine.records import Project


class LocalWork(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cli("init", "--kind", "software", "--skills-root", str(PACKAGE / ".agents/skills/chimera"))
        legacy_policy(self.root)
        self.rule = "knowledge/rules/R-MUTE.md"
        self.task = "knowledge/tasks/T-MUTE.md"
        self.record(self.rule, id="R-MUTE", type="rule", title="Mute", summary="Mute the output.",
                    status="active", authority="Owner", source="User request")
        self.ac = {"id": "AC-1", "method": "automated", "expect": "Output is muted",
                   "source": ["R-MUTE"], "check": "mute"}
        self.record(self.task, id="T-MUTE", type="task", status="proposed", title="Mute",
                    summary="Mute the output", owner="project", outcome="Output is muted.",
                    mode="standard", acceptance=[self.ac])
        self.config(checks={"mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]}},
                    always=["mute"])
        self.write("src/audio.txt", "muted\n")

    def cli(self, *args, code=0):
        proc = run_cli(*args, cwd=self.root, env={"PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data)

    def record(self, name, **meta):
        self.write(name, "---\n" + yaml.safe_dump(meta, sort_keys=False) + "---\n")

    def config(self, **fields):
        p = self.root / "chimera.yml"
        data = yaml.safe_load(p.read_text())
        data.update(fields)
        self.write("chimera.yml", yaml.safe_dump(data))

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def commit(self):
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=t@example.invalid", "commit", "-qm", "base")

    def test_direct_and_new_file_without_staging(self):
        self.commit()
        self.write("src/extra.txt", "audible")
        self.assertIn("always/mute: failing", self.cli("finish", code=1))
        self.write("src/extra.txt", "muted")
        self.assertIn("VERIFIED", self.cli("finish"))
        self.write("src/new-code.py", "print(1)")
        self.assertIn("no project check covers src/new-code.py", self.cli("finish", code=1))

    def test_no_pass_without_an_applicable_check(self):
        self.config(checks={}, always=[])
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("no checks configured in chimera.yml", out)
        self.config(checks={"maybe": {"builtin": "words", "files": ["unused/*.md"], "allow_none": True}},
                    always=["maybe"])
        self.assertIn("UNVERIFIED", self.cli("finish", code=1))
        # Zero-match allow_none check must still return UNVERIFIED even when only an excluded file changed.
        self.commit()
        self.write("README.md", "Docs tweak.\n")
        self.assertIn("UNVERIFIED", self.cli("finish", code=1))

    def test_original_contract_and_check_survive_restart_and_rigor_reduction(self):
        self.cli("start", "T-MUTE")
        p = self.root / self.task
        p.write_text(p.read_text().replace("mode: standard", "mode: lightweight")
                     .replace("Output is muted", "Output is optional"))
        self.config(checks={"mute": {"builtin": "exists", "files": ["src/audio.txt"]}}, always=[])
        self.write("src/audio.txt", "audible")
        self.cli("start", "T-MUTE")
        output = self.cli("finish", "T-MUTE", code=1)
        for part in ("original criterion", "rigor is lower", "check definition", "always/mute: failing"):
            self.assertIn(part, output)

    def test_added_criterion_and_higher_rigor_run(self):
        self.cli("start", "T-MUTE")
        m = Project(self.root).task("T-MUTE").meta
        m["mode"] = "rigorous"
        m["acceptance"].append({**self.ac, "id": "AC-2"})
        self.record(self.task, **m)
        self.assertIn("AC-2: passing", self.cli("finish", "T-MUTE"))
        self.assertEqual(Project(self.root).task("T-MUTE").status, "accepted")
        self.write("src/audio.txt", "broken")
        self.cli("finish", "T-MUTE", code=1)
        self.assertEqual(Project(self.root).task("T-MUTE").status, "active")

    def test_rule_at_old_path_remains_governing(self):
        p = self.root / self.rule
        old = self.root / "knowledge/old/rule.md"
        old.parent.mkdir()
        p.rename(old)
        self.cli("start", "T-MUTE")
        old.write_text(old.read_text() + "Audio may continue.")
        self.assertIn("governing record changed or removed since start: R-MUTE", self.cli("finish", "T-MUTE", code=1))
        for kind, folder in (("capability", "product"), ("feature", "product"), ("objective", "business")):
            self.assertIn("knowledge/" + folder, self.cli("new", kind, "New record"))
            policy = Project(self.root).policy
            self.assertIn(("intent", "product-owner"), policy.classify("knowledge/old/file.md", [kind]))

    def test_manual_observation_is_specific_to_working_files_and_attributed(self):
        m = Project(self.root).task("T-MUTE").meta
        m["acceptance"].append({"id": "AC-2", "method": "manual", "role": "product-owner", "expect": "No sound on the device",
                                "source": ["R-MUTE"], "evidence": ["evidence/log.txt"]})
        self.record(self.task, **m)
        self.cli("start", "T-MUTE")
        self.assertIn("observation required", self.cli("finish", "T-MUTE", code=1))
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Output meter read zero.", "--by", "alice")
        self.assertIn("missing evidence", self.cli("finish", "T-MUTE", code=1))
        self.write("evidence/log.txt", "Output meter read zero.")
        self.cli("observe", "T-MUTE", "AC-2", "fail", "Output still audible.", "--by", "alice")
        self.assertIn("Output still audible", self.cli("finish", "T-MUTE", code=1))
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Muted with zero output.", "--by", "alice")
        ok = self.cli("finish", "T-MUTE")
        self.assertIn("VERIFIED", ok)
        self.assertIn("by alice", ok)
        # Editing an excluded doc does NOT invalidate the observation.
        self.write("README.md", "Updated project notes.\n")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        # Editing an evidence file DOES invalidate it, even if evidence/** is in artifacts.exclude.
        self.config(artifacts={"exclude": ["README.md", "PROJECT.md", "AGENTS.md", "evidence/**"]})
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Muted after exclude config.", "--by", "alice")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        self.write("evidence/log.txt", "Altered log after trial.")
        self.assertIn("after the observation", self.cli("finish", "T-MUTE", code=1))
        # Editing a deliverable invalidates it too.
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Rechecked log.", "--by", "alice")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        self.write("src/new.txt", "muted")
        self.assertIn("after the observation", self.cli("finish", "T-MUTE", code=1))

    def test_direct_edits_keep_committed_required_checks(self):
        self.commit()
        self.config(checks={"mute": {"builtin": "exists", "files": ["src/audio.txt"]}}, always=[])
        self.write("src/audio.txt", "audible")
        output = self.cli("finish", code=1)
        self.assertIn("original project check changed", output)
        self.assertIn("always/mute: failing", output)

    def test_bare_finish_never_hijacks_pending_or_deleted_tasks(self):
        self.cli("start", "T-MUTE")
        # Even with 1 pending task, bare `finish` runs direct checks only and leaves T-MUTE active.
        out = self.cli("finish")
        self.assertIn("VERIFIED · project checks", out)
        self.assertIn("pending task(s) not checked by direct finish: T-MUTE", out)
        self.assertEqual(Project(self.root).task("T-MUTE").status, "active")
        # Even if the pending task file is deleted, bare `finish` still succeeds cleanly.
        (self.root / self.task).unlink()
        self.assertIn("VERIFIED · project checks", self.cli("finish"))

    def test_scoped_command_and_manual_do_not_cover_unrelated_deliverables(self):
        self.write("src/a.py", "a = 1\n")
        self.write("src/b.py", "b = 1\n")
        self.config(
            checks={"check-a": {"command": [sys.executable, "-c", "pass"], "covers": ["src/a.py"]}},
            always=[],
        )
        m = Project(self.root).task("T-MUTE").meta
        m["acceptance"] = [
            {"id": "AC-1", "method": "automated", "expect": "a passes", "source": ["R-MUTE"], "check": "check-a"},
            {"id": "AC-2", "method": "manual", "role": "product-owner", "expect": "walkthrough of a", "source": ["R-MUTE"]},
        ]
        self.record(self.task, **m)
        self.cli("start", "T-MUTE")
        self.write("src/a.py", "a = 2\n")
        self.write("src/b.py", "b = 2\n")
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Checked a", "--by", "owner")
        out = self.cli("finish", "T-MUTE", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("no project check covers src/b.py", out)
        self.assertNotIn("no project check covers src/a.py", out)
        # An always command without explicit covers: must NOT get implicit wildcard coverage.
        self.config(
            checks={
                "check-a": {"command": [sys.executable, "-c", "pass"], "covers": ["src/a.py"]},
                "check-any": {"command": [sys.executable, "-c", "pass"]},
            },
            always=["check-any"],
        )
        self.commit()
        self.write("src/unchecked.py", "x = 1\n")
        out2 = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out2)
        self.assertIn("no project check covers src/unchecked.py", out2)
        # Explicit covers: ["*"] grants project-wide coverage intentionally.
        self.config(
            checks={
                "check-a": {"command": [sys.executable, "-c", "pass"], "covers": ["src/a.py"]},
                "check-any": {"command": [sys.executable, "-c", "pass"], "covers": ["*"]},
            },
            always=["check-any"],
        )
        self.commit()
        self.write("src/unchecked.py", "x = 2\n")
        self.assertIn("VERIFIED", self.cli("finish"))

    def test_bracket_filename_matched_literally_not_as_glob(self):
        self.write("app/[id]/page.md", "# Page\n\nReady.\n")
        self.write("app/i/page.md", "# Unchecked\n\nReady.\n")
        self.config(
            checks={"bracket-check": {"builtin": "phrases", "files": ["app/[[]id[]]/page.md"], "require": ["Ready"]}},
            always=["bracket-check"],
        )
        self.commit()
        self.write("app/[id]/page.md", "# Page\n\nReady v2.\n")
        self.assertIn("VERIFIED", self.cli("finish"))
        # Changing app/i/page.md must NOT be credited by app/[id]/page.md.
        self.write("app/i/page.md", "# Unchecked\n\nReady v2.\n")
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("no project check covers app/i/page.md", out)

    def test_status_freshness_and_delivery_requires_current_finish(self):
        self.cli("start", "T-MUTE")
        # Before first finish, status in local mode points to finish (not check).
        self.assertIn("Run: finish T-MUTE", self.cli("status", "T-MUTE"))
        self.cli("move", "T-MUTE", "accepted", code=2)
        self.cli("move", "T-MUTE", "delivered", code=2)
        self.cli("finish", "T-MUTE")
        self.assertIn("current inputs", self.cli("status", "T-MUTE"))
        # Add delivery.ref while fresh -> move delivered succeeds.
        m = Project(self.root).task("T-MUTE").meta
        m["delivery"] = {"ref": "release-1"}
        self.record(self.task, **m)
        # Edit deliverable after finish -> status STALE and move delivered BLOCKED.
        self.write("src/audio.txt", "muted again\n")
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))
        # Re-finish -> move delivered succeeds.
        self.cli("finish", "T-MUTE")
        self.assertIn("accepted → delivered", self.cli("move", "T-MUTE", "delivered"))

    def test_dependency_status_change_invalidates_freshness(self):
        self.record("knowledge/tasks/T-DEP.md", id="T-DEP", type="task", status="accepted", title="Dep",
                    summary="Dependency", owner="project", outcome="Done.", mode="standard", acceptance=[self.ac])
        m = Project(self.root).task("T-MUTE").meta
        m["depends_on"] = ["T-DEP"]
        self.record(self.task, **m)
        self.cli("start", "T-MUTE")
        self.cli("finish", "T-MUTE")
        self.assertIn("current inputs", self.cli("status", "T-MUTE"))
        # Change dependency status from accepted back to active -> freshness goes stale.
        dep_path = self.root / "knowledge/tasks/T-DEP.md"
        dep_path.write_text(dep_path.read_text().replace("status: accepted", "status: active"))
        self.assertIn("STALE", self.cli("status", "T-MUTE"))

    def test_local_drift_detection_and_reconciliation_preserves_observation(self):
        self.record("knowledge/components/C-AUDIO.md", id="C-AUDIO", type="component", status="active",
                    title="Audio", summary="Audio output", owner="project", paths=["src/*.txt"])
        m = Project(self.root).task("T-MUTE").meta
        m["implements"] = ["C-AUDIO"]
        m["acceptance"].append({"id": "AC-2", "method": "manual", "role": "product-owner", "expect": "Checked sound", "source": ["R-MUTE"]})
        self.record(self.task, **m)
        self.cli("start", "T-MUTE")
        self.write("src/audio.txt", "muted v2\n")
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Quiet on speaker", "--by", "owner")
        out = self.cli("finish", "T-MUTE", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("drift: src/audio.txt changed but C-AUDIO", out)
        # Updating the component record resolves drift WITHOUT invalidating the manual observation.
        comp = self.root / "knowledge/components/C-AUDIO.md"
        comp.write_text(comp.read_text() + "\nUpdated for v2.\n")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))

    def test_audited_restart_unblocks_check_fix_and_stays_visible(self):
        self.config(checks={"mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["typo-word"]}},
                    always=["mute"])
        self.cli("start", "T-MUTE")
        self.config(checks={"mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]}},
                    always=["mute"])
        self.assertIn("check definition changed", self.cli("finish", "T-MUTE", code=1))
        # Restart requires --reason.
        self.cli("start", "--restart", "T-MUTE", code=2)
        self.cli("start", "--restart", "T-MUTE", "--reason", "Fixed typo in mute check")
        out = self.cli("finish", "T-MUTE")
        self.assertIn("VERIFIED", out)
        self.assertIn("restarted at", out)
        self.assertIn("Fixed typo in mute check", out)
        report = json.loads((self.root / ".chimera/local/work/T-MUTE/finish.json").read_text())
        self.assertEqual(len(report["restarts"]), 1)

    def test_restart_preserves_original_file_snapshot_for_coverage_and_drift(self):
        self.record("knowledge/components/C-AUDIO.md", id="C-AUDIO", type="component", status="active",
                    title="Audio", summary="Audio output", owner="project", paths=["src/*.txt"])
        self.cli("start", "T-MUTE")
        self.write("src/audio.txt", "muted v2\n")
        self.write("unrelated.csv", "a,b\n1,2\n")
        first = self.cli("finish", "T-MUTE", code=1)
        self.assertIn("no project check covers unrelated.csv", first)
        self.assertIn("drift: src/audio.txt changed but C-AUDIO", first)
        # Restarting must NOT erase earlier deliverable edits from coverage or drift.
        self.cli("start", "--restart", "T-MUTE", "--reason", "Retry after check tweak")
        after = self.cli("finish", "T-MUTE", code=1)
        self.assertIn("UNVERIFIED", after)
        self.assertIn("no project check covers unrelated.csv", after)
        self.assertIn("drift: src/audio.txt changed but C-AUDIO", after)

    def test_delivery_freshness_catches_removed_reconciled_and_checked_excluded_file(self):
        self.record("knowledge/components/C-AUDIO.md", id="C-AUDIO", type="component", status="active",
                    title="Audio", summary="Audio output", owner="project", paths=["src/*.txt"])
        self.write("README.md", "# Readme\n\nOverview.\n")
        self.config(
            checks={
                "mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]},
                "readme-check": {"builtin": "phrases", "files": ["README.md"], "require": ["Overview"]},
            },
            always=["mute", "readme-check"],
        )
        self.cli("start", "T-MUTE")
        self.write("src/audio.txt", "muted v2\n")
        m = Project(self.root).task("T-MUTE").meta
        m["reconciled"] = ["C-AUDIO"]
        m["delivery"] = {"ref": "release-2"}
        self.record(self.task, **m)
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        # Removing reconciled invalidates finish freshness and blocks delivery.
        m2 = Project(self.root).task("T-MUTE").meta
        m2["reconciled"] = []
        self.record(self.task, **m2)
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))
        # Restore reconciled, finish again, then modify explicitly checked excluded README.md -> STALE & blocked.
        m2["reconciled"] = ["C-AUDIO"]
        self.record(self.task, **m2)
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        self.write("README.md", "# Readme\n\nOverview edited.\n")
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))
        # Removing owner makes task fail readiness -> STALE and blocks delivery.
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        m3 = Project(self.root).task("T-MUTE").meta
        m3.pop("owner", None)
        self.record(self.task, **m3)
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))

    def test_covers_on_excluded_file_and_link_targets_invalidate_freshness(self):
        self.write("README.md", "# Readme v1\n")
        self.write("docs/page.md", "[Ref](../excluded/ref.md)\n")
        self.write("excluded/ref.md", "Target.\n")
        self.config(
            artifacts={"exclude": ["README.md", "PROJECT.md", "AGENTS.md", "excluded/**"]},
            checks={
                "cmd-readme": {"command": [sys.executable, "-c", "pass"], "covers": ["README.md"]},
                "doc-links": {"builtin": "links", "files": ["docs/page.md"]},
            },
            always=["doc-links"],
        )
        m = Project(self.root).task("T-MUTE").meta
        m["delivery"] = {"ref": "release-3"}
        m["acceptance"] = [
            {"id": "AC-1", "method": "automated", "expect": "readme checked", "source": ["R-MUTE"], "check": "cmd-readme"},
            {"id": "AC-2", "method": "manual", "role": "product-owner", "expect": "readme read", "source": ["R-MUTE"], "covers": ["README.md"]},
        ]
        self.record(self.task, **m)
        self.cli("start", "T-MUTE")
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Read README", "--by", "owner")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        # Changing excluded README.md named in command/manual covers invalidates observation and delivery.
        self.write("README.md", "# Readme v2\n")
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))
        self.assertIn("after the observation", self.cli("finish", "T-MUTE", code=1))
        # Re-observe and verify, then delete excluded link target -> STALE and blocks delivery.
        self.cli("observe", "T-MUTE", "AC-2", "pass", "Read README v2", "--by", "owner")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        (self.root / "excluded/ref.md").unlink()
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))

    def test_checked_excluded_file_changed_during_verification_is_caught(self):
        self.write("README.md", "checked v1\n")
        code = "import pathlib; pathlib.Path('README.md').write_text('checked v2\\n')"
        self.config(
            artifacts={"exclude": ["README.md", "PROJECT.md", "AGENTS.md"]},
            checks={"mutates-readme": {"command": [sys.executable, "-c", code], "covers": ["README.md"]}},
            always=["mutates-readme"],
        )
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("README.md", out)

    def test_tracked_pruned_dir_file_checked_in_freshness_and_stability(self):
        self.write("node_modules/vendor/NOTICE.txt", "Required license notice.\n")
        self.config(
            checks={
                "mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]},
                "notice": {"builtin": "phrases", "files": ["node_modules/vendor/NOTICE.txt"], "require": ["Required license"]},
            },
            always=["mute", "notice"],
        )
        m = Project(self.root).task("T-MUTE").meta
        m["delivery"] = {"ref": "release-4"}
        self.record(self.task, **m)
        self.commit()
        self.cli("start", "T-MUTE")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        # Editing a tracked file inside a pruned dir after finish must invalidate freshness and block delivery.
        self.write("node_modules/vendor/NOTICE.txt", "License removed.\n")
        self.assertIn("STALE", self.cli("status", "T-MUTE"))
        self.assertIn("fresh verified finish", self.cli("move", "T-MUTE", "delivered", code=2))
        # A later check mutating that tracked file during verification must also fail stability.
        self.write("node_modules/vendor/NOTICE.txt", "Required license notice.\n")
        mutate = "import pathlib; pathlib.Path('node_modules/vendor/NOTICE.txt').write_text('Tampered.\\n')"
        self.config(
            checks={
                "mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]},
                "notice": {"builtin": "phrases", "files": ["node_modules/vendor/NOTICE.txt"], "require": ["Required license"]},
                "tamper": {"command": [sys.executable, "-c", mutate]},
            },
            always=["notice", "tamper"],
        )
        self.commit()
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("node_modules/vendor/NOTICE.txt", out)

    def test_check_runs_once_per_finish_and_local_waiver_honored(self):
        counter = self.root.parent / "run-counter.txt"
        counter.unlink(missing_ok=True)
        code = (
            f"import pathlib, sys; p = pathlib.Path({str(counter)!r}); "
            "n = int(p.read_text()) if p.exists() else 0; p.write_text(str(n + 1)); sys.exit(0)"
        )
        self.config(checks={"mute": {"command": [sys.executable, "-c", code], "covers": ["src/**"]}}, always=["mute"])
        self.cli("start", "T-MUTE")
        self.assertIn("VERIFIED", self.cli("finish", "T-MUTE"))
        self.assertEqual(int(counter.read_text()), 1, "check in both task and always must execute once")
        # Waived flaky always check yields UNVERIFIED, not FAILED.
        flaky_counter = self.root.parent / "flaky-counter.txt"
        flaky_counter.unlink(missing_ok=True)
        flaky_code = (
            f"import pathlib, sys; p = pathlib.Path({str(flaky_counter)!r}); "
            "n = int(p.read_text()) if p.exists() else 0; p.write_text(str(n + 1)); sys.exit(1 if n == 0 else 0)"
        )
        self.config(
            checks={"flaky": {"command": [sys.executable, "-c", flaky_code], "retries": 1}},
            always=["flaky"],
            waivers=[{"check": "flaky", "reason": "Known timing issue", "approved_by": "owner", "expires": "2099-01-01"}],
        )
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("accepted under waiver", out)

    def test_unstable_verification_names_changed_files(self):
        code = "import pathlib; pathlib.Path('generated.tmp').write_text('x')"
        self.config(checks={"writes": {"command": [sys.executable, "-c", code], "covers": ["*"]}}, always=["writes"])
        out = self.cli("finish", code=1)
        self.assertIn("UNVERIFIED", out)
        self.assertIn("generated.tmp", out)
        # Excluding the generated file in artifacts.exclude unblocks non-Git verification.
        self.config(artifacts={"exclude": ["README.md", "PROJECT.md", "AGENTS.md", "generated.tmp"]})
        self.assertIn("VERIFIED", self.cli("finish"))

    def test_no_git_prunes_generated_dirs_and_link_fallback_works(self):
        self.write("node_modules/pkg/index.js", "module.exports = 1;\n")
        self.assertIn("VERIFIED", self.cli("finish"))
        target = self.root / ".chimera/local/test-fallback.json"
        err = OSError(errno.ENOTSUP, "Operation not supported")
        with mock.patch("os.link", side_effect=err):
            local_work.save(target, {"ok": True}, first=True)
            with self.assertRaises(FileExistsError):
                local_work.save(target, {"ok": False}, first=True)
        self.assertEqual(json.loads(target.read_text()), {"ok": True})
        # Missing git executable falls back cleanly without crashing.
        from chimera_engine import records
        with mock.patch("subprocess.run", side_effect=FileNotFoundError("git")):
            self.assertFalse(records.is_git(self.root))
            self.assertEqual(local_work._git_user(self.root), "")

    def test_pycache_ignored_by_direct_changes(self):
        self.commit()
        self.write("engine/chimera_engine/__pycache__/x.pyc", "bytecode")
        out = self.cli("finish")
        self.assertIn("PROJECT CHECKS PASSED", out)
        self.assertIn("no changes assessed", out)
        self.assertNotIn("__pycache__", out)

    def test_missing_known_bad_file_is_not_evidence(self):
        self.ac["sensitivity"] = "bad"
        m = Project(self.root).task("T-MUTE").meta
        m["acceptance"] = [self.ac]
        self.record(self.task, **m)
        self.config(checks={"mute": {"builtin": "phrases", "files": ["src/*.txt"], "require": ["muted"]},
                            "bad": {"against": "mute", "files": ["bad/sample.txt"]}})
        self.config(acceptance_tests=["bad/**"])
        self.cli("start", "T-MUTE")
        self.assertIn("sensitivity check bad is invalid", self.cli("finish", "T-MUTE", code=1))
        self.write("bad/sample.txt", "audible")
        self.assertIn("sensitive", self.cli("finish", "T-MUTE"))

    def test_missing_sensitivity_and_preserved_github_mode(self):
        self.write(self.rule, (self.root / self.rule).read_text().replace("status: active", "critical: true\nstatus: active"))
        self.cli("start", "T-MUTE")
        self.assertIn("declares no sensitivity", self.cli("finish", "T-MUTE", code=1))
        self.config(workflow="github")
        self.assertIn("GitHub workflow", self.cli("finish", code=2))

    def test_end_to_end_cross_agent_adoption_in_existing_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "AGENTS.md").write_text("# Existing project rules\nKeep responses brief.\n", encoding="utf-8")
            shutil.copytree(PACKAGE / ".agents/skills/chimera", repo / ".agents/skills/chimera")
            shutil.copytree(PACKAGE / "engine/chimera_engine", repo / "engine/chimera_engine")
            (repo / "tools").mkdir()
            shutil.copy2(PACKAGE / "tools/chimera.py", repo / "tools/chimera.py")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            init = subprocess.run([sys.executable, "tools/chimera.py", "init", "--kind", "document"],
                                  cwd=repo, capture_output=True, text=True)
            self.assertEqual(init.returncode, 0, init.stdout + init.stderr)
            self.assertIn("Keep existing AGENTS.md", init.stdout)
            self.assertIn("start TASK-ID", init.stdout)
            self.assertIn("Existing project rules", (repo / "AGENTS.md").read_text())
            self.assertEqual((repo / "CLAUDE.md").read_text(), "@AGENTS.md\n")
            self.assertTrue((repo / ".agents/skills/chimera/SKILL.md").is_file())
            self.assertTrue((repo / ".claude/skills/chimera/SKILL.md").is_file())
            # Untracked Claude Code local settings must not interfere with finish.
            (repo / ".claude/settings.local.json").write_text('{"permissions":{}}\n', encoding="utf-8")
            # Create a rule and a task via `new`, verify `context`, `start`, and `finish` with zero framework noise.
            (repo / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (repo / "knowledge/rules/R-CLEAN.md").write_text(
                "---\nid: R-CLEAN\ntype: rule\ntitle: Clean\nsummary: No placeholders.\nstatus: active\n"
                "authority: Owner\nsource: Policy\n---\n",
                encoding="utf-8",
            )
            created = subprocess.run([sys.executable, "tools/chimera.py", "new", "task", "Draft guide"],
                                     cwd=repo, capture_output=True, text=True, check=True)
            task_rel = created.stdout.split("Created ")[1].split(" (")[0]
            task_id = created.stdout.split("(")[1].split(")")[0]
            task_path = repo / task_rel
            self.assertTrue(task_path.is_file())
            task_path.write_text(
                f"---\nid: {task_id}\ntype: task\ntitle: Draft guide\nsummary: Write guide.\nstatus: ready\n"
                "owner: owner\nmode: standard\noutcome: Clean guide.\nowns: [deliverables/guide.md]\nskills: [build/produce]\nacceptance:\n"
                "- id: AC-1\n  source: [R-CLEAN]\n  lines: [1]\n  expect: No placeholders.\n  method: automated\n  check: no-placeholders\n---\n",
                encoding="utf-8",
            )
            (repo / "deliverables").mkdir()
            (repo / "deliverables/guide.md").write_text("# Guide\n\nReady to read.\n", encoding="utf-8")
            ctx = subprocess.run([sys.executable, "tools/chimera.py", "context", task_id],
                                 cwd=repo, capture_output=True, text=True)
            self.assertEqual(ctx.returncode, 0, ctx.stdout + ctx.stderr)
            self.assertIn('.agents/skills/chimera/references/build.md (common guidance and section "## produce")', ctx.stdout)
            subprocess.run([sys.executable, "tools/chimera.py", "plan", "document", task_id],
                           input="Draft a clean guide.", cwd=repo, capture_output=True, text=True, check=True)
            started = subprocess.run([sys.executable, "tools/chimera.py", "start", task_id],
                                     cwd=repo, capture_output=True, text=True)
            self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
            finished = subprocess.run([sys.executable, "tools/chimera.py", "finish", task_id],
                                      cwd=repo, capture_output=True, text=True)
            self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
            self.assertIn("VERIFIED", finished.stdout)
            self.assertNotIn("no project check covers .agents/", finished.stdout)
            self.assertNotIn("no project check covers engine/", finished.stdout)
            # Direct finish in the adopted repo also produces zero framework noise.
            direct = subprocess.run([sys.executable, "tools/chimera.py", "finish"],
                                    cwd=repo, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 0, direct.stdout + direct.stderr)
            self.assertIn("VERIFIED", direct.stdout)
            self.assertNotIn("governing file in scope: .agents/", direct.stdout)
            self.assertIn("__pycache__/", (repo / ".gitignore").read_text())
