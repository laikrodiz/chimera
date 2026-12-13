"""1.4.0: compact .chimera/ runtime layout, knowledge/tasks, legacy migration."""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import tokenize
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
RULE = "---\nid: R-1\ntype: rule\ntitle: Clean\nsummary: Clean.\nstatus: active\nauthority: Owner\nsource: Policy\n---\n"
TASK = ("---\nid: {tid}\ntype: task\ntitle: Doc\nsummary: Write doc.\nstatus: ready\nowner: owner\nmode: standard\n"
        "outcome: Clean doc.\nacceptance:\n- id: AC-1\n  source: [R-1]\n  expect: No placeholders.\n"
        "  method: automated\n  check: no-placeholders\n---\n")


def run(cli, *args, cwd):
    proc = subprocess.run([sys.executable, str(cli), *args], cwd=cwd, capture_output=True, text=True)
    if not proc.returncode and "init" in args and "--kind" in args:
        from helpers import legacy_policy
        legacy_policy(cwd)
    return proc


SRC = PACKAGE / "tools" / "chimera.py"


def to_legacy(root):
    """Turn a fresh 1.4 project into the pre-1.4 layout (engine/, tools/, tasks/)."""
    (root / "engine").mkdir()
    (root / ".chimera/chimera_engine").rename(root / "engine/chimera_engine")
    (root / "tools").mkdir()
    shutil.copy2(SRC, root / "tools/chimera.py")
    (root / ".chimera/chimera.py").unlink()
    yml = root / "chimera.yml"
    text = yml.read_text(encoding="utf-8")
    text = text.replace('".chimera/chimera.py", ".chimera/chimera_engine/**"', '"tools/chimera.py", "engine/chimera_engine/**"')
    text = text.replace("knowledge_dirs: [knowledge]", "knowledge_dirs: [knowledge, tasks]")
    yml.write_text(text, encoding="utf-8")
    (root / "knowledge/tasks/.gitkeep").unlink()
    (root / "knowledge/tasks").rmdir()
    (root / "tasks").mkdir()


def same_quote_fstrings(path):
    """Spots f-strings whose replacement fields reuse the enclosing quote (legal only from Python 3.12)."""
    hits, stack = [], []
    toks = tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline)
    for tok in toks:
        name = tokenize.tok_name[tok.type]
        if name == "FSTRING_START":
            quote = tok.string.lstrip("rRfFbBuU")
            if stack and stack[-1] == quote:
                hits.append(f"{path.name}:{tok.start[0]}")
            stack.append(quote)
        elif name == "FSTRING_END":
            stack.pop()
        elif name == "STRING" and stack:
            quote = tok.string.lstrip("rRfFbBuU")[:len(stack[-1])]
            if quote == stack[-1]:
                hits.append(f"{path.name}:{tok.start[0]}")
    return hits


class Layout140(unittest.TestCase):
    @unittest.skipIf(sys.version_info < (3, 12), "older Pythons reject this syntax at import already")
    def test_engine_parses_on_python_310(self):
        files = [SRC, *sorted((PACKAGE / "engine/chimera_engine").rglob("*.py"))]
        hits = [h for f in files for h in same_quote_fstrings(f)]
        self.assertEqual(hits, [], "f-strings reusing their own quotes need Python 3.12+; README promises 3.10")

    def test_runtime_inherits_authority_of_legacy_paths(self):
        sys.path.insert(0, str(PACKAGE / "engine"))
        from chimera_engine.policy import Policy
        legacy = Policy({"version": 1, "authority": {"verification": {"paths": ["chimera.yml", "engine/**", "tools/**"], "role": "verifier"},
                                       "docs": {"paths": ["docs/**"], "role": "writer"}}})
        self.assertEqual(legacy.classify(".chimera/chimera_engine/gate.py"), [("verification", "verifier")])
        self.assertEqual(legacy.classify(".chimera/chimera.py"), [("verification", "verifier")])
        self.assertEqual(legacy.classify("docs/a.md"), [("docs", "writer")])

    def test_source_repo_cli_copies_match(self):
        self.assertEqual((PACKAGE / ".chimera/chimera.py").read_bytes(), SRC.read_bytes())

    def test_fresh_init_uses_hidden_runtime_and_knowledge_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            init = run(SRC, "init", "--kind", "document", cwd=root)
            self.assertEqual(init.returncode, 0, init.stdout + init.stderr)
            self.assertTrue((root / ".chimera/chimera.py").is_file())
            self.assertTrue((root / ".chimera/chimera_engine/cli.py").is_file())
            self.assertFalse((root / "tools").exists())
            self.assertFalse((root / "engine").exists())
            self.assertFalse((root / "tasks").exists())
            self.assertTrue((root / "knowledge/tasks").is_dir())
            self.assertIn(".chimera/local/", (root / ".gitignore").read_text(encoding="utf-8"))
            ignored = subprocess.run(["git", "check-ignore", "-q", ".chimera/chimera_engine/cli.py"], cwd=root)
            self.assertNotEqual(ignored.returncode, 0, "runtime must stay committable")
            local = root / ".chimera/chimera.py"
            new = run(local, "new", "task", "Hello", cwd=root)
            self.assertIn("Created knowledge/tasks/TASK-001-hello.md", new.stdout)
            doc = run(local, "doctor", cwd=root)
            self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
            self.assertNotIn("layout:", doc.stdout)
            # Runtime files never count as uncovered deliverables.
            fin = run(local, "finish", cwd=root)
            self.assertNotIn("no project check covers .chimera", fin.stdout)
            # An application's own tasks/ code is ordinary code: still covered, and new tasks stay in knowledge/tasks.
            (root / "knowledge/tasks/TASK-001-hello.md").unlink()
            yml = root / "chimera.yml"
            yml.write_text(yml.read_text(encoding="utf-8").replace(
                "checks:\n", "checks:\n  compile:\n    command: [python3, -c, 'pass']\n    covers: ['src/**']\n", 1)
                .replace("always: [", "always: [compile, ", 1), encoding="utf-8")
            (root / "src").mkdir()
            (root / "src/app.py").write_text("x = 1\n", encoding="utf-8")
            (root / "tasks").mkdir()
            (root / "tasks/email.py").write_text("x = 1\n", encoding="utf-8")
            fin = run(local, "finish", cwd=root)
            self.assertIn("no project check covers tasks/email.py", fin.stdout)
            self.assertNotIn("covers src/app.py", fin.stdout)
            new = run(local, "new", "task", "Again", cwd=root)
            self.assertIn("Created knowledge/tasks/TASK-001-again.md", new.stdout)
            (root / "knowledge/tasks/TASK-001-again.md").unlink()
            # A legacy top-level tasks/ folder holding TASK records is still read.
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            (root / "tasks/TASK-009-old.md").write_text(TASK.format(tid="TASK-009"), encoding="utf-8")
            ctx = run(local, "context", "TASK-009", cwd=root)
            self.assertEqual(ctx.returncode, 0, ctx.stdout + ctx.stderr)
            fin = run(local, "finish", cwd=root)
            self.assertNotIn("covers tasks/TASK-009-old.md", fin.stdout)
            self.assertIn("no project check covers tasks/email.py", fin.stdout)
            # Whole-folder ignore is flagged: it would hide the checker from Git.
            (root / ".gitignore").write_text(".chimera/\n", encoding="utf-8")
            doc = run(local, "doctor", cwd=root)
            self.assertIn(".chimera/ is ignored as a whole", doc.stdout)

    def test_checker_integrity_covers_hidden_runtime_without_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-a.md").write_text(TASK.format(tid="TASK-001"), encoding="utf-8")
            local = root / ".chimera/chimera.py"
            st = run(local, "start", "TASK-001", cwd=root)
            self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
            (root / "deliverables").mkdir(exist_ok=True)
            (root / "deliverables/a.md").write_text("# Doc\n\nReady.\n", encoding="utf-8")
            target = root / ".chimera/chimera_engine/builtin.py"
            target.write_text(target.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
            fin = run(local, "finish", "TASK-001", cwd=root)
            self.assertEqual(fin.returncode, 1, fin.stdout)
            self.assertIn("checker or skill files changed during this task: .chimera/chimera_engine/builtin.py", fin.stdout)
            # Local state under .chimera/local never shows up as a working file.
            self.assertNotIn("covers .chimera/local", fin.stdout)
            self.assertNotIn("files changed during this task: .chimera/local", fin.stdout)

    def test_upgrade_migrates_legacy_layout_after_tasks_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            to_legacy(root)
            legacy = root / "tools/chimera.py"
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            (root / "tasks/TASK-001-a.md").write_text(TASK.format(tid="TASK-001"), encoding="utf-8")
            (root / "tasks/TASK-002-b.md").write_text(TASK.format(tid="TASK-002"), encoding="utf-8")
            doc = run(legacy, "doctor", cwd=root)
            self.assertIn("layout: pre-1.4 runtime", doc.stdout)
            self.assertEqual(run(legacy, "start", "TASK-001", cwd=root).returncode, 0)
            self.assertEqual(run(legacy, "start", "TASK-002", cwd=root).returncode, 0)
            # Active tasks postpone the move: their baselines name the old paths.
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertEqual(up.returncode, 0, up.stdout + up.stderr)
            self.assertIn("postponed", up.stdout)
            self.assertTrue((root / "engine/chimera_engine").is_dir())
            self.assertFalse((root / ".chimera/chimera_engine").exists())
            # Finish one, cancel the other.
            run(legacy, "start", "--restart", "TASK-001", "--reason", "upgraded Chimera", cwd=root)
            (root / "deliverables").mkdir(exist_ok=True)
            (root / "deliverables/a.md").write_text("# Doc\n\nReady.\n", encoding="utf-8")
            fin = run(legacy, "finish", "TASK-001", cwd=root)
            self.assertIn("VERIFIED", fin.stdout.splitlines()[0])
            t2 = root / "tasks/TASK-002-b.md"
            t2.write_text(t2.read_text(encoding="utf-8").replace("status: active", "status: cancelled")
                          .replace("status: ready", "status: cancelled"), encoding="utf-8")
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertEqual(up.returncode, 0, up.stdout + up.stderr)
            self.assertNotIn("postponed", up.stdout)
            self.assertIn("engine/chimera_engine/ -> .chimera/chimera_engine/", up.stdout)
            self.assertEqual(up.stdout.count(".chimera/chimera_engine/"), 1, up.stdout)
            self.assertTrue((root / ".chimera/chimera_engine/cli.py").is_file())
            self.assertTrue((root / ".chimera/chimera.py").is_file())
            self.assertFalse((root / "engine").exists())
            self.assertIn("chimera-forwarder", legacy.read_text(encoding="utf-8"))
            # Old commands keep working through the forwarder; tasks/ stays where it was.
            self.assertTrue((root / "tasks/TASK-001-a.md").is_file())
            for cli in (legacy, root / ".chimera/chimera.py"):
                doc = run(cli, "doctor", cwd=root)
                self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
                self.assertNotIn("layout:", doc.stdout)
            new = run(legacy, "new", "task", "Next", cwd=root)
            self.assertIn("Created tasks/TASK-003-next.md", new.stdout)
            fin = run(legacy, "finish", cwd=root)
            self.assertNotIn("no project check covers", fin.stdout)
            # Idempotent: a second upgrade does not migrate again.
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertNotIn(" -> ", up.stdout)

    def test_migration_repairs_gitignore_skips_stale_and_symlinks_and_survives_cp1252(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            to_legacy(root)
            legacy = root / "tools/chimera.py"
            (root / ".gitignore").write_text(".chimera/\n__pycache__/\n", encoding="utf-8")
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            task = root / "tasks/TASK-001-a.md"
            task.write_text(TASK.format(tid="TASK-001"), encoding="utf-8")
            self.assertEqual(run(legacy, "start", "TASK-001", cwd=root).returncode, 0)
            task.unlink()  # a started task whose record was deleted cannot block migration forever
            # A symlinked CLI is left alone and nothing moves.
            real = root / "real-cli.py"
            legacy.rename(real)
            legacy.symlink_to(real)
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertIn("tools/chimera.py is a symlink", up.stdout)
            self.assertTrue((root / "engine/chimera_engine").is_dir())
            legacy.unlink()
            real.rename(legacy)
            env = dict(os.environ, PYTHONIOENCODING="cp1252")
            up = subprocess.run([sys.executable, str(SRC), "init", "--upgrade"], cwd=root, capture_output=True, text=True, env=env)
            self.assertEqual(up.returncode, 0, up.stdout + up.stderr)
            self.assertNotIn("postponed", up.stdout)
            self.assertIn("replaced the whole-folder .chimera/ ignore", up.stdout)
            self.assertIn("Commit the moved runtime", up.stdout)
            self.assertIn("Run `python3 .chimera/chimera.py doctor`", up.stdout)
            self.assertIn(".chimera/local/", (root / ".gitignore").read_text(encoding="utf-8").splitlines())
            ignored = subprocess.run(["git", "check-ignore", "-q", ".chimera/chimera_engine/cli.py"], cwd=root)
            self.assertNotEqual(ignored.returncode, 0)
            self.assertTrue((root / ".chimera/chimera_engine/cli.py").is_file())

    def test_postponed_upgrade_points_at_existing_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            to_legacy(root)
            legacy = root / "tools/chimera.py"
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            (root / "tasks/TASK-001-a.md").write_text(TASK.format(tid="TASK-001"), encoding="utf-8")
            self.assertEqual(run(legacy, "start", "TASK-001", cwd=root).returncode, 0)
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertIn("postponed", up.stdout)
            self.assertIn("Run `python3 tools/chimera.py doctor`", up.stdout)
            self.assertIn("from a newer Chimera copy", up.stdout)
            doc = run(legacy, "doctor", cwd=root)
            self.assertIn("from a newer Chimera copy", doc.stdout)

    def test_runtime_hidden_by_broad_ignore_postpones_migration_and_stays_hashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            to_legacy(root)
            gi = root / ".gitignore"
            gi.write_text(gi.read_text(encoding="utf-8") + ".*\n!.gitignore\n!.agents\n!.claude\n", encoding="utf-8")
            up = run(SRC, "init", "--upgrade", cwd=root)
            self.assertEqual(up.returncode, 0, up.stdout + up.stderr)
            self.assertIn("Git would ignore .chimera/chimera_engine/", up.stdout)
            self.assertTrue((root / "engine/chimera_engine").is_dir())
        with tempfile.TemporaryDirectory() as tmp:
            # A fresh project whose runtime got ignored later still catches checker tampering.
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            self.assertEqual(run(SRC, "init", "--kind", "document", cwd=root).returncode, 0)
            (root / ".gitignore").write_text(".*\n!.gitignore\n!.agents\n!.claude\n", encoding="utf-8")
            (root / "knowledge/rules").mkdir(parents=True)
            (root / "knowledge/rules/R-1.md").write_text(RULE, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-a.md").write_text(TASK.format(tid="TASK-001"), encoding="utf-8")
            local = root / ".chimera/chimera.py"
            self.assertEqual(run(local, "start", "TASK-001", cwd=root).returncode, 0)
            (root / "deliverables").mkdir(exist_ok=True)
            (root / "deliverables/a.md").write_text("# Doc\n\nReady.\n", encoding="utf-8")
            target = root / ".chimera/chimera_engine/builtin.py"
            target.write_text(target.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
            fin = run(local, "finish", "TASK-001", cwd=root)
            self.assertIn("checker or skill files changed during this task: .chimera/chimera_engine/builtin.py", fin.stdout)


if __name__ == "__main__":
    unittest.main()
