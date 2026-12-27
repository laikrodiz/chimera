"""Chimera 2.10 storage tests. All cleanup is confined to disposable test projects."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import test_v280
from helpers import PACKAGE
from chimera_engine import cli, updates
from chimera_engine.records import ChimeraError


class Storage(unittest.TestCase):
    fixture = test_v280.Preparation
    cli = fixture.cli
    put = fixture.put
    focus = fixture.focus
    change = fixture.change
    decide = fixture.decide
    inspect = fixture.inspect
    plan = fixture.plan
    independent = fixture.independent
    record = fixture.record
    task = fixture.task
    folder = fixture.folder
    prepare = fixture.prepare

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.fixture.setUp(self)
        self.root = self.root.resolve()
        self.local = self.root / ".chimera/local"
        self.worker = self.folder("T-A") / "engineer"

    def begin(self):
        self.focus()
        self.prepare("T-A")
        self.edit = self.worker / "deliverables/guide.md"
        self.put(self.edit, "Find a service.\n")

    def snapshot(self):
        return {
            p.relative_to(self.root).as_posix(): (p.read_bytes(), p.stat().st_mode)
            for p in self.root.rglob("*")
            if not p.is_symlink() and p.is_file()
        }

    def preview(self):
        return json.loads(self.cli("clean"))

    def reply(self, report, answer="Yes", ok=True):
        return self.cli("clean", "--reply", report["id"], answer, ok=ok)

    def test_collection_removes_only_verified_copy_and_keeps_receipts(self):
        self.put("output/user.md", "Owner")
        self.begin()
        self.put(self.folder("T-A") / "original/keep", "Regression")
        self.assertIn("REQUEST VERIFIED", self.cli("collect", "T-A"))
        self.assertFalse(self.worker.exists())
        self.assertEqual((self.root / "deliverables/guide.md").read_text(), "Find a service.\n")
        for file in ("start.json", "wave.json", "plan.json", "request.json", "finish.json", "original/keep"):
            self.assertTrue((self.folder("T-A") / file).is_file())
        self.assertEqual((self.root / "output/user.md").read_text(), "Owner")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertFalse(self.worker.exists())

    def test_wait_for_whole_request_and_independent_result_review(self):
        self.independent()
        self.plan()
        self.decide("plan")
        self.prepare("T-A", "T-B")
        second = self.folder("T-B") / "engineer"
        self.put(self.worker / "deliverables/guide.md", "Find.")
        self.put(second / "deliverables/b.md", "Book.")
        self.cli("collect", "T-A")
        self.assertTrue(self.worker.exists())
        self.cli("collect", "T-B")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.assertTrue(self.worker.exists() and second.exists())
        self.assertFalse(self.preview()["candidates"])
        self.decide("result", who="Birch")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))
        self.assertFalse(self.worker.exists() or second.exists())
        self.assertTrue((self.folder("T-A") / "review-result.json").is_file())

    def test_worker_has_disposable_scratch_even_without_workflow_commands(self):
        self.begin()
        scratch = self.worker / ".chimera/local/scratch"
        self.assertIn(".chimera/local/scratch", self.cli("brief", "T-A", "--role", "engineer"))
        self.assertTrue(scratch.is_dir())
        self.put(scratch / "capture.png", "disposable")
        self.cli("collect", "T-A")
        self.assertFalse(self.worker.exists())
        self.assertFalse((self.root / ".chimera/local/scratch/capture.png").exists())

    def test_pinned_scratch_can_be_reclaimed_only_after_verified_work(self):
        self.begin()
        path = Path(self.cli("scratch", "T-A").strip())
        self.put(path / ".keep", "active preview")
        self.put(path / "preview.html", "live")
        self.cli("collect", "T-A")
        self.assertTrue(path.exists())
        self.assertFalse(self.preview()["candidates"])
        (path / ".keep").unlink()
        report = self.preview()
        self.assertEqual(len(report["candidates"]), 1)
        self.reply(report)
        self.assertFalse(path.exists())

    def test_task_owns_scratch_only_for_its_current_start(self):
        self.focus()
        self.cli("start", "T-A")
        path = Path(self.cli("scratch", "T-A").strip())
        self.put(path / "failure.log", "diagnostics")
        self.cli("start", "T-A", "--restart", "--reason", "refresh baseline")
        self.put("deliverables/guide.md", "Ready.")
        self.cli("finish", "T-A")
        self.assertTrue((path / "failure.log").exists())

    def test_an_active_process_and_a_pin_on_a_copy_protect_it(self):
        self.begin()
        with self.edit.open():
            self.cli("collect", "T-A")
            self.assertTrue(self.worker.exists())
            self.assertFalse(self.preview()["candidates"])
        self.put(self.worker / ".keep", "preview")
        self.assertFalse(self.preview()["candidates"])
        self.assertTrue(self.worker.exists())

    def test_uncollected_or_failed_never_automatically_retires(self):
        self.begin()
        self.edit.write_text("TODO")
        self.cli("collect", "T-A", ok=False)
        self.assertTrue(self.edit.exists())
        self.assertFalse(self.preview()["candidates"])
        self.put("deliverables/guide.md", "Alternative solution")
        self.cli("finish", "T-A")
        self.assertEqual(self.edit.read_text(), "TODO")

    def test_late_edit_and_ignored_extras_survive_success(self):
        self.independent()
        self.change("chimera.yml", independent_review="off")
        self.plan()
        self.prepare("T-A", "T-B")
        self.put(self.worker / "deliverables/guide.md", "Find.")
        second = self.folder("T-B") / "engineer"
        self.put(second / "deliverables/b.md", "Book.")
        self.cli("collect", "T-A")
        self.cli("collect", "T-B")
        self.put(self.worker / "deliverables/guide.md", "Saved after collection")
        self.put(second / "node_modules/private-note", "Keep this")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))
        self.assertEqual((self.worker / "deliverables/guide.md").read_text(), "Saved after collection")
        self.assertEqual((second / "node_modules/private-note").read_text(), "Keep this")

    def test_scratch_waits_for_success_and_preserves_everything_else(self):
        self.put("output/previous/dist/data", "User created")
        self.focus()
        self.cli("start", "T-A")
        scratch = Path(self.cli("scratch", "T-A").strip())
        self.assertTrue(scratch.is_relative_to(self.local / "scratch"))
        self.assertEqual(scratch, Path(self.cli("scratch", "T-A").strip()))
        self.put(scratch / "capture.png", "failed diagnostic")
        self.put("deliverables/guide.md", "TODO")
        self.cli("finish", "T-A", ok=False)
        self.assertTrue((scratch / "capture.png").exists())
        self.assertFalse(self.preview()["candidates"])
        self.put("deliverables/guide.md", "Find.")
        self.put(self.local / "scratch/unregistered/keep", "Keep")
        self.cli("finish", "T-A")
        self.assertFalse(scratch.exists())
        self.assertTrue((self.local / "scratch/unregistered/keep").exists())
        self.assertTrue((self.root / "output/previous/dist/data").exists())
        self.assertIn("scratch", self.cli("doctor", "--storage").lower())

    def test_direct_scratch_and_pin(self):
        path = Path(self.cli("scratch").strip())
        self.put(path / "preview", "Live")
        self.put(path / ".keep", "Serving")
        self.put("deliverables/check.md", "Ready.")
        self.cli("finish")
        self.assertTrue((path / "preview").exists())
        self.assertFalse(self.preview()["candidates"])
        (path / ".keep").unlink()
        self.cli("finish")
        self.assertFalse(path.exists())

    def release(self, name):
        path = Path(self.cli("scratch", "--release", name).strip())
        self.put(path / "app.bin", "release " + name)
        self.cli("scratch", "--released", name)
        return path

    def test_releases_keep_two_latest_successes_and_unfinished(self):
        first = self.release("v9")
        second = self.release("v1")
        failed = Path(self.cli("scratch", "--release", "v2").strip())
        self.put(failed / "failure.log", "diagnostics")
        self.assertTrue(first.exists())
        third = self.release("v7")
        self.assertFalse(first.exists())
        self.assertTrue(second.exists() and third.exists() and failed.exists())
        self.cli("scratch", "--released", "v7")
        self.assertTrue(second.exists())
        self.assertFalse(self.preview()["candidates"])

    def test_modified_pinned_and_open_releases_stay(self):
        changed = self.release("first")
        self.put(changed / "owner", "new")
        pinned = self.release("second")
        self.put(pinned / ".keep", "Keep")
        opened = self.release("third")
        with (opened / "app.bin").open():
            self.release("fourth")
            self.release("fifth")
            self.assertTrue(opened.exists())
            self.assertFalse(self.preview()["candidates"])
        self.assertTrue(changed.exists() and pinned.exists())
        result = self.preview()
        self.assertEqual(len(result["candidates"]), 1)
        self.reply(result)
        self.assertFalse(opened.exists())
        self.assertTrue(changed.exists() and pinned.exists())

    def test_protect_links_and_path_escapes(self):
        self.cli("scratch", "--release", "../outside", ok=False)
        self.cli("scratch", "../../outside", ok=False)
        self.cli("scratch", "T-B", ok=False)
        self.put("output/owner", "Do not touch")
        self.begin()
        (self.worker / "node_modules").symlink_to(self.root / "output", target_is_directory=True)
        self.cli("collect", "T-A")
        self.assertTrue(self.worker.exists())
        self.assertFalse(self.preview()["candidates"])
        self.assertEqual((self.root / "output/owner").read_text(), "Do not touch")

    def legacy(self, cancelled=True):
        self.begin()
        # The pre-2.10 layout has only the dispatch manifest, start and plan.
        (self.folder("T-A") / "workspace.json").unlink(missing_ok=True)
        if cancelled:
            self.change("knowledge/T-A.md", status="cancelled")
        else:
            self.cli("collect", "T-A")
        self.assertTrue(self.worker.exists())

    def test_legacy_recovery_preserves_edits_and_never_touches_unrelated_output(self):
        self.legacy()
        self.put(self.worker / "output/odd record", "Unique capture")
        self.edit.chmod(0o600)
        self.put("output/release/check.txt", "Official")
        self.put(self.local / "work/T-UNKNOWN/engineer/keep", "unregistered")
        self.put(self.local / "upgrade.previous.zip", "history")
        before = self.snapshot()
        preview = self.preview()
        self.assertIn("question", preview)
        self.assertEqual(len(preview["candidates"]), 1)
        self.assertEqual(before, self.snapshot())
        self.assertIn("Cancelled", self.reply(preview, "No"))
        self.assertEqual(before, self.snapshot())
        self.reply(preview, ok=False)
        preview = self.preview()
        self.reply(preview)
        self.assertFalse(self.worker.exists())
        archives = list((self.local / "recovery").glob("*.zip"))
        self.assertEqual(len(archives), 1)
        with ZipFile(archives[0]) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read("deliverables/guide.md"), b"Find a service.\n")
            self.assertEqual(z.getinfo("deliverables/guide.md").external_attr >> 16 & 0o777, 0o600)
            self.assertEqual(z.read("output/odd record"), b"Unique capture")
            self.assertNotIn(".chimera/chimera.py", z.namelist())
        self.assertEqual(archives[0].stat().st_mode & 0o077, 0)
        after = self.snapshot()
        for name, old in before.items():
            if "/engineer/" not in name:
                self.assertEqual(after[name], old, name)
        self.assertTrue((self.local / "work/T-UNKNOWN/engineer/keep").exists())
        self.assertFalse(self.preview()["candidates"])

    def test_stale_preview_and_failed_proof_do_not_delete(self):
        self.legacy(False)
        plan = self.preview()
        self.assertEqual(len(plan["candidates"]), 1)
        self.edit.write_text("Wait")
        self.reply(plan, ok=False)
        self.assertTrue(self.worker.exists())
        self.reply(plan, ok=False)
        self.put(self.worker / ".keep", "pinned")
        self.assertFalse(self.preview()["candidates"])
        self.assertTrue(self.worker.exists())

    def test_approval_is_specific_to_cleanup_and_cannot_come_from_flags(self):
        self.legacy()
        result = self.preview()
        for flag in ("--yes", "--force", "--apply", "--reply"):
            self.cli("clean", flag, ok=False)
        self.reply(result, "yes, except this one", ok=False)
        self.reply(dict(result, id="bad"), ok=False)
        self.assertTrue(self.worker.exists())
        self.reply(result, "no")
        self.reply(result, ok=False)

    def test_bad_archive_and_race_never_destroy_the_live_copy(self):
        from chimera_engine import storage

        self.legacy()
        for error in ("corrupt", "late"):
            result = self.preview()
            real = storage.verify_archive

            def race(*args, error=error, real=real):
                if error == "corrupt":
                    raise ChimeraError("damaged archive")
                real(*args)
                self.edit.write_text("Late write.")

            with (
                patch.object(storage, "verify_archive", side_effect=race),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                code = cli.main(["--root", str(self.root), "clean", "--reply", result["id"], "Yes"])
            self.assertNotEqual(code, 0)
            self.assertTrue(self.worker.exists())

    def test_helper_is_manual_install_only_and_not_in_main_instructions(self):
        updates.install_shared()
        sibling = updates.shared().with_name("chimera-clean")
        self.assertTrue((sibling / "SKILL.md").is_file())
        self.assertIn("allow_implicit_invocation: false", (sibling / "agents/openai.yaml").read_text())
        self.assertIn(
            "disable-model-invocation: true", (PACKAGE / ".claude/skills/chimera-clean/SKILL.md").read_text()
        )
        self.assertNotIn("chimera-clean", (self.root / ".agents/skills/chimera/SKILL.md").read_text())
        self.assertFalse((self.root / ".agents/skills/chimera-clean").exists())

    def test_checked_link_into_scratch_stays_valid_after_finish(self):
        self.focus()
        self.cli("start", "T-A")
        folder = Path(self.cli("scratch", "T-A").strip())
        self.put(folder / "guide.pdf", "Required")
        self.put(
            "deliverables/guide.md", "Find [Guide](../" + folder.relative_to(self.root).as_posix() + "/guide.pdf)"
        )
        for _ in range(2):
            self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
            self.assertTrue((folder / "guide.pdf").is_file())
            self.assertFalse(self.preview()["candidates"])
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))

    def test_task_evidence_paths_protect_managed_files(self):
        path = self.release("one")
        proof = (path / "app.bin").relative_to(self.root).as_posix()
        self.change(
            "knowledge/T-B.md",
            acceptance=[
                dict(
                    id="AC-1",
                    source=["F-B"],
                    expect="Inspect release",
                    method="manual",
                    evidence=[proof],
                    role="human",
                )
            ],
        )
        self.release("two")
        self.release("three")
        self.assertTrue((path / "app.bin").exists())
        self.assertFalse(self.preview()["candidates"])

    def test_no_nested_storage_management_in_worker(self):
        self.begin()
        for args in (("scratch", "--release", "first"), ("scratch",), ("clean",)):
            result = subprocess.run(
                [sys.executable, "-B", ".chimera/chimera.py", *args],
                cwd=self.worker,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("main project", result.stderr)

    def test_legacy_recovery_keeps_empty_folders_and_displays_archive_in_preview(self):
        self.legacy()
        original = self.worker / "empty directory"
        original.mkdir(mode=0o700)
        report = self.preview()
        entry = report["candidates"][0]
        self.assertIn("recovery", entry)
        self.reply(report)
        with ZipFile(self.root / entry["recovery"]) as z:
            folder = z.getinfo("empty directory/")
            self.assertTrue(folder.is_dir())
            self.assertEqual(folder.external_attr >> 16 & 0o777, 0o700)

    def test_unsupported_extended_metadata_is_held(self):
        self.legacy()
        copy = self.worker / "AGENTS.md"
        if sys.platform == "darwin":
            subprocess.run(["/usr/bin/xattr", "-w", "user.chimera", "private", copy], check=True)
        else:
            os.setxattr(copy, "user.chimera", b"private")
        report = self.preview()
        self.assertFalse(report["candidates"])
        self.assertIn("metadata", str(report["held"]))
        self.assertTrue(copy.exists())

    def test_idle_process_with_relative_preview_path_is_protected(self):
        path = self.release("old")
        self.release("now")
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)", str(path.relative_to(self.root))], cwd=self.root
        )
        try:
            self.release("next")
            self.assertTrue(path.is_dir())
            self.assertFalse(self.preview()["candidates"])
        finally:
            proc.terminate()
            proc.wait(timeout=10)

    def test_corrupted_archive_fails_closed(self):
        self.legacy()
        report = self.preview()
        dest = self.root / report["candidates"][0]["recovery"]
        self.put(dest, "Existing data")
        self.reply(report, ok=False)
        self.assertTrue(self.edit.exists())
        self.assertEqual(dest.read_text(), "Existing data")

    def test_denied_process_inspection_cannot_downgrade_verified_request(self):
        from chimera_engine import storage

        self.begin()
        with (
            patch.object(storage, "in_use", side_effect=OSError("cannot inspect")),
            redirect_stdout(StringIO()) as out,
            redirect_stderr(StringIO()),
        ):
            self.assertEqual(cli.main(["--root", str(self.root), "collect", "T-A"]), 0)
        self.assertIn("REQUEST VERIFIED", out.getvalue())
        self.assertTrue(self.edit.exists())

    def test_unrelated_copy_of_release_and_unmanaged_output_are_excluded(self):
        path = self.release("first")
        wrong = self.local / "scratch/releases/unknown"
        shutil.copytree(path.parent, wrong)
        self.put("output/runs/restore.me", "independent")
        before = self.snapshot()
        preview = self.preview()
        self.assertFalse(preview["candidates"])
        self.assertGreaterEqual(len(preview["held"]), 2)
        self.assertEqual(before, self.snapshot())

    def test_changed_main_file_after_finish_never_loses_the_verified_worker(self):
        from chimera_engine import storage

        self.begin()
        original = storage.protected

        def race(*args):
            self.put("deliverables/guide.md", "changed later")
            return original(*args)

        with (
            patch.object(storage, "protected", side_effect=race),
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()),
        ):
            cli.main(["--root", str(self.root), "collect", "T-A"])
        self.assertTrue(self.edit.exists())
        self.assertEqual(self.edit.read_text(), "Find a service.\n")

    def test_cli_storage_authorization_does_not_cross_operations(self):
        from chimera_engine import consent

        self.legacy()
        report = self.preview()
        root = self.root
        path = consent.pending_path(root)
        other = consent.offer(path, "synthetic", "migrate")
        self.reply(dict(report, id=other), ok=False)
        self.assertTrue(self.worker.exists())
        self.assertEqual(consent.take_reply(path, other, "Yes", "migrate"), "synthetic")
        self.reply(report, "no")

    def test_cancellation_and_amendment_history_need_explicit_archiving(self):
        self.legacy()
        archived = self.local / "amendments/T-A/prior/.chimera/local/work/T-A"
        archived.parent.mkdir(parents=True)
        shutil.copytree(self.folder("T-A"), archived)
        self.put(archived / "engineer/added", "Earlier version.")
        report = self.preview()
        self.assertEqual(len(report["candidates"]), 2)
        self.reply(report)
        self.assertTrue((archived / "plan.json").exists())
        self.assertFalse((archived / "engineer").exists())
        backup = next(x for x in report["candidates"] if "amendments" in x["path"])
        with ZipFile(self.root / backup["recovery"]) as saved:
            self.assertEqual(saved.read("added"), b"Earlier version.")

    def test_legacy_unknown_active_and_ignored_folders_not_owned(self):
        self.begin()
        self.put(self.local / "work/unclaimed/engineer/draft", "Owner")
        self.put("output/builds/v1/owner", "Hold")
        self.put("dist/old/owner", "Hold")
        self.put(self.local / "scratch/tasks/copy/files/draft", "Not registered")
        report = self.preview()
        self.assertFalse(report["candidates"])
        self.assertTrue(self.edit.exists())
        self.assertTrue((self.local / "work/unclaimed/engineer/draft").exists())
        self.assertTrue((self.root / "dist/old/owner").exists())

    def test_git_tracked_private_copies_are_protected(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        path = self.release("one")
        subprocess.run(["git", "add", "-f", str(path / "app.bin")], cwd=self.root, check=True)
        self.release("two")
        self.release("three")
        self.assertTrue(path.exists())
        self.assertFalse(self.preview()["candidates"])
