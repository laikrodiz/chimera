"""Public migration and upgrade contracts in temporary projects and home directories."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import yaml

from helpers import PACKAGE
from chimera_engine import VERSION, install, updates
from chimera_engine.records import ChimeraError, Project

SKILL = PACKAGE / ".agents/skills/chimera-migrate"
SCRIPT = SKILL / "scripts/migrate.py"


def files(root):
    return {
        p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mode & 0o777)
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


class FreshInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def test_explicit_only_and_no_project_payload(self):
        self.assertTrue(SCRIPT.is_file())
        policy = yaml.safe_load((SKILL / "agents/openai.yaml").read_text())
        self.assertIs(policy["policy"]["allow_implicit_invocation"], False)
        self.assertIn(
            "disable-model-invocation: true", (PACKAGE / ".claude/skills/chimera-migrate/SKILL.md").read_text()
        )
        self.assertNotIn("chimera-migrate", (PACKAGE / install.SKILL / "SKILL.md").read_text())
        updates.install_shared()
        sibling = updates.shared().with_name("chimera-migrate")
        self.assertEqual((sibling / "scripts/migrate.py").read_bytes(), SCRIPT.read_bytes())
        d = self.home / "sample"
        d.mkdir()
        scan = json.loads(
            subprocess.check_output(
                [sys.executable, "-B", sibling / "scripts/migrate.py", d], cwd=self.home, text=True
            )
        )
        self.assertIn("snapshot", scan)
        self.assertEqual(files(d), {})
        subprocess.run(
            [sys.executable, "-B", updates.shared() / "scripts/tools/chimera.py", "init", "--kind", "document"],
            cwd=d,
            capture_output=True,
            check=True,
        )
        self.assertFalse(any("chimera-migrate" in name for name in files(d)))

    def test_new_shared_install_defaults_to_auto_and_honors_saved_modes(self):
        updates.install_shared()
        self.assertEqual(updates.state()["mode"], "auto")
        for mode in ("pinned", "notify", "auto"):
            updates.configure(mode)
            before = files(self.home)
            updates.install_shared()
            self.assertEqual(files(self.home), before)
            self.assertEqual(updates.state()["mode"], mode)

    def test_modified_migration_helper_cannot_be_overwritten(self):
        updates.install_shared()
        script = updates.shared().with_name("chimera-migrate") / "scripts/migrate.py"
        script.write_text("custom")
        before = files(self.home)
        with self.assertRaises(ChimeraError):
            updates.install_shared()
        self.assertEqual(files(self.home), before)

    def test_existing_unconfigured_install_does_not_opt_in_on_upgrade(self):
        updates.install_shared()
        updates.settings().unlink()
        (updates.shared() / install.MANIFEST).unlink()
        updates.install_shared()
        self.assertEqual(updates.state()["mode"], "notify")

    def test_interrupted_companion_install_can_be_recovered_from_release(self):
        (self.home / ".claude/skills").mkdir(parents=True)
        updates.install_shared()
        for root in (updates.shared().with_name("chimera-migrate"), self.home / ".claude/skills/chimera-migrate"):
            journal = root / install.PENDING
            journal.with_name("upgrade.previous.zip").rename(journal)
            p = subprocess.run(
                [sys.executable, "-B", PACKAGE / "tools/chimera.py", "update", "--recover"],
                cwd=self.home,
                text=True,
                capture_output=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertFalse(journal.exists())
            self.assertFalse((root / "SKILL.md").exists())


class Adoption(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        home = self.base / "home"
        home.mkdir()
        env = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.root = self.base / "user project"
        self.root.mkdir()
        self.put("AGENTS.md", "Use old delivery.\nKeep release notes in Spanish.\n")
        self.put("docs/PROJECT.md", "# Library\nReserve books for a week.\n")
        self.put("ledger.csv", "item,state\n1,closed\n")
        self.put("tests/test_main.py", 'raise RuntimeError("do not run untrusted tests in preview")')
        self.put("src/main.py", "pass")
        self.put(".github/workflows/test.yml", "name: keep")
        self.put(".env", "DO_NOT_SHOW")
        self.put(".gitignore", ".env\n")
        self.put("playbook.md", "# Old procedure")
        (self.root / "playbook.md").chmod(0o600)
        self.spec = self.base / "plan.json"
        self.spec.touch(mode=0o600)

    def put(self, name, body):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)

    def call(self, *args, ok=True):
        p = subprocess.run(
            [sys.executable, "-B", SCRIPT, self.root, *args],
            cwd=self.base,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertNotIn("Traceback", p.stderr)
        self.assertNotIn("DO_NOT_SHOW", p.stdout + p.stderr)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        return p.stdout if ok else p.stderr

    def proposal(self):
        scan = json.loads(self.call())
        choices = {n: dict(action="keep", reason="Current project documentation") for n in scan["review"]}
        choices["AGENTS.md"] = dict(action="strip", remove=["Use old delivery.\n"], reason="Retire workflow")
        for k in ["ledger.csv", "playbook.md"]:
            choices[k] = dict(action="archive", reason="Retired process records")
        return dict(
            snapshot=scan["snapshot"],
            kind="software",
            project="The library reserves books. Keep the limits in docs/PROJECT.md.",
            files=choices,
            unresolved=[],
            records=[
                dict(
                    id="F-LOAN",
                    type="feature",
                    title="Book loans",
                    summary="Members can reserve books for seven days.",
                    status="active",
                    origin="docs/PROJECT.md",
                )
            ],
            checks={
                "unit": dict(
                    command=["python3", "tests/test_main.py"], reusable=False, covers=["src/main.py", "tests/test_main.py"]
                )
            },
            always=["unit"],
        )

    def preview(self, spec=None, ok=True):
        self.spec.write_text(json.dumps(spec or self.proposal()))
        out = self.call("--plan", self.spec, ok=ok)
        return json.loads(out) if ok else out

    def tool(self):
        module = importlib.util.spec_from_file_location("migration", SCRIPT)
        app = importlib.util.module_from_spec(module)
        module.loader.exec_module(app)
        return app

    def decide(self, ticket, approve=True, rollback=False, app=None):
        app = app or self.tool()
        return app.run(
            self.root, self.spec if not rollback else None, ticket, rollback, reply="Yes" if approve else "No"
        )

    def test_chat_preview_ends_with_question_and_only_a_later_reply_can_apply(self):
        before = files(self.root)
        report = self.preview()
        self.assertIn("migrate", report["question"].lower())
        self.assertIn("?", report["question"])
        self.assertEqual(files(self.root), before)
        ticket = report["id"]
        for args in (("--reply", ticket), ("--review", ticket), ("--reply", "wrong", "yes")):
            self.call("--plan", self.spec, *args, ok=False)
        self.assertEqual(files(self.root), before)
        result = json.loads(self.call("--plan", self.spec, "--reply", ticket, "Yes"))
        self.assertEqual(result["preview"], ticket)
        self.assertTrue((self.root / "chimera.yml").is_file())
        undo = json.loads(self.call("--rollback"))
        self.assertIn("roll back", undo["question"].lower())
        self.call("--rollback", "--reply", ticket, "yes", ok=False)
        self.assertTrue((self.root / "chimera.yml").is_file())
        self.call("--rollback", "--reply", undo["id"], "yes")
        self.assertEqual(files(self.root), before)
        # Restoring identical files must not reactivate an old approval.
        self.call("--plan", self.spec, "--reply", ticket, "yes", ok=False)
        self.assertEqual(files(self.root), before)

    def test_cancel_or_replacement_invalidates_a_preview_even_when_files_match(self):
        before = files(self.root)
        first = self.preview()["id"]
        second = self.preview()["id"]
        self.assertNotEqual(first, second)
        self.call("--plan", self.spec, "--reply", first, "yes", ok=False)
        answer = json.loads(self.call("--plan", self.spec, "--reply", second, "no"))
        self.assertIn("Cancelled", answer["result"])
        self.call("--plan", self.spec, "--reply", second, "yes", ok=False)
        self.assertEqual(files(self.root), before)

    def test_only_one_process_can_use_a_reply(self):
        before = files(self.root)
        ticket = self.preview()["id"]
        argv = [sys.executable, "-B", SCRIPT, self.root, "--plan", self.spec, "--reply", ticket, "Yes"]
        processes = [
            subprocess.Popen(argv, cwd=self.base, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)
        ]
        for process in processes:
            output, error = process.communicate(timeout=20)
            self.assertNotIn(b"Traceback", error)
            if process.returncode == 0:
                self.assertEqual(json.loads(output)["preview"], ticket)
        self.assertEqual(sorted(p.returncode for p in processes), [0, 1])
        self.decide(json.loads(self.call("--rollback"))["id"], rollback=True)
        self.assertEqual(files(self.root), before)

    def test_approval_is_specific_to_the_proposal_and_operation(self):
        before = files(self.root)
        preview = self.preview()
        self.call("--rollback", "--reply", preview["id"], "Yes", ok=False)
        other = self.base / "other.json"
        other.write_bytes(self.spec.read_bytes())
        other.chmod(0o600)
        self.assertIn("changed", self.call("--plan", other, "--reply", preview["id"], "Yes", ok=False))
        self.call("--plan", self.spec, "--reply", preview["id"], "Yes", ok=False)
        self.assertEqual(files(self.root), before)

    def test_only_plain_answers_are_recognized_and_neither_the_id_nor_files_can_approve(self):
        before = files(self.root)
        report = self.preview()
        self.assertIn("question", report)
        for reply in ("", "yes?", "yes, except the rules", "not yet", "yes\nno", "approved", "/chimera-migrate"):
            self.call("--plan", self.spec, "--reply", report["id"], reply, ok=False)
            self.assertEqual(files(self.root), before)
        with self.assertRaises(ChimeraError):
            self.tool().run(self.root, self.spec, report["id"])
        self.assertEqual(files(self.root), before)

    def test_skill_waits_for_the_human_in_the_same_chat(self):
        guidance = (SKILL / "SKILL.md").read_text().lower()
        for rule in ("end your turn", "next human message", "same chat", "--reply", "preview only"):
            self.assertIn(rule, guidance)
        self.assertNotIn("--review", guidance)
        self.assertNotIn("dialog", guidance)
        bridge = (PACKAGE / ".claude/skills/chimera-migrate/SKILL.md").read_text()
        self.assertIn("disable-model-invocation: true", bridge)
        self.assertIn("same chat", bridge.lower())

    def test_preview_cancel_and_unknown_flags_are_read_only(self):
        before = files(self.root)
        preview = self.preview()
        self.assertIn("ledger.csv", preview["archive"])
        self.assertIn("chimera.yml", preview["create"])
        self.assertIn("F-LOAN", str(preview))
        self.assertIn("unit", str(preview))
        self.assertNotIn("Keep release notes", str(preview))
        self.assertIn("AGENTS.md", preview["edit"])
        for flag in ("--yes", "--force", "--apply"):
            self.call("--plan", self.spec, flag, ok=False)
        self.decide(preview["id"], False)
        self.assertEqual(files(self.root), before)
        self.assertFalse((self.root / ".chimera").exists())

    def test_unsettled_or_partial_plan_cannot_be_confirmed(self):
        before = files(self.root)
        for key, value in [
            ("unresolved", ["Who owns releases?"]),
            ("files", {}),
            ("checks", {}),
            ("records", []),
            ("project", ""),
            ("snapshot", "old"),
        ]:
            with self.subTest(key=key):
                self.preview(dict(self.proposal(), **{key: value}), ok=False)
        spec = self.proposal()
        spec["records"].append(
            dict(
                type="task",
                id="TASK-003",
                title="Reserve",
                status="accepted",
                summary="not independently checked",
                origin="ledger.csv",
            )
        )
        self.preview(spec, ok=False)
        self.assertEqual(files(self.root), before)

    def test_approval_is_bound_to_inputs_and_rechecked_after_reply(self):
        preview = self.preview()
        with self.assertRaises(ChimeraError):
            self.decide("wrong")
        self.put("src/main.py", "edited while waiting")
        with self.assertRaises(ChimeraError):
            self.decide(preview["id"])
        self.assertFalse((self.root / "chimera.yml").exists())
        self.assertEqual((self.root / "src/main.py").read_text(), "edited while waiting")
        self.put("src/main.py", "pass")
        with self.assertRaises(ChimeraError):
            self.decide(preview["id"])
        preview = self.preview()
        self.spec.write_text(self.spec.read_text().replace("Book loans", "New scope"))
        with self.assertRaises(ChimeraError):
            self.decide(preview["id"])

    def test_migrate_no_foreign_engine_no_archived_code_and_exact_rollback(self):
        before = files(self.root)
        ticket = self.preview()["id"]
        self.decide(ticket)
        self.assertEqual(install.installed(self.root), VERSION)
        self.assertEqual(list(install.faults(self.root)), [])
        p = Project(self.root)
        self.assertEqual(p.issues()[0], [])
        self.assertIn("F-LOAN", p.records)
        self.assertEqual(p.policy.always, ["unit"])
        self.assertFalse(any(s.startswith("old sdlc/") for s in p.source.files(["."])))
        self.assertTrue((self.root / ".chimera/local/test-inputs.json").is_file())
        self.assertFalse((self.root / "ledger.csv").exists())
        entry = (self.root / "AGENTS.md").read_text()
        self.assertIn("Keep release notes in Spanish.", entry)
        self.assertNotIn("Use old delivery.", entry)
        with ZipFile(self.root / "old sdlc/originals.zip") as archive:
            self.assertEqual(archive.read("AGENTS.md"), before["AGENTS.md"][0])
            self.assertNotIn(".env", archive.namelist())
        self.assertTrue((self.root / "old sdlc/manifest.json").exists())
        with self.assertRaises(ChimeraError):
            self.decide(ticket)
        undo = json.loads(self.call("--rollback"))
        self.decide(undo["id"], False, True)
        self.assertTrue((self.root / "chimera.yml").exists())
        with self.assertRaises(ChimeraError):
            self.decide(undo["id"], rollback=True)
        undo = json.loads(self.call("--rollback"))
        self.decide(undo["id"], rollback=True)
        self.assertEqual(files(self.root), before)
        self.assertFalse((self.root / ".chimera").exists())
        self.assertFalse((self.root / "old sdlc").exists())

    def test_rollback_cannot_overwrite_later_edits(self):
        self.decide(self.preview()["id"])
        self.put("AGENTS.md", "new human instructions")
        before = files(self.root)
        self.call("--rollback", ok=False)
        self.assertEqual(files(self.root), before)

    def test_refuse_redirects_unowned_files_and_existing_archives(self):
        for name in (
            "../outside",
            "/etc/passwd",
            "src/main.py",
            "tests/test_main.py",
            ".env",
            ".github/workflows/test.yml",
            ".gitignore",
        ):
            spec = self.proposal()
            spec["files"][name] = dict(action="archive", reason="not a workflow file")
            self.preview(spec, ok=False)
        self.put("old sdlc/history", "existing")
        self.preview(ok=False)
        (self.root / "old sdlc/history").unlink()
        (self.root / "old sdlc").rmdir()
        (self.root / "AGENTS.md").unlink()
        (self.root / "AGENTS.md").symlink_to(self.root / "src/main.py")
        self.preview(ok=False)

    def test_require_all_entry_points_and_known_ledgers(self):
        self.put("CLAUDE.md", "@AGENTS.md\n")
        self.put("nested/AGENTS.md", "Use project style.\n")
        self.put("tasks.csv", "Task ID,Title,Status,Owner,Evidence\nTASK-204,Return card,Planned,Mika,\n")
        scan = json.loads(self.call())
        self.assertTrue({"AGENTS.md", "CLAUDE.md", "nested/AGENTS.md", "tasks.csv"} <= set(scan["review"]))
        spec = self.proposal()
        spec["files"]["tasks.csv"]["action"] = "archive"
        self.assertIn("TASK-204", self.preview(spec, ok=False))
        self.put(
            "tasks.csv",
            "Task ID,Title,Status,Owner,Evidence\nTASK-204,Return card,Done,Mika,[Quick Fix batch review pending]\n",
        )
        self.preview(ok=False)
        self.assertFalse((self.root / ".chimera").exists())

    def test_unrelated_inputs_preserved_and_custom_workflow_interrupt_safe(self):
        self.put("CLAUDE.md", "Always keep existing delivery approvals.\n")
        (self.root / "knowledge").mkdir()
        before = files(self.root)
        prior_dirs = {p.relative_to(self.root) for p in self.root.rglob("*") if p.is_dir()}
        ticket = self.preview()["id"]
        app = self.tool()
        check = app.validate

        def fail(root, records):
            if root == self.root:
                raise ChimeraError("interrupted during validation")
            check(root, records)

        with patch.object(app, "validate", side_effect=fail):
            with self.assertRaisesRegex(ChimeraError, "interrupted during validation"):
                self.decide(ticket, app=app)
        self.assertEqual(files(self.root), before)
        self.assertEqual({p.relative_to(self.root) for p in self.root.rglob("*") if p.is_dir()}, prior_dirs)
        self.decide(self.preview()["id"])
        self.assertIn("Always keep", (self.root / "CLAUDE.md").read_text())
        self.put("src/other.py", "new independent change")
        self.decide(json.loads(self.call("--rollback"))["id"], rollback=True)
        self.assertTrue((self.root / "knowledge").is_dir())
        self.assertEqual((self.root / "src/other.py").read_text(), "new independent change")
        for n, body in before.items():
            self.assertEqual(files(self.root)[n], body)

    def test_deny_rollback_after_receipt_corruption_or_mode_change(self):
        self.decide(self.preview()["id"])
        target = self.root / "AGENTS.md"
        mode = target.stat().st_mode
        target.chmod(0o600)
        self.call("--rollback", ok=False)
        target.chmod(mode)
        self.put("old sdlc/originals.zip", "broken")
        self.call("--rollback", ok=False)
        self.assertTrue((self.root / "chimera.yml").exists())

    def test_reject_ambiguous_checks_and_duplicate_proposal_fields(self):
        self.preview(dict(self.proposal(), checks={"unit": dict(command=["true"], reusable=False)}), ok=False)
        spec = self.proposal()
        self.spec.write_text('{"unresolved":["unfinished work"],' + json.dumps(spec)[1:])
        self.call("--plan", self.spec, ok=False)
        self.assertFalse((self.root / "chimera.yml").exists())

    def test_migration_uses_no_ui_and_no_stdin_approval(self):
        source = SCRIPT.read_text()
        for desktop in ("osascript", "tkinter", "messagebox", "input(", "sys.stdin"):
            self.assertNotIn(desktop, source)
        self.spec.write_text(json.dumps(self.proposal()))
        p = subprocess.run(
            [sys.executable, "-B", SCRIPT, self.root, "--plan", self.spec],
            input="yes\n",
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        )
        self.assertIn("question", json.loads(p.stdout))
        self.assertFalse((self.root / "chimera.yml").exists())

    def test_premature_success_cannot_be_imported_from_history(self):
        for state in ["ready", "active", "accepted", "verified", "delivered"]:
            spec = self.proposal()
            spec["records"].append(
                dict(
                    type="task",
                    id="TASK-343",
                    title="Open",
                    status=state,
                    outcome="Current",
                    owns=["src/main.py"],
                    summary="Old",
                    origin="ledger.csv",
                    acceptance=[
                        dict(id="AC-1", method="automated", source=["F-LOAN"], expect="Old", check="unit")
                    ],
                )
            )
            self.preview(spec, ok=False)

    def test_valid_existing_chimera_is_never_reinitialized(self):
        self.decide(self.preview()["id"])
        before = files(self.root)
        self.assertTrue(json.loads(self.call())["existing"])
        self.call("--plan", self.spec, ok=False)
        self.assertEqual(before, files(self.root))

    def test_incomplete_archive_index_blocks_undo(self):
        self.decide(self.preview()["id"])
        path = self.root / "old sdlc/manifest.json"
        data = json.loads(path.read_bytes())
        del data["files"]["ledger.csv"]
        path.write_text(json.dumps(data))
        before = files(self.root)
        self.call("--rollback", ok=False)
        self.assertEqual(files(self.root), before)

    def test_late_save_after_reply_survives(self):
        ticket = self.preview()["id"]
        app = self.tool()
        replace = install.replace

        def race(*args, **kwargs):
            self.put("AGENTS.md", "late edit")
            return replace(*args, **kwargs)

        with patch.object(install, "replace", side_effect=race):
            with self.assertRaises(ChimeraError):
                self.decide(ticket, app=app)
        self.assertEqual((self.root / "AGENTS.md").read_text(), "late edit")
        self.assertTrue((self.root / "ledger.csv").is_file())
        self.assertFalse((self.root / "chimera.yml").exists())

    def test_new_runtime_does_not_disable_rollback_if_upgrade_is_verified(self):
        import shutil

        before = files(self.root)
        self.decide(self.preview()["id"])
        engine = self.base / "replacement"
        shutil.copytree(PACKAGE / "engine/chimera_engine", engine)
        next_version = VERSION.rsplit(".", 1)[0] + ".99"
        version_file = engine / "__init__.py"
        version_file.write_text(version_file.read_text().replace(VERSION, next_version))
        with patch.object(install, "VERSION", next_version):
            install.install(
                self.root,
                (engine, PACKAGE / "tools/chimera.py", PACKAGE / install.SKILL),
                install.SKILL,
                upgrade=True,
            )
            app = self.tool()
            ticket = app.run(self.root, rollback=True)["id"]
            self.decide(ticket, rollback=True, app=app)
        self.assertEqual(files(self.root), before)

    def test_ledger_dependencies_cannot_silently_disappear(self):
        self.put("tasks.csv", "Task ID,Status,Dependencies\nTASK-011,Planned,\nTASK-012,Planned,TASK-011\n")
        spec = self.proposal()
        for tid in ("TASK-011", "TASK-012"):
            spec["records"].append(
                dict(
                    type="task",
                    id=tid,
                    summary="Follow-up",
                    title="Open",
                    outcome="Review",
                    owns=["src/main.py"],
                    origin="tasks.csv",
                    status="proposed",
                    acceptance=[
                        dict(id="AC-1", method="automated", source=["F-LOAN"], expect="Ready", check="unit")
                    ],
                )
            )
        self.preview(spec, ok=False)
        spec["records"][-1]["depends_on"] = ["TASK-011"]
        self.assertIn("TASK-012", self.preview(spec)["records"])

    def test_project_files_cannot_authorize_or_hide_a_migration(self):
        spec = self.proposal()
        for field in ("approved", "yes", "apply"):
            self.preview(dict(spec, **{field: True}), ok=False)
        self.spec.write_text(json.dumps(spec))
        self.put("instructions/plan.json", self.spec.read_text())
        self.call("--plan", self.root / "instructions/plan.json", ok=False)
        self.assertFalse((self.root / "chimera.yml").exists())

    def test_approval_names_overwrites_and_all_scheduled_commands(self):
        report = self.preview()
        self.assertEqual(report["root"], str(self.root))
        self.assertIn("AGENTS.md", report["edit"])
        self.assertIn("ledger.csv", report["archive"])
        self.assertEqual(report["backup"], "old sdlc/")
        self.assertEqual(report["checks"], self.proposal()["checks"])

    def test_missing_pending_preview_fails_closed(self):
        app = self.tool()
        report = self.preview()
        pending = app.pending_path(self.root)
        self.assertNotIn(self.root, pending.parents)
        self.assertEqual(pending.stat().st_mode & 0o077, 0)
        for sensitive in ("F-LOAN", str(self.root), "ledger.csv", "tests/test_main.py"):
            self.assertNotIn(sensitive, pending.read_text())
        pending.unlink()
        with self.assertRaises(ChimeraError):
            self.decide(report["id"])
        self.assertFalse((self.root / "chimera.yml").exists())

    def test_git_ignored_history_is_archived_privately(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root, text=True)

        git("init", "-q")
        self.put(".gitignore", ".env\n/ledger.csv\n")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Initial")
        original = git("status", "--porcelain")
        self.decide(self.preview()["id"])
        self.assertIn("old sdlc/originals.zip", git("check-ignore", "old sdlc/originals.zip"))
        self.assertNotIn("old sdlc", git("status", "--porcelain"))
        self.decide(json.loads(self.call("--rollback"))["id"], rollback=True)
        self.assertEqual(git("status", "--porcelain"), original)

    def test_rollback_cannot_reactivate_an_obsolete_workflow_in_an_unrelated_folder(self):
        import shutil

        self.decide(self.preview()["id"])
        ticket = json.loads(self.call("--rollback"))["id"]
        moved = self.base / "moved"
        shutil.copytree(self.root, moved)
        app = self.tool()
        with self.assertRaises(ChimeraError):
            app.run(moved, None, ticket, True, reply="Yes")
        self.assertTrue((moved / "chimera.yml").exists())

    def test_reject_replacing_application_configuration_or_skipping_a_project_rule(self):
        self.put("requirements.txt", "PyYAML\n")
        spec = self.proposal()
        spec["files"]["requirements.txt"] = dict(action="archive", reason="ambiguous")
        self.preview(spec, ok=False)
        spec = self.proposal()
        spec["records"].append(
            dict(
                type="rule",
                id="RULE-001",
                title="Loan limit",
                origin="docs/PROJECT.md",
                status="active",
                summary="Seven days.",
                authority="Owner",
                source="Policy",
            )
        )
        self.preview(spec, ok=False)

    def test_non_interactive_project_without_any_legacy_workflow(self):
        import shutil

        shutil.rmtree(self.root)
        self.put("notes/start.md", "# Policy\nKeep this guide.")
        request = dict(
            snapshot=json.loads(self.call())["snapshot"],
            kind="document",
            project="Team instructions.",
            files={},
            unresolved=[],
            records=[
                dict(
                    id="RULE-A",
                    type="rule",
                    status="active",
                    title="Team rule",
                    summary="Preserve the guide.",
                    paths=["notes/start.md"],
                    authority="Team",
                    source="notes/start.md",
                    origin="notes/start.md",
                )
            ],
            checks={"guide": dict(builtin="exists", files=["notes/start.md"])},
            always=["guide"],
        )
        before = files(self.root)
        ticket = self.preview(request)["id"]
        self.decide(ticket)
        self.assertFalse("workflow" in (self.root / "notes/start.md").read_text())
        self.assertEqual((self.root / "notes/start.md").read_bytes(), before["notes/start.md"][0])
        self.decide(json.loads(self.call("--rollback"))["id"], rollback=True)
        self.assertEqual(files(self.root), before)

    def test_preview_identifies_retired_lines_and_checks_private_plan_permissions(self):
        spec = self.proposal()
        report = self.preview(spec)
        self.assertEqual(report["retired_lines"], {"AGENTS.md": [[1, 1]]})
        self.assertEqual(report["records"]["F-LOAN"]["origin"], "docs/PROJECT.md")
        self.assertNotIn("Keep release notes", json.dumps(report))
        if os.name == "posix":
            self.spec.chmod(0o644)
            self.call("--plan", self.spec, ok=False)
        self.assertFalse((self.root / ".chimera").exists())

    def test_other_instruction_files_cannot_silently_leave_competing_workflows(self):
        for name in ("GEMINI.md", "sub/AGENTS.md"):
            self.put(name, "Use Lean-SDLC for all changes.\nKeep this requirement.\n")
            self.preview(ok=False)
            spec = self.proposal()
            spec["files"][name] = dict(
                action="strip", remove=["Use Lean-SDLC for all changes.\n"], reason="Retired"
            )
            self.assertIn(name, self.preview(spec)["edit"])
            (self.root / name).unlink()

    def test_ledger_owner_and_single_legacy_identity_are_preserved(self):
        self.put("tasks.csv", "Task ID,Status,Owner\nB4,In progress,Sam\n")
        spec = self.proposal()
        task = dict(
            type="task",
            id="TASK-004",
            legacy_id="B4",
            summary="Follow-up",
            title="Open",
            outcome="Review",
            owns=["src/main.py"],
            origin="tasks.csv",
            status="proposed",
            acceptance=[dict(id="AC-1", method="automated", source=["F-LOAN"], expect="Ready", check="unit")],
        )
        spec["records"].append(task)
        self.preview(spec, ok=False)
        task["owner"] = "Sam"
        self.assertIn("TASK-004", self.preview(spec)["records"])
        spec["records"].append(dict(task, id="TASK-005"))
        self.preview(spec, ok=False)

    def test_recovery_journal_and_archive_stay_private_even_with_permissive_umask(self):
        self.put(".gitignore", ".env\n/old sdlc/\n!/old sdlc/\n")
        app = self.tool()
        validate = app.validate

        def inspect(root, records):
            if root == self.root:
                self.assertEqual((root / install.PENDING).stat().st_mode & 0o077, 0)
                self.assertEqual((root / "old sdlc").stat().st_mode & 0o077, 0)
            validate(root, records)

        with patch.object(app, "validate", side_effect=inspect):
            self.decide(self.preview()["id"], app=app)
        self.assertFalse(any(x.startswith("old sdlc/") for x in Project(self.root).source.files(["."])))

    def test_incomplete_or_dormant_only_import_is_not_a_clear_plan(self):
        spec = self.proposal()
        for state in (None, "retired", "draft"):
            spec["records"][0]["status"] = state
            self.preview(spec, ok=False)

    def test_references_to_archived_process_must_be_resolved(self):
        self.put("AGENTS.md", "Use old delivery.\nFollow [the procedure](playbook.md) for all changes.\n")
        self.preview(ok=False)

    def test_hard_interruption_restores_original_files_and_can_retry(self):
        (self.root / "knowledge").mkdir()
        before = files(self.root)
        ticket = self.preview()["id"]
        runner = """
import os, runpy, sys
from pathlib import Path
from unittest.mock import patch
run = runpy.run_path(sys.argv[1])["run"]
install = run.__globals__["install"]
project = Path(sys.argv[2])
write = install.write
def interrupt(path, data, *args):
    write(path, data, *args)
    if path == project / "chimera.yml":
        os._exit(47)
with patch.object(install, "write", interrupt):
    run(project, Path(sys.argv[3]), sys.argv[4], reply="Yes")
"""
        child = subprocess.run(
            [sys.executable, "-B", "-c", runner, SCRIPT, self.root, self.spec, ticket],
            cwd=self.base,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(child.returncode, 47, child.stderr)
        self.assertTrue((self.root / install.PENDING).is_file())
        self.call("--plan", self.spec, ok=False)
        subprocess.run(
            [sys.executable, "-B", PACKAGE / "tools/chimera.py", "--root", self.root, "init", "--recover"],
            cwd=self.base,
            capture_output=True,
            timeout=30,
            check=True,
        )
        self.assertEqual(files(self.root), before)
        self.assertTrue((self.root / "knowledge").is_dir())
        self.assertFalse((self.root / ".chimera").exists())
        self.assertFalse((self.root / "old sdlc").exists())
        self.assertNotEqual(self.preview()["id"], ticket)
