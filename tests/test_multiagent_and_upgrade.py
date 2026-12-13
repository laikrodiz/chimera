"""Tests for Chimera 1.1.x–1.2.0: atomic sequential IDs, multi-agent waves, scope/integrate, crash recovery, upgrade, and split gate."""
import concurrent.futures
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import PACKAGE, FakePlatform, Repo, run_cli, legacy_policy
from chimera_engine import VERSION
from chimera_engine.gate import run_gate
from chimera_engine.local_work import finish, start, state_dir
from chimera_engine.policy import Policy
from chimera_engine.records import ChimeraError, Project, matches_owns, patterns_overlap, set_field


class MultiAgentAndUpgrade(unittest.TestCase):
    def test_concurrent_new_allocates_unique_sequential_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                futs = [pool.submit(run_cli, "--root", tmp, "new", "task", f"Work {i}") for i in range(6)]
                results = [f.result() for f in futs]
            ids = []
            for res in results:
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                ident = res.stdout.split("(")[1].split(")")[0]
                ids.append(ident)
            self.assertEqual(sorted(ids), [f"TASK-{i:03d}" for i in range(1, 7)])
            # Broken draft on disk reserves TASK-007 -> next must be TASK-008.
            (root / "knowledge" / "tasks" / "TASK-007-corrupt.md").write_text("not yaml", encoding="utf-8")
            res8 = run_cli("--root", tmp, "new", "task", "After Broken")
            self.assertEqual(res8.returncode, 0, res8.stdout + res8.stderr)
            self.assertIn("(TASK-008)", res8.stdout)

    def test_pattern_overlap_and_matches_owns_edge_cases(self):
        self.assertTrue(matches_owns(".agents/skills/chimera/SKILL.md", [".agents/skills/**"]))
        self.assertFalse(matches_owns("agents/skills/chimera/SKILL.md", [".agents/skills/**"]))
        self.assertTrue(matches_owns("src/ui/panel.js", ["src/ui/"]))
        self.assertFalse(patterns_overlap(["src/audio/**"], ["src/ui/**"]))
        self.assertFalse(patterns_overlap(["src/*.js"], ["src/*.css"]))
        self.assertTrue(patterns_overlap(["src/audio/**"], ["src/audio/filter.js"]))
        self.assertTrue(patterns_overlap(["src/a*"], ["src/*b"]))

    def test_ready_waves_brief_check_scope_and_git_integrate(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            repo = td / "proj"
            repo.mkdir()
            self.assertEqual(run_cli("--root", str(repo), "init", "--kind", "software").returncode, 0)
            local = [sys.executable, str(repo / ".chimera" / "chimera.py")]

            # Configure real check
            legacy_policy(repo)
            yml = (repo / "chimera.yml").read_text(encoding="utf-8")
            yml = re.sub(r"^always:.*$", "always: [smoke]", yml, flags=re.M)
            yml = re.sub(
                r"^checks:.*$",
                "checks:\n  smoke:\n    command: [python3, -c, \"import pathlib; assert pathlib.Path('src/audio/engine.js').exists()\"]\n    covers: ['src/**']",
                yml,
                flags=re.M,
            )
            (repo / "chimera.yml").write_text(yml, encoding="utf-8")
            subprocess.run(local + ["new", "feature", "Play Sound"], cwd=repo, check=True, capture_output=True)
            feat = repo / "knowledge/product/FEAT-001-play-sound.md"
            feat.write_text(
                feat.read_text(encoding="utf-8").replace("status: draft", "status: active")
                .replace("summary: One sentence.", "summary: Pressing play produces sound.")
                .replace("Actor, trigger, observable outcome, exceptions.", "The player presses play and hears the loop.")
                .replace("Behavioral examples, including failure cases.", "Play starts audio; a muted track stays silent."),
                encoding="utf-8",
            )

            def write_task(tid, fname, title, owns, deps=()):
                o = "[" + ", ".join(f'"{x}"' for x in owns) + "]" if owns else "[]"
                d = "[" + ", ".join(deps) + "]" if deps else "[]"
                (repo / "knowledge" / "tasks" / fname).write_text(
                    f"---\nid: {tid}\ntype: task\ntitle: {title}\nsummary: {title}.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Works.\nimplements: [FEAT-001]\nconstrained_by: []\ndepends_on: {d}\n"
                    f"owns: {o}\nskills: [build/implement, verify/tests]\nacceptance:\n"
                    f"- id: AC-1\n  source: [FEAT-001]\n  expect: Smoke passes.\n  method: automated\n  check: smoke\n---\n",
                    encoding="utf-8",
                )

            write_task("TASK-001", "TASK-001-audio.md", "Audio", ["src/audio/**"])
            write_task("TASK-002", "TASK-002-ui.md", "UI", ["src/ui/"])
            write_task("TASK-003", "TASK-003-overlap.md", "Overlap", ["src/audio/synth.js"])
            write_task("TASK-004", "TASK-004-dep.md", "Dep", ["src/mix/**"], deps=["TASK-001"])
            write_task("TASK-005", "TASK-005-no-owns.md", "NoOwns", [])

            r_all = subprocess.run(local + ["ready", "--all"], cwd=repo, capture_output=True, text=True)
            self.assertEqual(r_all.returncode, 0, r_all.stdout + r_all.stderr)
            self.assertIn("TASK-001", r_all.stdout)
            self.assertIn("TASK-002", r_all.stdout)
            self.assertIn("overlaps owns with TASK-001", r_all.stdout)
            self.assertIn("TASK-005 has no owns: declared", r_all.stdout)
            self.assertIn("Blocked:", r_all.stdout)

            # Initialize Git before committing records -> brief warns about uncommitted records
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            b_dirty = subprocess.run(local + ["brief", "TASK-001", "--role", "engineer"], cwd=repo, capture_output=True, text=True)
            self.assertEqual(b_dirty.returncode, 0, b_dirty.stderr)
            self.assertIn("Subagent name: Engineer TASK-001", b_dirty.stdout)
            self.assertIn("Worktree note:", b_dirty.stdout)

            b_ver = subprocess.run(local + ["brief", "TASK-001", "--role", "verifier"], cwd=repo, capture_output=True, text=True)
            self.assertIn("Subagent name: Verifier TASK-001", b_ver.stdout)
            self.assertIn("observe TASK-001", b_ver.stdout)
            b_mnt = subprocess.run(local + ["brief", "TASK-001", "--role", "maintainer"], cwd=repo, capture_output=True, text=True)
            self.assertIn("reconcile affected ARCH/OPS records during the task before finish", b_mnt.stdout)

            # check-scope tests
            self.assertEqual(subprocess.run(local + ["check-scope", "TASK-001", "--files", "src/audio/engine.js"], cwd=repo).returncode, 0)
            self.assertEqual(subprocess.run(local + ["check-scope", "TASK-001", "--files", "src/ui/panel.js"], cwd=repo).returncode, 1)
            self.assertEqual(subprocess.run(local + ["check-scope", "TASK-001", "--files", "../outside.txt"], cwd=repo).returncode, 2)

            # Commit base and start tasks
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=repo, check=True)
            subprocess.run(local + ["start", "TASK-001"], cwd=repo, check=True, capture_output=True)
            subprocess.run(local + ["start", "TASK-002"], cwd=repo, check=True, capture_output=True)

            wt1, wt2, wt_bad = td / "wt1", td / "wt2", td / "wt_bad"
            for br, wt in (("eng/t1", wt1), ("eng/t2", wt2), ("eng/bad", wt_bad)):
                subprocess.run(["git", "worktree", "add", "-q", "-b", br, str(wt)], cwd=repo, check=True)

            (wt1 / "src/audio").mkdir(parents=True)
            (wt1 / "src/audio/engine.js").write_text("export const v = 1;\n", encoding="utf-8")
            # Uncommitted worktree rejected
            self.assertEqual(subprocess.run(local + ["integrate", str(wt1), "--task", "TASK-001"], cwd=repo, capture_output=True).returncode, 2)
            subprocess.run(["git", "add", "-A"], cwd=wt1, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "audio"], cwd=wt1, check=True)

            (wt2 / "src/ui").mkdir(parents=True)
            (wt2 / "src/ui/panel.js").write_text("export const ui = 1;\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=wt2, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "ui"], cwd=wt2, check=True)

            (wt_bad / "src/ui").mkdir(parents=True)
            (wt_bad / "src/ui/leak.js").write_text("bad\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=wt_bad, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "leak"], cwd=wt_bad, check=True)

            # Scope leak blocked
            self.assertEqual(subprocess.run(local + ["integrate", str(wt_bad), "--task", "TASK-001"], cwd=repo, capture_output=True).returncode, 1)
            self.assertFalse((repo / "src/ui/leak.js").exists())

            # Dry run + staged multi-task integration -> land (auto-retires merged worktrees)
            self.assertEqual(subprocess.run(local + ["integrate", str(wt1), "--task", "TASK-001", "--no-merge"], cwd=repo, capture_output=True).returncode, 0)
            self.assertFalse((repo / "src/audio/engine.js").exists())
            r_int1 = subprocess.run(local + ["integrate", str(wt1), "--task", "TASK-001"], cwd=repo, capture_output=True, text=True)
            self.assertEqual(r_int1.returncode, 0, r_int1.stdout + r_int1.stderr)
            r_int2 = subprocess.run(local + ["integrate", str(wt2), "--task", "TASK-002"], cwd=repo, capture_output=True, text=True)
            self.assertEqual(r_int2.returncode, 0, r_int2.stdout + r_int2.stderr)
            # Main checkout stays clean until land runs
            self.assertFalse((repo / "src/audio/engine.js").exists())
            self.assertFalse((repo / "src/ui/panel.js").exists())
            r_land = subprocess.run(local + ["land"], cwd=repo, capture_output=True, text=True)
            self.assertEqual(r_land.returncode, 0, r_land.stdout + r_land.stderr)
            self.assertTrue((repo / "src/audio/engine.js").is_file())
            self.assertTrue((repo / "src/ui/panel.js").is_file())

    def test_nongit_integrate_respects_owns(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            ng = td / "ng"
            ng.mkdir()
            self.assertEqual(run_cli("--root", str(ng), "init", "--kind", "software").returncode, 0)
            legacy_policy(ng)
            yml = (ng / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace("checks:\n", "checks:\n  ok:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n")
            (ng / "chimera.yml").write_text(yml, encoding="utf-8")
            (ng / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (ng / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (ng / "knowledge/tasks/TASK-001-ng.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: NG\nsummary: NG.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/mod/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", str(ng), "start", "TASK-001").returncode, 0)
            ok_stage = td / "ok_stage"
            (ok_stage / "src/mod").mkdir(parents=True)
            (ok_stage / "src/mod/a.py").write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", str(ng), "integrate", str(ok_stage), "--task", "TASK-001").returncode, 0)
            self.assertTrue((ng / "src/mod/a.py").is_file())

            bad_stage = td / "bad_stage"
            (bad_stage / "other").mkdir(parents=True)
            (bad_stage / "other/b.py").write_text("x = 2\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", str(ng), "integrate", str(bad_stage), "--task", "TASK-001").returncode, 1)
            self.assertFalse((ng / "other/b.py").exists())

    def test_crash_recovery_for_interrupted_start_and_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            legacy_policy(root)
            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/rules/RULE-001.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Clean\nsummary: Clean.\nstatus: active\nauthority: Owner\nsource: Policy\n---\n",
                encoding="utf-8",
            )
            task_file = root / "knowledge/tasks/TASK-001-doc.md"
            task_file.write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Doc\nsummary: Write doc.\nstatus: ready\nowner: owner\n"
                "mode: standard\noutcome: Clean doc.\nskills: [build/produce]\nacceptance:\n"
                "- id: AC-1\n  source: [RULE-001]\n  expect: No placeholders.\n  method: automated\n  check: no-placeholders\n---\n",
                encoding="utf-8",
            )
            (root / "deliverables").mkdir()
            (root / "deliverables/guide.md").write_text("# Guide\n\nClean text.\n", encoding="utf-8")

            # 1. Interrupted start: start.json saved, task status still 'ready'
            proj = Project(root)
            self.assertEqual(start(proj, "TASK-001"), 0)
            set_field(task_file, "status", "ready")
            proj2 = Project(root)
            self.assertEqual(start(proj2, "TASK-001"), 0)
            self.assertEqual(Project(root).task("TASK-001").status, "active")

            # 2. Interrupted finish (upgrade): finish.json written BEFORE status flips to accepted
            proj3 = Project(root)
            with mock.patch("chimera_engine.local_work.set_field", side_effect=OSError("simulated crash")):
                with self.assertRaises(OSError):
                    finish(proj3, "TASK-001")
            report_path = state_dir(proj3) / "TASK-001" / "finish.json"
            self.assertTrue(report_path.is_file())
            self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["result"], "verified")
            self.assertEqual(Project(root).task("TASK-001").status, "active")

            # Complete finish cleanly -> accepted, then break deliverable and simulate crash on save:
            # downgrade accepted -> active MUST happen BEFORE finish.json write so failed task never stays accepted.
            self.assertEqual(finish(Project(root), "TASK-001"), 0)
            self.assertEqual(Project(root).task("TASK-001").status, "accepted")
            (root / "deliverables/guide.md").write_text("# Guide\n\nTODO broken.\n", encoding="utf-8")
            with mock.patch("chimera_engine.local_work.save", side_effect=OSError("simulated disk crash")):
                with self.assertRaises(OSError):
                    finish(Project(root), "TASK-001")
            self.assertEqual(Project(root).task("TASK-001").status, "active")

    def test_init_upgrade_preserves_project_files_and_custom_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            orig_yml = (root / "chimera.yml").read_text(encoding="utf-8") + "\n# custom project comment\n"
            (root / "chimera.yml").write_text(orig_yml, encoding="utf-8")
            orig_proj = "# Custom Project\n"
            (root / "PROJECT.md").write_text(orig_proj, encoding="utf-8")
            custom_tpl = root / ".agents/skills/chimera/assets/templates/custom_note.md"
            custom_tpl.write_text("# Keep me\n", encoding="utf-8")
            # Simulate older engine version
            (root / ".chimera/chimera_engine/__init__.py").write_text('VERSION = "0.9.0"\n', encoding="utf-8")

            up1 = run_cli("--root", tmp, "init", "--upgrade")
            self.assertEqual(up1.returncode, 0, up1.stdout + up1.stderr)
            self.assertIn(f'VERSION = "{VERSION}"', (root / ".chimera/chimera_engine/__init__.py").read_text(encoding="utf-8"))
            self.assertEqual((root / "chimera.yml").read_text(encoding="utf-8"), orig_yml)
            self.assertEqual((root / "PROJECT.md").read_text(encoding="utf-8"), orig_proj)
            self.assertTrue(custom_tpl.is_file())

            # Repeating upgrade is safe and doctor stays healthy
            up2 = run_cli("--root", tmp, "init", "--upgrade")
            self.assertEqual(up2.returncode, 0, up2.stdout + up2.stderr)
            doc = run_cli("--root", tmp, "doctor")
            self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", doc.stdout)

            # Upgrade refuses skills_root resolving outside project root
            outside = root.parent / "shared_skill_escape"
            outside.mkdir(exist_ok=True)
            (outside / "SKILL.md").write_text("# Do not touch\n", encoding="utf-8")
            bad_up = run_cli("--root", tmp, "init", "--upgrade", "--skills-root", "../shared_skill_escape")
            self.assertEqual(bad_up.returncode, 2)
            self.assertIn("outside project root", bad_up.stderr)
            self.assertEqual((outside / "SKILL.md").read_text(encoding="utf-8"), "# Do not touch\n")

    def test_gate_checks_only_and_policy_version_message(self):
        with self.assertRaises(ChimeraError) as ctx:
            Policy({"version": 99})
        self.assertIn("unsupported chimera.yml policy schema version 99", str(ctx.exception))

        repo = Repo()
        try:
            repo.branch()
            repo.claim()
            repo.task("status", "verified")
            repo.commit("ready for checks")
            # checks_only on a trusted runner prints an honest split-gate label (not "local preview")
            res = run_gate(repo.root, FakePlatform("builder-bot", approvals=(), trusted=True), "main", checks_only=True)
            self.assertTrue(res.passed, res.render())
            self.assertIn("T-VALIDATOR", res.verification)
            self.assertIn("checks only", res.render())
            self.assertNotIn("local preview", res.render())
            gov = run_gate(repo.root, FakePlatform("builder-bot", approvals=(), trusted=True), "main", run_checks=False)
            self.assertIn("governance only", gov.render())
            self.assertNotIn("local preview", gov.render())
            # Mutually exclusive CLI flags fail cleanly
            both = run_cli("--root", str(repo.root), "gate", "--no-checks", "--checks-only")
            self.assertEqual(both.returncode, 2)
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
