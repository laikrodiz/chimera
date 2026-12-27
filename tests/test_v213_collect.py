"""Regressions for interrupted rolling collection recovery (item 3, first half)."""

import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v160
from chimera_engine import local_work, rolling, storage
from chimera_engine.records import ChimeraError, Project


class InterruptedCollection(unittest.TestCase):
    fixture = test_v160.Gates
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    change = fixture.change
    record = fixture.record
    task = fixture.task

    def folder(self, tid="T-A"):
        return self.root.resolve() / ".chimera/local/work" / tid

    def setup_software_plan(self, *, multi_file=False, with_dependent=False):
        self.change("chimera.yml", independent_review="off", coverage={"code_requires_command_check": True})
        self.log = self.root / ".chimera/local/runs.log"
        script = (
            "from pathlib import Path\n"
            f"log = Path({str(self.log)!r})\n"
            "log.parent.mkdir(parents=True, exist_ok=True)\n"
            "where = 'main' if Path.cwd().resolve() == Path("
            f"{str(self.root.resolve())!r}) else 'staged'\n"
            "with log.open('a') as h:\n"
            "    h.write(where + '\\n')\n"
            "assert Path('src/a.py').read_text().strip() == 'A = 2'\n"
        )
        if multi_file:
            script += "assert Path('src/a2.py').read_text().strip() == 'A2 = 2'\n"
        self.put("tests/check_a.py", script)
        self.put("src/a.py", "A = 1\n")
        if multi_file:
            self.put("src/a2.py", "A2 = 1\n")
        self.put("other.txt", "baseline\n")
        checks = {
            "check-a": {
                "command": [sys.executable, "-B", "tests/check_a.py"],
                "reusable": True,
                "covers": ["src/a.py", "src/a2.py"] if multi_file else ["src/a.py"],
            }
        }
        self.record("F-A", type="feature", status="active")
        owns = ["src/a.py", "src/a2.py"] if multi_file else ["src/a.py"]
        self.task("T-A", "Update A", [1])
        self.change(
            "knowledge/T-A.md",
            owns=owns,
            acceptance=[dict(id="AC-1", source=["F-A"], lines=[1], expect="A is 2", method="automated", check="check-a")],
        )
        if with_dependent:
            self.put("tests/check_c.py", "from pathlib import Path\nassert Path('src/c.py').read_text().strip() == 'C = 1'\n")
            self.put("tests/check_all.py", "from pathlib import Path\nassert Path('src/a.py').exists() and Path('src/c.py').exists()\n")
            checks["check-c"] = {
                "command": [sys.executable, "-B", "tests/check_c.py"],
                "reusable": True,
                "covers": ["src/c.py"],
            }
            checks["check-all"] = {
                "command": [sys.executable, "-B", "tests/check_all.py"],
                "reusable": True,
                "covers": ["src/a.py", "src/c.py"],
            }
            self.record("F-C", type="feature", status="active")
            self.task("T-C", "Update C", [2], depends_on=["T-A"])
            self.change(
                "knowledge/T-C.md",
                owns=["src/c.py"],
                acceptance=[dict(id="AC-1", source=["F-C"], lines=[2], expect="C is 1", method="automated", check="check-c")],
            )
            self.change("chimera.yml", checks=checks, always=[])
            self.cli("plan", "product", "T-A", "T-C", "--integration", "check-all", stdin="Update A.\nUpdate C.\n")
        else:
            self.change("chimera.yml", checks=checks, always=[])
            self.cli("plan", "feature", "T-A", stdin="Update A.\n")
        self.cli("start", "T-A")
        workers = json.loads(self.cli("wave", "T-A"))
        worker_root = Path(workers["T-A"]["root"])
        (worker_root / "src/a.py").write_text("A = 2\n")
        if multi_file:
            (worker_root / "src/a2.py").write_text("A2 = 2\n")
        return worker_root

    def interrupt_after_install(self):
        """Run collect until right after patch install, crashing before receipt."""
        with patch.object(storage, "collected", side_effect=RuntimeError("interrupted before receipt")):
            with self.assertRaisesRegex(RuntimeError, "interrupted before receipt"):
                rolling.collect(Project(self.root), "T-A")

    def runs(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_interrupted_install_cannot_be_accepted_by_finish_alone(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        self.assertIn("collect T-A", self.cli("status", "T-A", "--handoff"))
        self.assertIn("collect T-A", self.cli("status", "T-A"))
        self.assertIn("collect T-A", self.cli("finish", "T-A", ok=False))
        self.assertFalse((self.folder() / "request.json").exists())
        self.assertEqual(self.runs(), ["staged"])
        self.assertIn("REQUEST VERIFIED", self.cli("collect", "T-A"))
        self.assertEqual(self.runs(), ["staged", "main"])

    def test_runtime_change_reproves_staging_but_never_reinstalls(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        stamp = (self.root / "src/a.py").stat().st_mtime_ns
        with patch.dict(os.environ, PATH=os.environ["PATH"] + os.pathsep + str(self.folder())), \
                patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reinstall")):
            self.assertEqual(rolling.collect(Project(self.root), "T-A"), 0)
        self.assertEqual(self.runs(), ["staged", "staged", "main"])
        self.assertEqual((self.root / "src/a.py").stat().st_mtime_ns, stamp)

    def test_runtime_change_cannot_hide_new_staged_failure(self):
        worker = self.setup_software_plan()
        self.interrupt_after_install()
        with patch.dict(os.environ, PATH=os.environ["PATH"] + os.pathsep + str(self.folder())), \
                patch.object(rolling, "check_staged", side_effect=ChimeraError("new runtime rejected")):
            with self.assertRaisesRegex(ChimeraError, "new runtime rejected"):
                rolling.collect(Project(self.root), "T-A")
        self.assertTrue(worker.is_dir())
        self.assertTrue((self.folder() / "collecting.json").exists())
        self.assertFalse((self.folder() / "request.json").exists())

    def test_unused_intent_rechecks_without_approving_an_unowned_edit(self):
        self.setup_software_plan()
        original = local_work.save

        def stop(path, data, **options):
            original(path, data, **options)
            if path.name == "collecting.json":
                raise RuntimeError("before install")

        with patch.object(local_work, "save", side_effect=stop):
            with self.assertRaises(RuntimeError):
                rolling.collect(Project(self.root), "T-A")
        self.put("other.txt", "a later edit")
        self.assertIn("changed outside owns", self.cli("collect", "T-A", ok=False))
        self.assertEqual(self.runs(), ["staged", "staged"])
        self.assertFalse((self.folder() / "request.json").exists())
        self.assertEqual((self.root / "other.txt").read_text(), "a later edit")

    def test_do_not_overwrite_hardlinked_destination(self):
        worker = self.setup_software_plan()
        target = self.root / "src/a.py"
        alias = self.folder() / "private-note"
        os.link(target, alias)
        self.assertIn("linked", self.cli("collect", "T-A", ok=False))
        self.assertEqual(alias.read_text(), "A = 1\n")
        self.assertEqual((worker / "src/a.py").read_text(), "A = 2\n")

    @unittest.skipUnless(os.name == "posix", "advisory locks are POSIX-only")
    def test_active_collection_cannot_be_mistaken_for_interrupted_install(self):
        import fcntl
        self.setup_software_plan()
        with (self.folder() / "wave.json").open() as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertIn("in progress", self.cli("collect", "T-A", ok=False))
            self.assertFalse(self.runs())
            self.assertEqual((self.root / "src/a.py").read_text(), "A = 1\n")
        self.assertIn("REQUEST VERIFIED", self.cli("collect", "T-A"))

    def test_retry_after_install_before_receipt_skips_reapply_and_restaging(self):
        self.setup_software_plan(with_dependent=True)
        self.interrupt_after_install()

        # Installed in main, no receipt yet, task still active, dependent T-C blocked.
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 2\n")
        self.assertNotIn("collected", json.loads((self.folder() / "workspace.json").read_text()))
        self.assertTrue((self.folder() / "collecting.json").is_file())
        self.assertEqual(Project(self.root).task("T-A").status, "active")
        self.cli("start", "T-C", ok=False)
        self.assertEqual(self.runs(), ["staged"])

        # Retry via public CLI must not reapply patch or repeat staged verification,
        # but must issue receipt and run installed checks.
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            out = self.cli("collect", "T-A")
        self.assertIn("TASK VERIFIED", out)
        self.assertEqual(self.runs(), ["staged", "main"])
        self.assertFalse((self.folder() / "collecting.json").exists())
        ws = json.loads((self.folder() / "workspace.json").read_text())
        self.assertIn("src/a.py", ws["collected"])
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")

        # Dependent T-C can now start, complete, and final finish auto-retires T-A's copy.
        self.cli("start", "T-C")
        self.put("src/c.py", "C = 1\n")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-C"))
        self.assertFalse((self.folder("T-A") / "engineer").exists())

    def test_identical_bytes_without_intent_never_authorizes_collection(self):
        worker_root = self.setup_software_plan()
        shutil.copy2(worker_root / "src/a.py", self.root / "src/a.py")
        self.assertFalse((self.folder() / "collecting.json").exists())
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertNotIn("collected", json.loads((self.folder() / "workspace.json").read_text()))

    def test_partial_install_is_refused_and_preserves_files(self):
        self.setup_software_plan(multi_file=True)
        self.interrupt_after_install()
        # Simulate only src/a.py installed while src/a2.py remained at pre-install content.
        self.put("src/a2.py", "A2 = 1\n")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertTrue((self.folder() / "collecting.json").is_file())
        self.assertNotIn("collected", json.loads((self.folder() / "workspace.json").read_text()))
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 2\n")
        self.assertEqual((self.root / "src/a2.py").read_text(), "A2 = 1\n")

    def test_destination_mode_change_after_install_is_refused(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        target = self.root / "src/a.py"
        os.chmod(target, 0o755)
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertTrue((self.folder() / "collecting.json").is_file())

    def test_destination_content_change_and_symlink_substitution_are_refused(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        # Content tamper.
        self.put("src/a.py", "A = 999\n")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        # Symlink substitution to identical bytes.
        mirror = self.root / "mirror.py"
        mirror.write_text("A = 2\n")
        (self.root / "src/a.py").unlink()
        (self.root / "src/a.py").symlink_to("../mirror.py")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")

    def test_worker_edit_after_install_is_refused(self):
        worker_root = self.setup_software_plan()
        self.interrupt_after_install()
        (worker_root / "src/a.py").write_text("A = 3\n")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertTrue((self.folder() / "collecting.json").is_file())

    def test_worker_directory_substitution_is_refused(self):
        worker_root = self.setup_software_plan()
        self.interrupt_after_install()
        backup = worker_root.with_name("engineer-moved")
        worker_root.rename(backup)
        shutil.copytree(backup, worker_root)
        shutil.rmtree(backup)
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")

    def test_concurrent_destination_edit_outside_patch_is_refused(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        self.put("other.txt", "concurrent edit\n")
        # A disjoint sibling may legitimately have finished. The installed gate still
        # rejects an unowned file even when the repeated staging check passes.
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reinstalled")):
            self.assertEqual(rolling.collect(Project(self.root), "T-A"), 1)
        self.assertEqual(Project(self.root).task("T-A").status, "active")
        self.assertEqual((self.root / "other.txt").read_text(), "concurrent edit\n")
        self.assertEqual(self.runs(), ["staged", "staged"])
        self.assertFalse((self.folder() / "request.json").exists())

    def test_retry_after_receipt_before_finish_completes_without_reapply(self):
        self.setup_software_plan()
        with patch.object(local_work, "finish_many", side_effect=RuntimeError("interrupted during finish")):
            with self.assertRaisesRegex(RuntimeError, "interrupted during finish"):
                rolling.collect(Project(self.root), "T-A")
        self.assertIn("collected", json.loads((self.folder() / "workspace.json").read_text()))
        self.assertFalse((self.folder() / "collecting.json").exists())
        self.assertEqual(self.runs(), ["staged"])
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "main"])
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")

    def test_legacy_project_without_workspace_json_recovers(self):
        worker_root = self.setup_software_plan()
        (self.folder() / "workspace.json").unlink()
        shutil.rmtree(worker_root / ".chimera/local/scratch")
        with patch.object(storage, "collected", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                rolling.collect(Project(self.root), "T-A")
        self.assertTrue((self.folder() / "collecting.json").is_file())
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "main"])
        self.assertFalse((self.folder() / "collecting.json").exists())

    def test_corrupt_or_mismatched_intent_is_refused(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        intent_path = self.folder() / "collecting.json"
        raw = json.loads(intent_path.read_text())
        # Mutate wave binding in intent.
        raw["wave"] = "0" * 64
        intent_path.write_text(json.dumps(raw))
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        # Corrupt JSON.
        intent_path.write_text("{not json")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")

    def test_crash_before_install_runs_fresh_staging_and_succeeds(self):
        self.setup_software_plan()
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=RuntimeError("interrupted before install")):
            with self.assertRaisesRegex(RuntimeError, "interrupted before install"):
                rolling.collect(Project(self.root), "T-A")
        # Nothing entered main; retry cleans unused intent and succeeds via fresh staging + install.
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 1\n")
        rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 2\n")
        self.assertFalse((self.folder() / "collecting.json").exists())
        self.assertIn("collected", json.loads((self.folder() / "workspace.json").read_text()))

    def test_uncleaned_before_install_intent_runs_fresh_staging(self):
        self.setup_software_plan()
        # Simulate SIGKILL right after collecting.json is saved and before install writes anything.
        saved = {}
        orig_save = local_work.save

        def capture(path, data, *, first=False):
            orig_save(path, data, first=first)
            if Path(path).name == "collecting.json":
                saved["copy"] = Path(path).read_text()
                raise RuntimeError("hard stop after intent save")

        with patch.object(local_work, "save", side_effect=capture):
            with self.assertRaisesRegex(RuntimeError, "hard stop after intent save"):
                rolling.collect(Project(self.root), "T-A")
        # Restore collecting.json on disk while destination is still at pre-install state.
        (self.folder() / "collecting.json").write_text(saved["copy"])
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 1\n")
        self.assertEqual(self.runs(), ["staged"])

        rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "staged", "main"])
        self.assertEqual((self.root / "src/a.py").read_text(), "A = 2\n")
        self.assertFalse((self.folder() / "collecting.json").exists())

    def test_silent_receipt_failure_preserves_intent_and_recovers(self):
        self.setup_software_plan()
        with patch.object(storage, "collected", return_value=None):
            with self.assertRaisesRegex(ChimeraError, "receipt"):
                rolling.collect(Project(self.root), "T-A")
        self.assertTrue((self.folder() / "collecting.json").is_file())
        self.assertNotIn("collected", json.loads((self.folder() / "workspace.json").read_text()))
        self.assertEqual(Project(self.root).task("T-A").status, "active")

        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "main"])
        self.assertFalse((self.folder() / "collecting.json").exists())
        self.assertIn("collected", json.loads((self.folder() / "workspace.json").read_text()))

    def test_crash_after_receipt_before_intent_unlink_recovers(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        # Simulate workspace.json already receiving the receipt right before intent unlink crashed.
        base = json.loads((self.folder() / "wave.json").read_text())
        intent = json.loads((self.folder() / "collecting.json").read_text())
        storage.collected(self.folder() / "engineer", base, intent["changes"])
        self.assertTrue((self.folder() / "collecting.json").is_file())
        self.assertIn("collected", json.loads((self.folder() / "workspace.json").read_text()))

        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "main"])
        self.assertFalse((self.folder() / "collecting.json").exists())

    def test_new_file_install_interrupt_recovers_and_partial_refuses(self):
        worker_root = self.setup_software_plan(multi_file=True)
        # Remove src/a2.py before re-creating it only in the worker (new file creation).
        (self.root / "src/a2.py").unlink()
        (worker_root / "src/a2.py").unlink()
        base = json.loads((self.folder() / "wave.json").read_text())
        base.pop("src/a2.py", None)
        (self.folder() / "wave.json").write_text(json.dumps(base))
        (self.folder() / "workspace.json").write_text(json.dumps(storage.workspace(worker_root, base)))
        (worker_root / "src/a2.py").write_text("A2 = 2\n")

        self.interrupt_after_install()
        self.assertTrue((self.root / "src/a2.py").is_file())
        # Partial state: new file missing while modified file is already installed -> refuse.
        (self.root / "src/a2.py").unlink()
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        # Restore exact installed new file -> recovers cleanly without reapply.
        shutil.copy2(worker_root / "src/a2.py", self.root / "src/a2.py")
        with patch.object(rolling, "integrate_nongit_atomic", side_effect=AssertionError("reapplied patch")):
            rc = rolling.collect(Project(self.root), "T-A")
        self.assertEqual(rc, 0)
        self.assertEqual(self.runs(), ["staged", "main"])

    def test_intent_symlink_and_start_mutation_are_refused(self):
        self.setup_software_plan()
        self.interrupt_after_install()
        intent_path = self.folder() / "collecting.json"
        raw = intent_path.read_text()
        # Symlink substitution of collecting.json.
        target = self.folder() / "intent_copy.json"
        target.write_text(raw)
        intent_path.unlink()
        intent_path.symlink_to(target)
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        intent_path.unlink()
        intent_path.write_text(raw)
        # Mutate start.json (dispatch binding).
        start_path = self.folder() / "start.json"
        start = json.loads(start_path.read_text())
        start["started_at"] = "2099-01-01T00:00:00Z"
        start_path.write_text(json.dumps(start))
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertTrue(intent_path.is_file())

    def test_post_receipt_tamper_is_refused(self):
        self.setup_software_plan()
        with patch.object(local_work, "finish_many", side_effect=RuntimeError("interrupted during finish")):
            with self.assertRaisesRegex(RuntimeError, "interrupted during finish"):
                rolling.collect(Project(self.root), "T-A")
        self.put("src/a.py", "A = 999\n")
        with self.assertRaises(ChimeraError):
            rolling.collect(Project(self.root), "T-A")
        self.assertEqual(Project(self.root).task("T-A").status, "active")


if __name__ == "__main__":
    unittest.main()
