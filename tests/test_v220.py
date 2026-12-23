"""Public command regressions for delivery, maintenance and living knowledge."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml
from helpers import PACKAGE
from test_v200 import Workflow as _Fixture

# Reuse the public CLI fixture without collecting its tests twice.
class Maintenance(unittest.TestCase):
    setUp = _Fixture.setUp
    cli = _Fixture.cli
    record = _Fixture.record
    task = _Fixture.task
    change = _Fixture.change
    put = _Fixture.put
    plan = _Fixture.plan
    focus = _Fixture.focus
    inspect = _Fixture.inspect
    decide = _Fixture.decide
    result = _Fixture.result
    approve = _Fixture.approve

    def both(self):
        for k, name in (("T-A", "guide"), ("T-B", "index")):
            self.change(f"knowledge/{k}.md", owns=[f"deliverables/{name}.md"],
                        depends_on=[], delivery={"ref": "release-1"})
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/guide.md", "Find.")
        self.put("deliverables/index.md", "Book.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.decide("result", who="Birch")
        self.cli("finish", "T-A", "T-B")
        self.cli("move", "T-A", "delivered")

    def test_delivery_keeps_verdict_for_sibling_and_handoff(self):
        self.both()
        self.cli("move", "T-B", "delivered")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-B", "--handoff"))

    def test_delivery_never_excuses_modified_receipt_or_code(self):
        self.both()
        p = self.root / "knowledge/T-A.md"
        before = p.read_bytes()
        self.change("knowledge/T-A.md", delivery={"ref": "other"})
        self.cli("move", "T-B", "delivered", ok=False)
        p.write_bytes(before)
        self.put("deliverables/index.md", "Different.")
        self.cli("move", "T-B", "delivered", ok=False)

    def test_completed_and_current_requests_can_be_found_without_chat(self):
        self.change("knowledge/T-A.md", claimed_by="Pat")
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        pending = self.cli("status", "--handoff")
        for value in ("T-A", "Pat", "guide.md", "F-A", "finish T-A"):
            self.assertIn(value, pending)
        self.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", self.cli("status", "--handoff"))
        self.put("deliverables/guide.md", "Changed.")
        changed = self.cli("status", "--handoff")
        self.assertNotIn("REQUEST VERIFIED", changed)
        self.assertIn("Changed since verification (1) · deliverables/guide.md", changed)
        self.assertIn("Chimera " + self.cli("--version").strip(), changed)

    def test_multiple_active_requests_do_not_guess(self):
        self.focus()
        self.change("knowledge/T-B.md", depends_on=[], owns=["deliverables/search.md"],
                    acceptance=[dict(id="AC-1", method="automated", check="no-placeholders",
                                     expect="Find", source=["F-B"], lines=[1])])
        self.cli("plan", "feature", "T-B", stdin="Search")
        out = self.cli("status", "--handoff")
        self.assertIn("T-A", out)
        self.assertIn("T-B", out)
        self.assertNotIn("REQUEST VERIFIED", out)

    def test_feature_and_policy_replacements_keep_current_proof(self):
        self.record("P-OLD", type="policy", status="active", authority="Owner", source="Policy")
        self.record("P-NEW", type="policy", status="active", authority="Owner", source="Policy",
                    supersedes=["P-OLD"], risks=["privacy"])
        self.record("F-NOW", type="feature", status="active", supersedes=["F-A"],
                    constrained_by=["P-OLD"])
        ctx = self.cli("context", "T-A")
        self.assertIn("F-NOW", ctx)
        self.assertIn("P-NEW", ctx)
        self.assertNotIn("### F-A ", ctx)
        self.assertIn("exclusion", self.focus(ok=False))
        self.assertIn("F-A", self.cli("history", "F-NOW"))
        self.assertNotIn("F-A ", self.cli("list", "--type", "feature"))

    def test_feature_conflicts_and_future_dates(self):
        self.record("F-SOON", type="feature", status="active", supersedes=["F-A"],
                    effective_from="2099-01-01")
        self.assertIn("### F-A ", self.cli("context", "T-A"))
        self.change("knowledge/F-SOON.md", effective_from="2025-01-01")
        self.record("F-NOW", type="feature", status="active", supersedes=["F-A"])
        self.assertIn("conflicting", self.cli("validate", ok=False))

    def test_policy_change_invalidates_a_plan(self):
        self.record("P-OLD", type="policy", status="active", authority="Owner", source="Policy")
        self.change("knowledge/T-A.md", constrained_by=["P-OLD"])
        self.focus()
        self.record("P-NEW", type="policy", status="active", authority="Owner", source="Policy",
                    supersedes=["P-OLD"])
        self.assertIn("stale", self.cli("start", "T-A", ok=False))

    def test_indirect_decisions_scoped_by_declared_paths(self):
        self.record("D-A", type="decision", status="accepted", authority="Owner", source="Policy",
                    recorded_at="2025-02-01", context_paths=["deliverables/rates/**"])
        self.change("knowledge/F-A.md", governed_by=["D-A"])
        self.assertNotIn("### D-A ", self.cli("context", "T-A"))
        self.change("knowledge/T-A.md", owns=["deliverables/**"])
        self.assertIn("### D-A ", self.cli("context", "T-A"))
        self.change("knowledge/T-A.md", owns=["other"], governed_by=["D-A"])
        self.assertIn("### D-A ", self.cli("context", "T-A"))

    def test_context_never_filters_risks_or_global_decisions(self):
        for extra in [dict(critical=True), dict(risks=["security"]), dict(scope=["global"])]:
            self.record("D-A", type="decision", status="accepted", authority="Owner", source="Policy",
                        recorded_at="2025-02-01", context_paths=["unrelated/**"], **extra)
            self.change("knowledge/F-A.md", governed_by=["D-A"])
            self.assertIn("### D-A ", self.cli("context", "T-A"))

    def test_context_reports_large_bindings_without_cutting_contracts(self):
        self.change("knowledge/T-A.md", status="ready", owns=["src/**", "tests/**"])
        self.change("knowledge/F-A.md", summary="Important " * 2000)
        out = self.cli("doctor")
        for token in ("context", "F-A", "T-A", "broad"):
            self.assertIn(token, out)
        self.assertIn("OVERFLOW", self.cli("context", "T-A", ok=False))

    def test_archived_commands_cannot_satisfy_current_criteria(self):
        self.change("chimera.yml", archived_checks={"removed": {"command": ["node", "old.js"]}})
        ac = [dict(id="AC-1", method="automated", check="removed", expect="Find", source=["F-A"],
                   lines=[1], sensitivity="removed")]
        self.change("knowledge/T-A.md", status="accepted", acceptance=ac)
        self.cli("validate")
        self.change("knowledge/T-A.md", status="ready")
        self.assertIn("removed", self.cli("validate", ok=False))
        self.change("chimera.yml", always=["removed"])
        self.cli("doctor", ok=False)

    def test_missing_check_scripts_and_unsatisfied_archive(self):
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["lost"] = {"command": ["node", "tests/missing.mjs"]}
        self.change("chimera.yml", checks=cfg["checks"])
        self.assertIn("tests/missing.mjs", self.cli("doctor"))
        self.change("chimera.yml", archived_checks={"lost": cfg["checks"]["lost"]})
        self.assertIn("lost", self.cli("validate", ok=False))

    def test_storage_inventory_read_only_preserves_user_files(self):
        self.put(".chimera/local/work/T-A/engineer/file", "unsaved")
        self.put(".chimera/local/work/T-A/original/file", "baseline")
        self.put(".chimera/local/work/T-A/finish.json", "{}")
        outside = self.root / "independent"
        outside.mkdir()
        (outside/"secret").write_text("x" * 80000)
        (self.root/".chimera/local/alias").symlink_to(outside, target_is_directory=True)
        before = self.snapshot()
        out = self.cli("doctor", "--storage")
        for word in ("engineer", "original", "evidence"):
            self.assertIn(word, out)
        self.assertNotIn("secret", out)
        self.assertEqual(self.snapshot(), before)

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and not p.is_symlink()}

    def upgrade(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", PACKAGE/"tools/chimera.py", "init", "--upgrade", *args],
                                text=True, capture_output=True, cwd=self.root)
        log = result.stdout + result.stderr
        self.assertNotIn("Traceback", log)
        self.assertEqual(result.returncode == 0, ok, log)
        return log

    def test_modified_bundled_files_never_silently_overwritten(self):
        for f in [".agents/skills/chimera/SKILL.md", ".agents/skills/chimera/references/build.md",
                  ".claude/skills/chimera/SKILL.md", ".chimera/chimera_engine/context.py"]:
            p = self.root/f
            original = p.read_bytes()
            p.write_bytes(original+b"\n# Custom\n")
            snap = self.snapshot()
            self.assertIn(f, self.upgrade(ok=False))
            self.assertEqual(self.snapshot(), snap)
            self.assertIn(f, self.cli("doctor", ok=f.endswith(".md")))
            p.write_bytes(original)

    def test_downgrade_refused_without_writes(self):
        self.put(".chimera/chimera_engine/__init__.py", 'VERSION = "99.0.0"\n')
        snap = self.snapshot()
        self.assertIn("downgrade", self.upgrade(ok=False))
        self.assertEqual(self.snapshot(), snap)

    def test_preview_and_noop_do_not_disturb_evidence(self):
        self.approve()
        before = self.snapshot()
        self.upgrade("--dry-run")
        self.upgrade()
        self.assertEqual(self.snapshot(), before)
        self.assertIn("REQUEST VERIFIED", self.cli("status", "--handoff"))

    def test_automatic_work_is_pinned_for_a_project(self):
        self.change("chimera.yml", updates="pinned")
        self.assertIn("pinned", self.cli("update", "--check"))
        self.change("chimera.yml", updates="bogus")
        self.assertIn("updates", self.cli("doctor", ok=False))

    def test_repair_of_missing_file_is_previewed(self):
        path = self.root / ".agents/skills/chimera/references/verify.md"
        original = path.read_bytes()
        path.unlink()
        self.assertIn("verify.md", self.upgrade("--dry-run"))
        self.assertFalse(path.exists())
        self.upgrade()
        self.assertEqual(path.read_bytes(), original)
        self.cli("doctor")

    def test_pending_plan_and_unreviewed_result_defer_actual_upgrade(self):
        self.result()
        path = self.root / ".agents/skills/chimera/references/verify.md"
        path.unlink()
        self.assertIn("pending", self.upgrade(ok=False).lower())
        self.assertFalse(path.exists())

    def test_workstation_modes_are_local(self):
        with tempfile.TemporaryDirectory() as home:
            for mode in ("pinned", "auto", "notify", "pinned"):
                run = subprocess.run([sys.executable, self.tool, "update", "--mode", mode],
                                     cwd=self.root, env=dict(os.environ, HOME=home, PYTHONPATH=str(Path(yaml.__file__).parent.parent)),
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(mode, run.stdout)
            self.assertFalse((self.root / ".chimera/local/update.json").exists())


    def test_doctor_names_open_consumers_before_archival(self):
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["legacy"] = {"command": ["node", "tests/gone.mjs"]}
        self.change("chimera.yml", checks=cfg["checks"], always=["legacy"])
        self.change("knowledge/T-A.md", acceptance=[dict(id="AC-1", method="automated", check="legacy",
                    expect="Current check", source=["F-A"], lines=[1])])
        out = self.cli("doctor")
        self.assertIn("T-A", out)
        self.assertIn("always", out)

    def test_doctor_ignores_archived_check_executables(self):
        self.change("chimera.yml", archived_checks={"legacy": {"command": ["node", "tests/gone.mjs"]}})
        self.assertNotIn("gone.mjs", self.cli("doctor"))

    def test_no_hidden_critical_contract_under_scoped_decision(self):
        self.record("P-A", type="policy", status="active", authority="Owner", source="Policy",
                    risks=["security"])
        self.record("D-A", type="decision", status="accepted", authority="Owner", source="Policy",
                    recorded_at="2025-02-01", context_paths=["elsewhere/**"], constrained_by=["P-A"])
        self.change("knowledge/F-A.md", governed_by=["D-A"])
        self.assertIn("### P-A ", self.cli("context", "T-A"))
        self.assertIn("rigorous", self.focus(ok=False))

    def test_preexisting_oversize_context_can_be_reduced_without_raising_limit(self):
        self.record("D-A", type="decision", status="accepted", authority="Owner", source="Policy",
                    recorded_at="2025-02-01")
        self.change("knowledge/F-A.md", governed_by=["D-A"])
        self.change("knowledge/D-A.md", summary="Archived rationale " * 1200)
        self.assertIn("OVERFLOW", self.cli("context", "T-A", ok=False))
        self.change("knowledge/D-A.md", context_paths=["src/editor/**"])
        self.focus()
        self.change("knowledge/T-A.md", owns=["src/editor/main"])
        self.assertIn("OVERFLOW", self.cli("context", "T-A", ok=False))

    def test_non_handoff_queries_never_update_or_rewrite_settings(self):
        with tempfile.TemporaryDirectory() as home:
            for cmd in (["doctor"], ["status"], ["status", "--handoff"], ["update"]):
                run = subprocess.run([sys.executable, self.tool, *cmd], cwd=self.root, capture_output=True,
                                     env=dict(os.environ, HOME=home, PYTHONPATH=str(Path(yaml.__file__).parent.parent)))
                self.assertEqual(run.returncode, 0, run.stderr)
            self.assertFalse((Path(home)/".agents").exists())

    def test_damaged_manifest_fails_cleanly(self):
        self.put(".chimera/install.json", "{}")
        self.assertIn("manifest", self.cli("doctor", ok=False).lower())
        self.assertIn("manifest", self.upgrade(ok=False).lower())

    def test_edited_replacement_is_never_blessed_by_in_place_upgrade(self):
        self.put(".agents/skills/chimera/references/build.md", "# Customized guidance\n")
        before = self.snapshot()
        self.assertIn("external", self.cli("init", "--upgrade", ok=False))
        self.assertEqual(self.snapshot(), before)



    def test_external_upgrade_restores_only_missing_bridges(self):
        (self.root / "CLAUDE.md").unlink()
        self.put("AGENTS.md", "# Local guidance\n")
        self.assertIn("CLAUDE.md", self.upgrade("--dry-run"))
        self.upgrade()
        self.assertIn("@AGENTS.md", (self.root / "CLAUDE.md").read_text())
        self.assertEqual((self.root / "AGENTS.md").read_text(), "# Local guidance\n")

    def test_recover_preserves_edits_after_the_interruption(self):
        from chimera_engine import install
        from chimera_engine.records import ChimeraError
        file = self.root / "PROJECT.md"
        def conflict():
            file.write_bytes(b"edited")
            raise RuntimeError("interruption")
        with self.assertRaisesRegex(ChimeraError, "modified since"):
            install.replace(self.root.resolve(), {"PROJECT.md": b"temporary"}, conflict)
        self.assertEqual(file.read_bytes(), b"edited")
        self.assertIn("recover", self.cli("status", ok=False))
        self.assertIn("modified since", self.cli("init", "--recover", ok=False))
        self.assertEqual(file.read_bytes(), b"edited")

    def test_check_archive_does_not_discard_open_sensitivity(self):
        self.change("chimera.yml", archived_checks={"edge": {"command": ["node", "old.js"]}})
        self.change("knowledge/T-A.md", status="ready", acceptance=[
            dict(id="AC-1", method="automated", check="no-placeholders", sensitivity="edge",
                 expect="No gaps", lines=[1], source=["F-A"])])
        self.assertIn("edge", self.focus(ok=False))

    def test_interrupted_or_damaged_plan_does_not_produce_false_handoff(self):
        self.focus()
        self.put(".chimera/local/work/T-A/plan.json", "{}")
        self.assertIn("plan", self.cli("status", "--handoff", ok=False).lower())

    def test_missing_result_evidence_is_visible_in_diagnostics(self):
        self.approve()
        (self.root/".chimera/local/work/T-A/review-result.json").unlink()
        self.assertIn("review-result.json", self.cli("doctor"))
        self.assertIn("REQUEST PENDING", self.cli("status", "--handoff"))



del _Fixture

class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_interruption_restores_previous_version(self):
        from chimera_engine import install
        root = self.root
        a, b = root/"a", root/"b"
        a.write_bytes(b"old")
        def broken():
            self.assertEqual(a.read_bytes(), b"new")
            self.assertEqual(b.read_bytes(), b"added")
            raise RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            install.replace(root, {"a": b"new", "b": b"added"}, broken)
        self.assertEqual(a.read_bytes(), b"old")
        self.assertFalse(b.exists())

    def test_interrupted_transaction_recovered_after_process_exit(self):
        from chimera_engine import install
        old = self.root/"a"
        old.write_bytes(b"old")
        proc = subprocess.run([sys.executable, "-B", "-c",
            "from chimera_engine.install import replace;import os,pathlib;"
            "replace(pathlib.Path.cwd(),{'a': b'new'}, lambda: os._exit(9))"],
            cwd=self.root, env=dict(os.environ, PYTHONPATH=str(PACKAGE/"engine")))
        self.assertEqual(proc.returncode, 9)
        self.assertEqual(old.read_bytes(), b"new")
        install.recover(self.root)
        self.assertEqual(old.read_bytes(), b"old")

    def test_remote_release_must_be_official_stable_and_intact(self):
        from chimera_engine import updates
        from chimera_engine.records import ChimeraError
        import hashlib
        archive = b"example"
        data = {"tag_name":"v2.2.3", "prerelease":False, "draft":False,
                "assets":[{"name":"chimera-2.2.3.zip", "digest":"sha256:"+hashlib.sha256(archive).hexdigest()}]}
        self.assertEqual(updates.release(data)["version"], "2.2.3")
        for changed in [dict(tag_name="v2.3.0-beta"), dict(draft=True), dict(prerelease=True),
                        dict(assets=[]), dict(assets=[dict(name="chimera-2.2.3.zip")])]:
            with self.assertRaises(ChimeraError):
                updates.release(dict(data, **changed))
        with self.assertRaisesRegex(ChimeraError, "digest"):
            updates.unpack(updates.release(data), b"bad", self.root)

    def test_release_checks_cache_once_a_day_even_offline(self):
        from chimera_engine import updates
        with patch.object(updates, "settings", return_value=self.root/"state.json"), \
             patch.object(updates, "latest", side_effect=[{"version":"2.2.3"}, OSError("offline")]) as lookup:
            first = updates.refresh(now=100000)
            self.assertEqual(first["version"], "2.2.3")
            self.assertEqual(updates.refresh(now=104000)["version"], "2.2.3")
            self.assertEqual(lookup.call_count, 1)
            self.assertEqual(updates.refresh(now=200000)["version"], "2.2.3")
            updates.refresh(now=201000)
            self.assertEqual(lookup.call_count, 2)

    def test_pinned_workstation_makes_no_request(self):
        from chimera_engine import updates
        with patch.object(updates, "settings", return_value=self.root/"state.json"), \
             patch.object(updates, "latest") as lookup:
            updates.configure("pinned")
            updates.refresh()
            lookup.assert_not_called()


    def test_auto_upgrade_end_to_end_and_major_version_hold(self):
        import io
        import zipfile
        from chimera_engine import VERSION, updates, install
        from chimera_engine.records import digest
        home = self.root / "host"
        project = self.root / "project"
        project.mkdir()
        newer = VERSION.rsplit(".", 1)[0] + ".99"
        env = dict(HOME=str(home), PYTHONPATH=str(Path(yaml.__file__).parent.parent))
        def run(*args):
            p = subprocess.run([sys.executable, "-B", PACKAGE/"tools/chimera.py", *args], cwd=project,
                               text=True, capture_output=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with patch.dict(os.environ, env):
            run("init", "--kind", "document")
            run("update", "--install")
            run("update", "--mode", "auto")
            self.assertEqual(updates.shared(), home/".agents/skills/chimera")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for sub in ("engine", "tools", ".agents/skills/chimera", "integrations", "requirements.txt"):
                    paths = [PACKAGE/sub] if (PACKAGE/sub).is_file() else (PACKAGE/sub).rglob("*")
                    for p in paths:
                        if not p.is_file() or "__pycache__" in p.parts:
                            continue
                        body = p.read_bytes()
                        if p == PACKAGE/"engine/chimera_engine/__init__.py":
                            body = body.replace(VERSION.encode(), newer.encode())
                        z.writestr("chimera/"+p.relative_to(PACKAGE).as_posix(), body)
            blob = buf.getvalue()
            info = {"version": newer, "digest":digest(blob)}
            with patch.object(updates, "latest", return_value=info), patch.object(updates, "fetch", return_value=blob) as get:
                self.assertIn("available", updates.check(project))
                self.assertEqual(install.installed(project), VERSION)
                self.assertFalse(get.called)
                (project/".chimera/local/work/T-1").mkdir(parents=True)
                hold = project/".chimera/local/work/T-1/plan.json"
                hold.write_text('{"tasks":{"T-1":"x"}}')
                self.assertIn("postponed", updates.check(project, automatic=True))
                self.assertFalse(get.called)
                hold.unlink()
                record = project / "knowledge" / "C-OLD.md"
                record.write_text("---\nid: C-OLD\ntitle: Old\nsummary: Old path\ntype: component\n"
                                  "status: active\npaths: [src/gone.py]\n---\n")
                summary = updates.check(project, automatic=True)
                self.assertIn(newer, summary)
                self.assertIn("doctor", summary)
                self.assertIn("C-OLD", summary)
                self.assertEqual(install.installed(project), newer)
                self.assertEqual(json.loads((updates.shared()/install.MANIFEST).read_text())["version"], newer)
                self.assertEqual(get.call_count, 1)
                updates.configure("auto")
                info["version"] = "3.0.0"
                self.assertIn("major", updates.check(project, automatic=True))
                self.assertEqual(get.call_count, 1)
                self.assertEqual(install.installed(project), newer)

    def test_project_pin_and_notifications_are_respected(self):
        from chimera_engine import updates
        with patch.object(updates, "settings", return_value=self.root/"state.json"), \
             patch.object(updates, "latest", return_value={"version":"2.99.0"}) as lookup:
            (self.root/"chimera.yml").write_text("version: 1\nworkflow: local\nupdates: pinned\n")
            self.assertIn("pinned", updates.check(self.root, automatic=True))
            lookup.assert_not_called()
            (self.root/"chimera.yml").unlink()
            self.assertIn("available", updates.check(self.root, automatic=True))
            self.assertEqual(updates.check(self.root, automatic=True), "")
            self.assertEqual(lookup.call_count, 1)


    def test_auto_refresh_executes_new_once(self):
        import shutil
        import time
        from chimera_engine import VERSION
        home = self.root / "host"
        project = self.root / "notes"
        project.mkdir()
        staging = self.root / "local-release"
        for sub in ("tools", "engine", ".agents/skills/chimera", "integrations"):
            shutil.copytree(PACKAGE/sub, staging/sub, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(PACKAGE/"requirements.txt", staging)
        version_file = staging/"engine/chimera_engine/__init__.py"
        newer = VERSION.rsplit(".", 1)[0] + ".99"
        version_file.write_text(version_file.read_text().replace(VERSION, newer))
        env = dict(os.environ, HOME=str(home), CHIMERA_OFFLINE="0", PYTHONPATH=str(Path(yaml.__file__).parent.parent))
        def run(tool, *args):
            p = subprocess.run([sys.executable, "-B", tool, *args], cwd=project, capture_output=True,
                               text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            return p.stdout
        run(PACKAGE/"tools/chimera.py", "init", "--kind", "document")
        run(staging/"tools/chimera.py", "update", "--install")
        config = home/".agents/chimera/updates.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps({"mode":"auto", "checked":time.time(), "version":VERSION}))
        app = project/".chimera/chimera.py"
        self.assertIn("TASK-001", run(app, "new", "task", "First"))
        self.assertEqual(run(app, "--version").strip(), newer)
        self.assertEqual(len(list((project/"knowledge/tasks").glob("TASK-*.md"))), 1)
        self.assertFalse((project/".chimera/local/upgrade.pending.zip").exists())
