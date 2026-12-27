"""Git integration must never delete work that Chimera cannot prove it created and can discard."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_v130 import git_commit_all, git_init, run_cli

from chimera_engine import parallel_run, retire
from chimera_engine.records import ChimeraError, Project

TASK = """---
id: {tid}
type: task
title: {tid}
summary: {tid}.
status: ready
owner: lead
mode: standard
outcome: Ok.
implements: [FEAT-001]
owns: ["src/{name}/**"]
acceptance:
- id: AC-1
  source: [FEAT-001]
  expect: Ok.
  method: automated
  check: ok
---
"""


class GitRetirement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.shared.cleanup)
        cls.template = repo = Path(cls.shared.name).resolve() / "repo"
        repo.mkdir()
        made = run_cli("--root", str(repo), "init", "--kind", "software")
        assert not made.returncode, made.stderr
        git_init(repo)
        policy = repo / "chimera.yml"
        policy.write_text(policy.read_text().replace(
            "checks:\n", "checks:\n  ok:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n"))
        with (repo / ".gitignore").open("a") as stream:
            stream.write("*.private\n")
        (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
        (repo / "knowledge/features/FEAT-001.md").write_text(
            "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n")
        for tid, name in (("TASK-001", "a"), ("TASK-002", "b")):
            (repo / f"knowledge/tasks/{tid}.md").write_text(TASK.format(tid=tid, name=name))
        git_commit_all(repo, "base")
        started = run_cli("--root", str(repo), "start", "TASK-001", "TASK-002")
        assert not started.returncode, started.stdout + started.stderr
        git_commit_all(repo, "started")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.repo = self.dir / "repo"
        shutil.copytree(self.template, self.repo, symlinks=True)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def cli(self, *args, code=0):
        result = run_cli("--root", str(self.repo), *args)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def worker(self, name="a", *, detached=False):
        path = self.dir / ("worker-" + name)
        self.git("worktree", "add", "-q", *(["--detach"] if detached else ["-b", "eng/" + name]), str(path))
        (path / "src" / name).mkdir(parents=True)
        (path / "src" / name / "one.py").write_text("value = 1\n")
        git_commit_all(path, name)
        return path

    def staged(self, *names, **options):
        """Integrate one checkout per name and return them with the run."""
        paths = []
        for name in names or ("a",):
            paths.append(self.worker(name, **options))
            self.cli("integrate", str(paths[-1]), "--task", {"a": "TASK-001", "b": "TASK-002"}[name], "--staged")
        run = json.loads(parallel_run.run_manifest_path(self.repo).read_text())
        return (*paths, Path(run["integration_path"]), run)

    def retained(self):
        return {item["path"]: item["reason"] for item in parallel_run.retained_worktrees(self.repo)}

    def reachable(self, commit):
        return self.git("for-each-ref", "--contains", commit, "--format=%(refname)")

    def test_land_keeps_ignored_files_in_both_checkouts(self):
        worker, integration, _ = self.staged()
        for path in (worker, integration):
            (path / "settings.private").write_text("only copy")
        output = self.cli("land")
        for path in (worker, integration):
            self.assertEqual((path / "settings.private").read_text(), "only copy")
            self.assertIn(str(path), output)
        self.assertIn("settings.private", self.retained()[str(integration)])
        self.assertTrue((self.repo / "src/a/one.py").is_file())

    def test_land_removes_only_its_own_clean_checkout(self):
        first, second, integration, run = self.staged("a", "b")
        tip = self.git("rev-parse", "HEAD", cwd=integration)
        output = self.cli("land")
        self.assertFalse(integration.exists())
        self.assertTrue(first.is_dir() and second.is_dir())
        self.assertEqual(set(self.retained()), {str(first), str(second)})
        # The squash is still uncommitted, so the merge history needs its own ref.
        self.assertIn("refs/heads/" + run["integration_branch"], self.reachable(tip))
        self.assertIn(run["integration_branch"], output)

    def test_squash_keeps_detached_commits_reachable(self):
        worker, _, run = self.staged(detached=True)
        commit = self.git("rev-parse", "HEAD", cwd=worker)
        self.cli("land")
        self.assertTrue(worker.is_dir())
        self.git("worktree", "remove", str(worker))
        self.assertIn(run["integration_branch"], self.reachable(commit))

    def test_committed_land_drops_the_redundant_branch(self):
        _, integration, run = self.staged()
        tip = self.git("rev-parse", "HEAD", cwd=integration)
        self.cli("land", "--commit")
        self.assertFalse(integration.exists())
        self.assertEqual(self.git("branch", "--list", run["integration_branch"]), "")
        self.assertIn("refs/heads/main", self.reachable(tip))

    def test_one_checkout_for_two_tasks_is_listed_once(self):
        worker, integration, _ = self.staged()
        (worker / "src/b").mkdir()
        (worker / "src/b/two.py").write_text("two = 2\n")
        git_commit_all(worker, "second task")
        self.cli("integrate", str(worker), "--task", "TASK-002")
        output = self.cli("land")
        self.assertEqual(output.count(str(worker)), 1)
        self.assertFalse(integration.exists())
        self.assertTrue((self.repo / "src/b/two.py").is_file())

    def test_live_process_keeps_checkout(self):
        _, integration, _ = self.staged()
        process = subprocess.Popen([sys.executable, "-c", "print('up', flush=True); input()"], cwd=integration,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            process.stdout.readline()
            self.cli("land")
            self.assertTrue(integration.is_dir())
            self.assertIn("in use", self.retained()[str(integration)])
        finally:
            process.communicate("\n", timeout=10)

    def test_failed_process_inspection_keeps_checkout(self):
        for error in (ChimeraError("cannot inspect"), OSError("no lsof"), subprocess.TimeoutExpired("lsof", 5)):
            with self.subTest(type(error).__name__):
                self.setUp()
                _, integration, _ = self.staged()
                with mock.patch.object(retire, "in_use", side_effect=error):
                    self.assertEqual(parallel_run.land_run(Project(self.repo)), 0)
                self.assertTrue(integration.is_dir())
                self.assertIn(str(integration), self.retained())

    def test_change_during_process_inspection_keeps_checkout(self):
        def ignored(path):
            (path / "late.private").write_text("late")

        def committed(path):
            (path / "src/a/late.py").write_text("late = 1\n")
            git_commit_all(path, "late")

        for change in (ignored, committed):
            with self.subTest(change.__name__):
                self.setUp()
                _, integration, _ = self.staged()
                with mock.patch.object(retire, "in_use", side_effect=lambda paths: change(paths[0]) or set()):
                    self.assertEqual(parallel_run.land_run(Project(self.repo)), 0)
                self.assertTrue(integration.is_dir())
                self.assertIn(str(integration), self.retained())

    def test_abort_keeps_ignored_files_and_reports_every_checkout(self):
        worker, integration, _ = self.staged()
        (integration / "notes.private").write_text("only copy")
        self.cli("land", "--abort")
        self.assertIsNone(parallel_run.load_run(self.repo))
        self.assertEqual((integration / "notes.private").read_text(), "only copy")
        self.assertEqual(set(self.retained()), {str(worker), str(integration)})

    def test_abort_removes_clean_checkout_and_keeps_unmerged_branch(self):
        _, integration, run = self.staged()
        tip = self.git("rev-parse", "HEAD", cwd=integration)
        self.cli("land", "--abort")
        self.assertFalse(integration.exists())
        self.assertIn(run["integration_branch"], self.reachable(tip))

    def test_later_run_remembers_and_forgets_accurately(self):
        worker, integration, _ = self.staged()
        (integration / "notes.private").write_text("only copy")
        self.cli("land")
        self.git("add", "-A")
        self.git("commit", "-qm", "landed")
        second, newer, _ = self.staged("b")
        known = {item["path"] for item in parallel_run.load_run(self.repo)["preserved"]}
        self.assertEqual(known, {str(worker), str(integration)})
        output = self.cli("land", "--abort")
        self.assertNotIn(str(integration), output)  # Older entries are counted, not listed again.
        self.assertFalse(newer.exists())
        self.assertEqual(set(self.retained()), {str(worker), str(integration), str(second)})
        self.git("worktree", "remove", str(second))
        self.assertEqual(set(self.retained()), {str(worker), str(integration)})

    def test_manifest_written_by_an_older_version_is_carried_forward(self):
        old = self.dir / "old"
        old.mkdir()
        self.staged()
        manifest = parallel_run.run_manifest_path(self.repo)
        run = json.loads(manifest.read_text())
        run.update(status="landed", preserved=[dict(task="TASK-009", path=str(old), reason="dirty")])
        manifest.write_text(json.dumps(run))
        self.staged("b")
        self.assertEqual(self.retained()[str(old)], "dirty")

    def test_replaced_checkout_is_not_ours(self):
        _, integration, run = self.staged()
        self.git("worktree", "remove", str(integration))
        self.git("worktree", "add", "-q", str(integration), run["integration_branch"])
        self.cli("land", code=2)
        self.assertFalse((self.repo / "src/a/one.py").exists())
        self.cli("land", "--abort")
        self.assertTrue(integration.is_dir())
        self.assertIn(str(integration), self.retained())

    def test_redirected_git_file_is_not_ours(self):
        worker, integration, _ = self.staged()
        entry = (integration / ".git").read_text()
        (integration / ".git").write_text((worker / ".git").read_text())
        run_cli("--root", str(self.repo), "land")
        self.assertTrue(integration.is_dir() and worker.is_dir())
        (integration / ".git").write_text(entry)

    def test_locked_checkout_stays(self):
        _, integration, _ = self.staged()
        self.git("worktree", "lock", str(integration))
        self.cli("land", "--abort")
        self.assertTrue(integration.is_dir())
        self.assertIn("locked", self.retained()[str(integration)])

    def test_detached_integration_head_keeps_its_commit(self):
        _, integration, _ = self.staged()
        self.git("checkout", "-q", "--detach", cwd=integration)
        (integration / "src/a/two.py").write_text("two = 2\n")
        git_commit_all(integration, "resolved by hand")
        self.cli("land", "--abort")
        self.assertTrue(integration.is_dir())

    def test_abort_does_not_prune_an_unavailable_user_checkout(self):
        user = self.dir / "user"
        self.git("worktree", "add", "-q", "--detach", str(user))
        (user / "draft.txt").write_text("draft")
        git_commit_all(user, "detached draft")
        away = self.dir / "unmounted"

        def interrupted(*args):
            """Lose the integration checkout while the user's own checkout is unavailable."""
            shutil.rmtree(json.loads(parallel_run.run_manifest_path(self.repo).read_text())["integration_path"])
            user.rename(away)
            self.cli(*args)
            away.rename(user)
            self.assertEqual(self.git("log", "-1", "--format=%s", cwd=user), "detached draft")

        self.staged()
        interrupted("integrate", str(self.worker("b")), "--task", "TASK-002", "--staged")
        interrupted("land", "--abort")

    def test_abort_keeps_an_unreadable_manifest_and_its_checkout(self):
        _, integration, _ = self.staged()
        manifest = parallel_run.run_manifest_path(self.repo)
        manifest.write_text('{"bad": true}')
        self.cli("land", "--abort")
        self.assertFalse(manifest.exists())
        self.assertTrue(integration.is_dir())
        self.assertIn(str(integration), self.retained())
        saved = list(manifest.parent.glob("run-unreadable-*.json"))
        self.assertEqual([p.read_text() for p in saved], ['{"bad": true}'])

    def test_unreadable_retained_list_is_kept_and_reported(self):
        self.staged()
        ledger = parallel_run.retained_path(self.repo)
        ledger.write_text("not json")
        self.assertIn(str(ledger), self.retained())
        self.cli("land")
        self.assertIn("not json", [p.read_text() for p in ledger.parent.glob("retained-unreadable-*.json")])

    def test_keep_worktrees_records_the_integration_checkout(self):
        worker, integration, _ = self.staged()
        self.cli("land", "--keep-worktrees")
        self.assertEqual(set(self.retained()), {str(worker), str(integration)})

    def test_abort_after_landing_keeps_everything(self):
        _, integration, run = self.staged()
        self.cli("land", "--commit", "--keep-worktrees")
        manifest = parallel_run.run_manifest_path(self.repo)
        saved = manifest.read_text()
        self.assertIn("already landed", self.cli("land", "--abort", code=2))
        self.assertTrue(integration.is_dir())
        self.assertEqual(manifest.read_text(), saved)
        self.assertTrue(self.git("branch", "--list", run["integration_branch"]))

    def test_switched_checkout_never_reaches_main(self):
        for detached in (False, True):
            with self.subTest(detached=detached):
                self.setUp()
                _, integration, _ = self.staged()
                self.git("checkout", "-q", *(["--detach"] if detached else ["-b", "other"]), cwd=integration)
                (integration / "rogue.txt").write_text("rogue")
                git_commit_all(integration, "rogue")
                head = self.git("rev-parse", "HEAD")
                self.assertIn("integration branch", self.cli("land", "--commit", code=2))
                self.cli("integrate", str(self.worker("b")), "--task", "TASK-002", "--staged", code=2)
                self.assertEqual(self.git("rev-parse", "HEAD"), head)
                self.assertFalse((self.repo / "rogue.txt").exists())
                self.assertEqual(parallel_run.load_run(self.repo)["status"], "active")

    def test_resolution_commit_still_lands(self):
        _, integration, run = self.staged()
        run["owner"][0] += 1  # Device numbers can change after a restart.
        parallel_run.save_run(self.repo, run)
        (integration / "src/a/one.py").write_text("value = 2\n")
        git_commit_all(integration, "resolved by hand")
        self.cli("land", "--commit")
        self.assertEqual((self.repo / "src/a/one.py").read_text(), "value = 2\n")
        self.assertTrue(integration.is_dir())  # Deletion still needs the exact identity.

    def test_redirected_integration_path_is_refused(self):
        _, integration, _ = self.staged()
        elsewhere = self.dir / "elsewhere"
        for target in (elsewhere, self.dir / "absent"):
            with self.subTest(target.name):
                elsewhere.mkdir(exist_ok=True)
                if integration.is_symlink():
                    integration.unlink()
                else:
                    shutil.rmtree(integration)
                integration.symlink_to(target, target_is_directory=True)
                with self.assertRaises(ChimeraError):
                    parallel_run.land_run(Project(self.repo))
                self.assertTrue(integration.is_symlink() and elsewhere.is_dir())
                self.assertFalse((self.dir / "absent").exists())

    def test_abort_stops_when_a_missing_checkout_cannot_be_released(self):
        for problem in ("detached", "locked"):
            with self.subTest(problem):
                self.setUp()
                _, integration, run = self.staged()
                if problem == "detached":
                    self.git("checkout", "-q", "--detach", cwd=integration)
                    (integration / "src/a/two.py").write_text("two = 2\n")
                    git_commit_all(integration, "only here")
                else:
                    self.git("worktree", "lock", str(integration))
                tip = self.git("rev-parse", "HEAD", cwd=integration)
                shutil.rmtree(integration)
                self.assertIn(tip if problem == "detached" else "locked", self.cli("land", "--abort", code=2))
                self.assertEqual(parallel_run.load_run(self.repo)["run_id"], run["run_id"])
                self.assertTrue(self.git("branch", "--list", run["integration_branch"]))
                self.assertIn(str(integration), self.git("worktree", "list", "--porcelain"))
                # The advice in the message is enough to finish.
                if problem == "detached":
                    self.git("branch", "saved", tip)
                    self.git("worktree", "remove", str(integration))
                else:
                    self.git("worktree", "unlock", str(integration))
                self.cli("land", "--abort")
                self.assertIsNone(parallel_run.load_run(self.repo))
                self.assertTrue(self.reachable(tip))

    def test_run_record_cannot_name_another_checkout(self):
        _, integration, run = self.staged()
        user = self.dir / "user"
        self.git("worktree", "add", "-q", "-b", "mine", str(user))
        for change in (dict(integration_path=str(user), integration_branch="mine"),
                       dict(integration_path=str(user), integration_branch="mine", run_id=str(user))):
            with self.subTest(change):
                parallel_run.save_run(self.repo, {**run, **change})
                user.rename(self.dir / "away")
                self.cli("land", code=2)
                self.assertFalse(user.exists())
                self.cli("land", "--abort")
                (self.dir / "away").rename(user)
                self.assertEqual(self.git("branch", "--show-current", cwd=user), "mine")
                self.assertTrue(integration.is_dir())
                self.assertIn(str(integration), self.retained())

    def test_upstream_does_not_justify_deleting_the_branch(self):
        _, integration, run = self.staged()
        branch, tip = run["integration_branch"], self.git("rev-parse", "HEAD", cwd=integration)
        self.git("branch", "copy", branch)
        self.git("branch", "--set-upstream-to=copy", branch)
        self.cli("land")
        self.assertFalse(integration.exists())
        self.assertIn("refs/heads/" + branch, self.reachable(tip))

    def test_saving_records_keeps_other_files(self):
        _, _, run = self.staged()
        folder = parallel_run.run_manifest_path(self.repo).parent
        for name in ("run.tmp", "retained-worktrees.tmp"):
            (folder / name).write_text("mine")
        self.cli("land")
        self.assertEqual({(folder / n).read_text() for n in ("run.tmp", "retained-worktrees.tmp")}, {"mine"})

    def test_redirected_local_folder_is_refused(self):
        _, integration, _ = self.staged()
        local, moved = self.repo / ".chimera/local", self.dir / "moved"
        local.rename(moved)
        local.symlink_to(moved, target_is_directory=True)
        before = (moved / "run.json").read_bytes()
        for args in (("land",), ("land", "--abort")):
            self.cli(*args, code=2)
        self.assertEqual((moved / "run.json").read_bytes(), before)
        self.assertTrue((moved / "worktrees" / integration.name).is_dir())
        (moved / "run.json").unlink()
        self.cli("integrate", str(self.worker("b")), "--task", "TASK-002", "--staged", code=2)
        self.assertEqual(len(list((moved / "worktrees").iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
