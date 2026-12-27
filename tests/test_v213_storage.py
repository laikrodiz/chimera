"""2.13. Only disposable projects. Verify actual transitions, including interrupted writes."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import test_v2100
from chimera_engine import cli, parallel_run, storage, verify
from chimera_engine.records import Project


class Retirement(unittest.TestCase):
    def setUp(self):
        g = self.g = test_v2100.Storage()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.task("T-B", "Book", [1])
        g.change("knowledge/T-B.md", owns=["deliverables/book.md"])

    def next_wave(self):
        self.g.cli("plan", "feature", "T-B", stdin="Book")
        return self.g.prepare("T-B")

    def hold(self):
        g = self.g
        g.begin()
        self.scratch = Path(g.cli("scratch", "T-A").strip())
        g.put(self.scratch / "capture", "disposable")
        with g.edit.open(), (self.scratch / "capture").open():
            report = g.cli("collect", "T-A")
            self.assertIn("REQUEST VERIFIED", report)
            self.assertIn("in use", report)
            self.assertIn("retry", report)
            self.assertNotIn(str(g.root), report)
        self.assertTrue(g.worker.is_dir() and self.scratch.is_dir())

    def test_idle_retry_before_dispatch_no_test_run_no_rewritten_evidence(self):
        g = self.g
        self.hold()
        saved = g.folder("T-A") / "finish.json"
        stamp = saved.stat().st_mtime_ns
        g.cli("status", "T-A", "--handoff")
        g.cli("doctor", "--storage")
        self.assertTrue(g.worker.exists() and self.scratch.exists())
        g.cli("plan", "feature", "T-B", stdin="Book")
        with patch.object(verify, "run_once", side_effect=AssertionError("ran a check")), \
                patch.object(storage, "in_use", wraps=storage.in_use) as probe, \
                redirect_stderr(StringIO()), redirect_stdout(StringIO()) as out:
            self.assertEqual(cli.main(["--root", str(g.root), "wave", "--prepare", "T-B"]), 0)
        self.assertIn("T-B", json.loads(out.getvalue()))
        self.assertEqual(probe.call_count, 1)
        self.assertFalse(g.worker.exists() or self.scratch.exists())
        self.assertEqual(stamp, saved.stat().st_mtime_ns)

    def test_unrelated_success_reclaims_without_rechecking_previous_task(self):
        g = self.g
        self.hold()
        g.cli("plan", "feature", "T-B", stdin="Book")
        g.cli("start", "T-B")
        g.put("deliverables/book.md", "Booking")
        out = g.cli("finish", "T-B")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertIn("Storage cleared", out)
        self.assertFalse(g.worker.exists() or self.scratch.exists())
        with patch.object(storage, "in_use", side_effect=AssertionError("no candidate")), \
                redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["--root", str(g.root), "finish", "T-B"]), 0)

    def test_held_copy_rechecks_worker_and_scratch(self):
        g = self.g
        self.hold()
        g.edit.write_text("late")
        g.put(self.scratch / "later", "only copy")
        self.next_wave()
        self.assertEqual(g.edit.read_text(), "late")
        self.assertEqual((self.scratch / "later").read_text(), "only copy")

    def test_held_copy_rechecks_destination_and_pin(self):
        g = self.g
        self.hold()
        g.put("deliverables/guide.md", "replaced")
        g.put(self.scratch / ".keep", "active")
        self.next_wave()
        self.assertTrue(g.edit.exists() and (self.scratch / ".keep").exists())

    def test_still_busy_kept_until_next_success(self):
        g = self.g
        self.hold()
        with g.edit.open():
            self.next_wave()
            self.assertTrue(g.worker.exists())
            self.assertFalse(self.scratch.exists())
        g.put(g.folder("T-B") / "engineer/deliverables/book.md", "Book")
        g.cli("collect", "T-B")
        self.assertFalse(g.worker.exists())

    def test_hold_reason_names_unmanaged_file_without_showing_content(self):
        g = self.g
        g.begin()
        g.put(g.worker / "node_modules/private-note", "keep this private")
        out = g.cli("collect", "T-A")
        self.assertIn("Storage kept", out)
        self.assertIn("node_modules/private-note", out)
        self.assertNotIn("keep this private", out)
        self.next_wave()
        self.assertTrue((g.worker / "node_modules/private-note").is_file())

    def interrupted(self, stage):
        """Stop in the installed engine, leaving only data an interrupted process would leave."""
        g = self.g
        g.begin()
        self.scratch = Path(g.cli("scratch", "T-A").strip())
        g.put(self.scratch / "capture", "temporary")
        g.put(self.scratch / "report", "temporary")
        script = """
import os, sys
sys.path.insert(0, '.chimera')
from chimera_engine import cli, retire
mode = sys.argv[1]
real = retire.Snapshot.remove
def stop(tree):
    if mode == 'worker' and tree.path.name != 'engineer':
        return real(tree)
    if mode == 'slot':
        real(tree)
        os._exit(77)
    unlink = os.unlink
    def first(name, **kwargs):
        unlink(name, **kwargs)
        os._exit(77)
    os.unlink = first
    real(tree)
retire.Snapshot.remove = stop
sys.exit(cli.main(['collect', 'T-A']))
"""
        p = subprocess.run([sys.executable, "-B", "-c", script, stage], cwd=g.root, capture_output=True)
        self.assertEqual(p.returncode, 77, p.stderr)
        self.assertTrue((g.folder("T-A") / "request.json").exists())

    def test_interrupted_worker_removal_resumes(self):
        self.interrupted("worker")
        g = self.g
        self.assertTrue(g.worker.exists())
        self.next_wave()
        self.assertFalse(g.worker.exists())
        self.assertEqual((g.root / "deliverables/guide.md").read_text(), "Find a service.\n")

    def test_interrupted_worker_rejects_late_file(self):
        self.interrupted("worker")
        f = self.g.worker / "node_modules/save"
        self.g.put(f, "new")
        self.next_wave()
        self.assertEqual(f.read_text(), "new")
        # A partial automatic retirement removed some inputs. They were not worker deletions.
        item = next(i for i in self.g.preview()["candidates"] if "T-A/engineer" in i["path"])
        self.assertEqual(item["deleted"], 0)
        self.g.reply(self.g.preview())
        self.assertFalse(self.g.worker.exists())
        self.assertFalse(list((self.g.local / "retire").glob("*.held")))

    def test_interrupted_scratch_removal_resumes(self):
        self.interrupted("scratch")
        self.assertEqual(len(list(self.scratch.iterdir())), 1)
        self.next_wave()
        self.assertFalse(self.scratch.parent.exists())

    def test_interrupted_scratch_rejects_changed_remnant(self):
        self.interrupted("scratch")
        remaining = next(self.scratch.iterdir())
        remaining.write_text("updated")
        self.next_wave()
        self.assertEqual(remaining.read_text(), "updated")
        # A permanent refusal needs human review. Further successes must not scan it again.
        with patch.object(storage, "in_use", side_effect=AssertionError("repeated process lookup")):
            storage.retire(Project(self.g.root), [], retry=True)
        self.assertEqual(remaining.read_text(), "updated")

    def test_interrupted_empty_slot_is_retired_only_with_its_record(self):
        self.interrupted("slot")
        self.assertTrue((self.scratch.parent / "owner.json").exists())
        self.assertFalse(self.scratch.exists())
        self.next_wave()
        self.assertFalse(self.scratch.parent.exists())

    def interrupt_direct(self, *, partial=False):
        g = self.g
        path = Path(g.cli("scratch").strip())
        g.put(path / "capture", "disposable")
        g.put(path / "report", "diagnostics")
        g.put("deliverables/guide.md", "Done.")

        def interrupt(tree):
            if partial:
                (path / "capture").unlink()
            else:
                tree.remove()
            raise OSError("test interruption")

        with patch.object(storage, "discard", side_effect=interrupt), \
                redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["--root", str(g.root), "finish"]), 0)
        return path

    def test_direct_slot_recovers_when_reopened(self):
        g = self.g
        path = self.interrupt_direct()
        self.assertFalse(path.exists())
        self.assertEqual(Path(g.cli("scratch").strip()), path)
        self.assertTrue(path.is_dir())

    def test_empty_slot_recovers_after_temporary_process_scan_failure(self):
        path = self.interrupt_direct()
        with patch.object(storage, "in_use", side_effect=OSError("temporarily unavailable")), \
                redirect_stderr(StringIO()):
            storage.retire(Project(self.g.root), [], retry=True)
        self.assertTrue((path.parent / "owner.json").is_file())
        self.assertEqual(Path(self.g.cli("scratch").strip()), path)
        self.assertTrue(path.is_dir())

    def test_busy_log_growth_needs_review_but_never_repeated_scans(self):
        g = self.g
        path = Path(g.cli("scratch").strip())
        g.put("deliverables/guide.md", "Done.")
        with (path / "log").open("w") as stream:
            stream.write("start")
            stream.flush()
            g.cli("finish")
            stream.write(" end")
            stream.flush()
            g.cli("finish")
            self.assertTrue(path.exists())
        g.cli("finish")
        self.assertEqual((path / "log").read_text(), "start end")
        with patch.object(storage, "in_use", side_effect=AssertionError("permanent hold scanned again")), \
                redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["--root", str(g.root), "finish"]), 0)
        g.reply(g.preview())
        self.assertEqual(Path(g.cli("scratch").strip()), path)

    def test_late_file_in_held_scratch_survives_repeated_success(self):
        g = self.g
        path = Path(g.cli("scratch").strip())
        g.put("deliverables/guide.md", "Done.")
        g.put(path / "capture", "disposable")
        with (path / "capture").open():
            g.cli("finish")
        g.put(path / "important", "unique data")
        for _ in range(3):
            g.cli("finish")
            self.assertEqual((path / "important").read_text(), "unique data")
        self.assertIn("inspect", g.cli("scratch", ok=False))
        preview = g.preview()
        item = preview["candidates"][0]
        self.assertIn("held", item["warning"])
        self.assertEqual(item["saved"], item["files"])
        self.assertEqual(item["action"], "archive")
        self.assertFalse((g.root / item["recovery"]).exists())
        g.reply(preview)
        with ZipFile(g.root / item["recovery"]) as backup:
            self.assertEqual(backup.read("important"), b"unique data")
        self.assertTrue(Path(g.cli("scratch").strip()).is_dir())

    def test_removed_slot_cannot_block_a_new_disposable_directory(self):
        path = self.interrupt_direct(partial=True)
        (path / "report").write_text("changed")
        self.g.cli("finish")
        self.g.cli("scratch", ok=False)
        shutil.rmtree(path.parent)  # Simulate the owner clearing the already inspected test folder.
        self.assertEqual(Path(self.g.cli("scratch").strip()), path)
        self.assertTrue(path.is_dir())

    def test_preview_before_retry_preserves_changed_scratch_on_approval(self):
        g = self.g
        path = Path(g.cli("scratch").strip())
        g.put("deliverables/guide.md", "Done.")
        g.put(path / "capture", "open")
        with (path / "capture").open():
            g.cli("finish")
        g.put(path / "kept", "draft")
        old = g.preview()
        self.assertIn("held", old["candidates"][0]["warning"])
        g.put(path / "kept", "later change")
        g.reply(old, ok=False)
        self.assertEqual((path / "kept").read_text(), "later change")

    def test_reopening_held_scratch_checks_for_new_files_before_reuse(self):
        g = self.g
        path = Path(g.cli("scratch").strip())
        g.put("deliverables/guide.md", "Done.")
        g.put(path / "capture", "disposable")
        with (path / "capture").open():
            g.cli("finish")
        g.put(path / "important", "unique data")
        self.assertIn("inspect", g.cli("scratch", ok=False))
        g.cli("finish")
        self.assertEqual((path / "important").read_text(), "unique data")

    def test_worker_scratch_drift_stays_protected_on_same_request_repetition(self):
        g = self.g
        self.hold()
        note = g.worker / ".chimera/local/scratch/late"
        g.put(note, "keep")
        for _ in range(2):
            g.cli("finish", "T-A")
        self.assertEqual(note.read_text(), "keep")

    def test_disputed_partial_is_not_reinspected_on_every_success(self):
        path = self.interrupt_direct(partial=True)
        (path / "report").write_text("new information")
        self.g.cli("finish")
        with patch.object(storage, "in_use", side_effect=AssertionError("permanent hold scanned again")), \
                redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["--root", str(self.g.root), "finish"]), 0)
        self.assertTrue((path / "report").exists())

    def test_held_partial_slot_cannot_be_silently_reused(self):
        path = self.interrupt_direct(partial=True)
        (path / "report").write_text("new information")
        with redirect_stderr(StringIO()):
            storage.retire(Project(self.g.root), [], retry=True)
        self.assertIn("inspect", self.g.cli("scratch", ok=False))
        self.assertEqual((path / "report").read_text(), "new information")
        self.g.reply(self.g.preview())
        self.assertEqual(Path(self.g.cli("scratch").strip()), path)

    def test_double_isolation_is_blocked_before_start(self):
        g = self.g
        g.focus()
        parallel_run.save_run(g.root, dict(run_id="r", status="active", branch="main", base="base",
                              integration_branch="work", integration_path=str(g.root / "stage"),
                              tasks={"T-A": {"worktree": "elsewhere"}}))
        out = g.prepare("T-A", ok=False)
        self.assertIn("T-A", out)
        self.assertIn("Git", out)
        self.assertFalse((g.folder("T-A") / "start.json").exists())
        self.assertFalse(g.worker.exists())

    def test_preserved_paths_stay_discoverable_without_flooding_the_board(self):
        g = self.g
        kept = []
        for index in range(10):
            folder = g.local / "worktrees" / f"held-{index}"
            folder.mkdir(parents=True)
            kept.append(dict(task="T-A", path=str(folder), reason="in use"))
        g.put(g.local / "retained-worktrees.json", json.dumps(kept))
        board = g.cli("status")
        self.assertIn("retained-worktrees.json", board)
        self.assertIn("held-0", board)
        self.assertNotIn("held-9", board)
        self.assertIn("retained-worktrees.json", g.cli("doctor", "--storage"))

    def test_rejected_worker_deletion_can_fall_back_to_git(self):
        g = self.g
        subprocess.run(["git", "init", "-q"], cwd=g.root, check=True)
        g.put("deliverables/guide.md", "old")
        g.begin()
        g.edit.unlink()
        self.assertIn("Git integration", g.cli("collect", "T-A", ok=False))
        with patch.object(parallel_run, "integrate_git", return_value=0) as integrate, redirect_stderr(StringIO()):
            self.assertEqual(cli.main(["--root", str(g.root), "integrate", "branch", "--task", "T-A"]), 0)
        integrate.assert_called_once()
        self.assertTrue(g.worker.exists())

    def test_unrelated_git_assignment_does_not_block_independent_copy(self):
        g = self.g
        g.focus()
        parallel_run.save_run(g.root, dict(run_id="r", status="active", branch="main", base="base",
                              integration_branch="work", integration_path=str(g.root / "stage"),
                              tasks={"T-B": {"worktree": "elsewhere"}}))
        self.assertIn("T-A", g.prepare("T-A"))

    def test_no_retry_of_disputed_or_unregistered_copy(self):
        g = self.g
        self.hold()
        (g.folder("T-A") / "workspace.json").unlink()
        self.next_wave()
        self.assertTrue(g.worker.is_dir())

    def test_held_copy_rejects_replaced_pointers(self):
        g = self.g
        self.hold()
        original = g.local / "kept-outside"
        g.worker.rename(original)
        g.worker.symlink_to(original, target_is_directory=True)
        self.next_wave()
        self.assertTrue(g.edit.is_file())
        self.assertTrue(g.worker.is_symlink())

    def test_unregistered_empty_slot_is_never_reclaimed(self):
        g = self.g
        slot = g.local / "scratch/direct"
        g.put(slot / "owner.json", "{}")
        g.cli("scratch", ok=False)
        self.assertEqual((slot / "owner.json").read_text(), "{}")

    def test_transient_process_failure_is_retried_without_verifying_again(self):
        g = self.g
        g.begin()
        with patch.object(storage, "in_use", side_effect=OSError("inspection unavailable")), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()) as err:
            self.assertEqual(cli.main(["--root", str(g.root), "collect", "T-A"]), 0)
        self.assertIn("inspection unavailable", err.getvalue())
        self.assertTrue(g.worker.exists())
        self.next_wave()
        self.assertFalse(g.worker.exists())

    def test_permanent_hold_does_not_keep_triggering_maintenance(self):
        g = self.g
        self.hold()
        g.edit.write_text("changed")
        g.cli("plan", "feature", "T-B", stdin="Book")
        g.cli("start", "T-B")
        g.put("deliverables/book.md", "Book")
        self.assertIn("Storage kept", g.cli("finish", "T-B"))
        self.assertEqual(g.edit.read_text(), "changed")
        with patch.object(storage, "in_use", side_effect=AssertionError("permanent hold scanned again")), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(cli.main(["--root", str(g.root), "finish", "T-B"]), 0)

    def test_bad_records_cannot_starve_other_cleanup(self):
        g = self.g
        self.hold()
        for i in range(8):
            marker = g.local / "retire" / f"bad{i}.json"
            g.put(marker, "{")
            os.utime(marker, (1, 1))
        self.next_wave()
        g.put("deliverables/book.md", "Book")
        g.cli("finish", "T-B")
        self.assertFalse(g.worker.exists() or self.scratch.exists())
        with patch.object(storage, "in_use", side_effect=AssertionError("invalid records caused recheck")):
            storage.retire(Project(g.root), [], retry=True)

    def test_crash_after_final_rmdir_leaves_no_stuck_ticket(self):
        self.interrupted("slot")
        (self.scratch.parent / "owner.json").unlink()
        self.scratch.parent.rmdir()
        self.next_wave()
        self.assertFalse(list((self.g.local / "retire").glob("*.json")))
