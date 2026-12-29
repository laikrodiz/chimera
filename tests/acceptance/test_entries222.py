"""Shared shortcuts for the five Chimera jobs: install, repeat, preserve, interrupt and recover."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/chimera.py"
JOBS = ("advise", "preview", "make", "check", "measure")
NAMES = tuple("chimera-" + job for job in JOBS)
HELPERS = ("chimera-migrate", "chimera-clean")
PENDING = ".chimera/local/upgrade.pending.zip"
MANIFEST = ".chimera/install.json"

# Stop the real installer the way a power cut would: no cleanup, no rollback.
KILL = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from chimera_engine import install, updates
dest, point = Path(sys.argv[2]), sys.argv[3]
if point == "written":
    real = install.write
    def write(path, *args):
        real(path, *args)
        if path.is_relative_to(dest):
            os._exit(9)
    install.write = write
else:
    real = os.link
    def link(source, journal):
        if Path(journal).is_relative_to(dest):
            os._exit(9)
        real(source, journal)
    os.link = link
updates.install_shared()
"""


def front(path):
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(head), body


def snapshot(root):
    """Every file and link, except the installer's own recovery archives."""
    found = {}
    for p in sorted(root.rglob("*")):
        name = p.relative_to(root).as_posix()
        if p.is_symlink():
            found[name] = "link", os.readlink(p)
        elif p.is_file() and "/.chimera/local/" not in "/" + name:
            found[name] = p.stat().st_mode & 0o777, p.read_bytes()
    return found


class Entries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.new_home("home")

    def new_home(self, name):
        home = self.base / name
        home.mkdir()
        self.home = home
        self.shared = home / ".agents/skills"
        self.claude = home / ".claude/skills"
        return home

    def run_tool(self, tool, *args, ok=True, cwd=None):
        return self.python("-B", str(tool), *args, code=0 if ok else 2, cwd=cwd)

    def python(self, *args, code=0, cwd=None):
        env = dict(PATH=os.environ["PATH"], HOME=str(self.home), USERPROFILE=str(self.home),
                   TMPDIR=str(self.base), CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1",
                   PYTHONPATH=str(Path(yaml.__file__).resolve().parent.parent))
        run = subprocess.run([sys.executable, *args], cwd=cwd or self.base, env=env,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def install(self, package=ROOT, ok=True):
        return self.run_tool(package / "tools/chimera.py", "update", "--install", ok=ok)

    def package(self, name, version, entries=True):
        """A complete release folder with its own version."""
        dest = self.base / name
        skip = shutil.ignore_patterns("__pycache__", *(() if entries else NAMES))
        for part in ("engine", "tools", "integrations", ".agents/skills", ".claude/skills"):
            shutil.copytree(ROOT / part, dest / part, ignore=skip)
        shutil.copy(ROOT / "requirements.txt", dest)
        init = dest / "engine/chimera_engine/__init__.py"
        lines = [f'VERSION = "{version}"' if s.startswith("VERSION = ") else s for s in init.read_text().splitlines()]
        init.write_text("\n".join(lines) + "\n")
        return dest

    def assert_complete(self, claude=True):
        for name in NAMES:
            for source, dest in ((ROOT / ".agents/skills" / name, self.shared / name),
                                 (ROOT / ".claude/skills" / name, self.claude / name)):
                if dest.parent == self.claude and not claude:
                    continue
                for p in source.rglob("*"):
                    if p.is_file():
                        self.assertEqual((dest / p.relative_to(source)).read_bytes(), p.read_bytes())
                self.assertTrue((dest / MANIFEST).is_file(), dest)
                self.assertFalse((dest / PENDING).exists(), dest)

    # Selection and content

    def test_shortcuts_are_manual_and_plain_chimera_stays_automatic(self):
        for name in NAMES:
            with self.subTest(name=name):
                source = ROOT / ".agents/skills" / name
                meta, body = front(source / "SKILL.md")
                self.assertEqual(meta["name"], name)
                policy = yaml.safe_load((source / "agents/openai.yaml").read_text())
                self.assertIs(policy["policy"]["allow_implicit_invocation"], False)
                bridge, claude_body = front(ROOT / ".claude/skills" / name / "SKILL.md")
                self.assertIs(bridge.pop("disable-model-invocation"), True)
                self.assertEqual((bridge, claude_body), (meta, body))
        for path in (".agents/skills/chimera/SKILL.md", ".claude/skills/chimera/SKILL.md"):
            self.assertNotIn("disable-model-invocation", front(ROOT / path)[0])
        self.assertFalse((ROOT / ".agents/skills/chimera/agents/openai.yaml").exists())

    def test_each_installed_shortcut_reaches_its_one_shared_procedure(self):
        self.claude.mkdir(parents=True)
        self.install()
        for job, name in zip(JOBS, NAMES):
            for host in (self.shared, self.claude):
                with self.subTest(job=job, host=host.parent.name):
                    text = (host / name / "SKILL.md").read_text()
                    self.assertIn(f"references/{job}.md", text)
                    self.assertFalse([j for j in JOBS if j != job and f"references/{j}.md" in text])
                    self.assertTrue((self.shared / "chimera/references" / f"{job}.md").is_file())

    # Normal installation

    def test_fresh_install_and_repeat_without_a_claude_folder(self):
        self.install()
        self.assert_complete(claude=False)
        self.assertFalse((self.home / ".claude").exists())
        before = snapshot(self.home)
        self.assertIn("0 files changed", self.install())
        self.assertEqual(snapshot(self.home), before)

    def test_claude_folder_gets_manual_entries_and_keeps_other_skills(self):
        other = self.claude / "my-skill/SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_text("mine")
        settings = self.home / ".claude/settings.json"
        settings.write_text('{"mine": true}')
        self.install()
        self.assert_complete()
        self.assertEqual((other.read_text(), settings.read_text()), ("mine", '{"mine": true}'))
        before = snapshot(self.home)
        self.install()
        self.assertEqual(snapshot(self.home), before)

    def test_claude_folder_linked_to_shared_skills(self):
        self.shared.mkdir(parents=True)
        self.claude.parent.mkdir()
        self.claude.symlink_to(self.shared)
        self.install()
        self.assert_complete(claude=False)
        self.interrupt(self.shared / "chimera-make")
        self.run_tool(TOOL, "update", "--recover")
        self.install()
        self.assert_complete(claude=False)

    def test_upgrade_adds_shortcuts_and_respects_saved_settings(self):
        self.claude.mkdir(parents=True)
        old = self.package("old", "2.0.1", entries=False)
        self.install(old)
        self.run_tool(old / "tools/chimera.py", "update", "--mode", "pinned")
        saved = (self.home / ".agents/chimera/updates.json").read_bytes()
        self.assertFalse(any((self.shared / n).exists() for n in NAMES))
        self.install()
        self.assert_complete()
        self.assertEqual((self.home / ".agents/chimera/updates.json").read_bytes(), saved)
        # Later releases can update shortcuts that nobody edited.
        new = self.package("new", "2.99.0")
        entry = new / ".agents/skills/chimera-make/SKILL.md"
        entry.write_text(entry.read_text() + "\nRevised.\n")
        self.install(new)
        self.assertEqual((self.shared / "chimera-make/SKILL.md").read_bytes(), entry.read_bytes())

    # Other people's files

    def test_foreign_entries_are_kept_and_do_not_block_the_update(self):
        self.claude.mkdir(parents=True)
        self.install(self.package("old", "2.0.1", entries=False))
        elsewhere = self.home / "dotfiles/check"
        elsewhere.mkdir(parents=True)
        (elsewhere / "SKILL.md").write_text("my linked skill")
        for host in (self.shared, self.claude):
            (host / "chimera-advise").mkdir()
            (host / "chimera-advise/SKILL.md").write_text("my own skill")
            (host / "chimera-preview").write_text("a file, not a folder")
            (host / "chimera-check").symlink_to(elsewhere)
            (host / "chimera-measure").symlink_to(self.home / "missing")
        kept = NAMES[:2] + NAMES[3:]

        def foreign():
            return {k: v for k, v in snapshot(self.home).items()
                    if k.startswith("dotfiles/") or any(f"skills/{n}" in k for n in kept)}

        before = foreign()
        for _ in range(2):
            out = self.install()
            self.assertEqual(foreign(), before)
            for host in (self.shared, self.claude):
                self.assertTrue((host / "chimera-make" / MANIFEST).is_file())
                for name in kept:
                    self.assertIn(f"Kept existing {host / name}.", out)
        self.assertEqual((self.shared / "chimera/scripts/engine/chimera_engine/updates.py").read_bytes(),
                         (ROOT / "engine/chimera_engine/updates.py").read_bytes())

    def test_claude_shortcut_linked_to_the_shared_one_is_kept(self):
        self.claude.mkdir(parents=True)
        self.install()
        link = self.claude / "chimera-make"
        shutil.rmtree(link)
        link.symlink_to(self.shared / "chimera-make")
        self.install()
        self.assertTrue(link.is_symlink())
        self.interrupt(self.shared / "chimera-make", self.package("new", "2.99.0"))
        self.run_tool(self.shared / "chimera/scripts/tools/chimera.py", "update", "--recover")
        self.assertTrue(link.is_symlink())
        self.assertFalse((link / PENDING).exists())

    def test_local_edits_stop_the_update_before_any_write(self):
        self.claude.mkdir(parents=True)
        self.install()
        new = self.package("new", "2.99.0")
        for host, name in ((self.shared, "chimera-advise"), (self.claude, "chimera-measure")):
            path = host / name / "SKILL.md"
            stock = path.read_bytes()
            path.write_text("my edit")
            before = snapshot(self.home)
            for package in (ROOT, new):
                with self.subTest(host=host.parent.name, package=package.name):
                    self.assertIn("modified shared file: SKILL.md", self.install(package, ok=False))
                    self.assertEqual(snapshot(self.home), before)
            path.write_bytes(stock)

    def test_human_only_helpers_keep_their_stricter_rules(self):
        self.claude.mkdir(parents=True)
        self.install()
        for name in HELPERS:
            for host, source in ((self.shared, ".agents/skills"), (self.claude, ".claude/skills")):
                self.assertEqual((host / name / "SKILL.md").read_bytes(), (ROOT / source / name / "SKILL.md").read_bytes())
            for job in NAMES:
                self.assertNotIn(name, (self.shared / job / "SKILL.md").read_text())
        # An unmanaged helper still stops installation. Only shortcuts are optional.
        self.new_home("second")
        helper = self.shared / "chimera-clean/SKILL.md"
        helper.parent.mkdir(parents=True)
        helper.write_text("someone else's cleaner")
        before = snapshot(self.home)
        self.install(ok=False)
        self.assertEqual(snapshot(self.home), before)

    # Interruption

    def interrupt(self, dest, package=None, point="written"):
        """Kill a real installation inside one destination."""
        if package is None:
            shutil.rmtree(dest)
            package = ROOT
        self.python("-B", "-c", KILL, str(package / "engine"), str(dest), point, code=9)

    def test_interrupted_first_install_preserves_update_choice(self):
        tool = ROOT / "tools/chimera.py"
        for name, mode in (("chimera", None), ("chimera-preview", None),
                           ("chimera-check", "pinned"), ("chimera-make", "notify")):
            with self.subTest(name=name, mode=mode):
                self.new_home("first-" + name)
                if mode:
                    self.run_tool(tool, "update", "--mode", mode)
                self.interrupt(self.shared / name, package=ROOT)
                self.run_tool(tool, "update", "--recover")
                if name == "chimera":
                    self.assertFalse((self.home / ".agents/chimera/updates.json").exists())
                self.install()
                self.assertIn("0 files changed", self.install())
                self.assertIn("workstation " + (mode or "auto"), self.run_tool(tool, "update"))
                self.assert_complete(claude=False)

    def test_kill_at_every_shortcut_then_recover_and_finish(self):
        self.claude.mkdir(parents=True)
        self.install()
        complete = snapshot(self.home)
        tool = self.shared / "chimera/scripts/tools/chimera.py"
        for host in (self.shared, self.claude):
            for name in NAMES:
                dest = host / name
                with self.subTest(dest=str(dest.relative_to(self.home))):
                    self.interrupt(dest)
                    self.assertTrue((dest / PENDING).is_file())
                    self.assertFalse((dest / MANIFEST).exists())
                    stopped = snapshot(self.home)
                    self.assertIn("update --recover", self.install(ok=False))
                    self.assertEqual(snapshot(self.home), stopped)
                    self.run_tool(tool, "update", "--recover")
                    self.assertFalse((dest / PENDING).exists())
                    self.assertFalse((dest / "SKILL.md").exists())
                    self.install()
                    self.assertEqual(snapshot(self.home), complete)

    def test_kill_before_the_journal_does_not_look_like_a_foreign_skill(self):
        self.install()
        complete = snapshot(self.home)
        dest = self.shared / "chimera-preview"
        self.interrupt(dest, point="journal")
        self.assertFalse((dest / PENDING).exists())
        self.assertTrue(any((dest / ".chimera/local").iterdir()), "expected a leftover from the killed run")
        self.assertNotIn("Kept", self.install())
        self.assertEqual(snapshot(self.home), complete)

    def test_interrupted_upgrade_restores_the_previous_shortcut(self):
        self.install()
        dest = self.shared / "chimera-check"
        old = (dest / "SKILL.md").read_bytes()
        new = self.package("new", "2.99.0")
        for p in (new / ".agents/skills/chimera-check").rglob("*"):
            if p.is_file():
                p.write_text(p.read_text() + "\n# Revised\n")
        self.interrupt(dest, new)
        # A different installer must diagnose the pending write before it
        # mistakes the partially replaced files for local edits or a downgrade.
        interrupted = snapshot(self.home)
        for retry in (ROOT, self.package("later", "2.99.1")):
            with self.subTest(retry=retry.name):
                self.assertIn("update --recover", self.install(retry, ok=False))
                self.assertEqual(snapshot(self.home), interrupted)
        self.run_tool(new / "tools/chimera.py", "update", "--recover")
        self.assertEqual((dest / "SKILL.md").read_bytes(), old)
        self.install(new)
        self.assertIn(b"# Revised", (dest / "SKILL.md").read_bytes())

    def test_recovery_never_discards_an_edit_made_after_interruption(self):
        self.install()
        dest = self.shared / "chimera-make"
        self.interrupt(dest)
        written = [p for p in dest.rglob("*") if p.is_file() and ".chimera" not in p.relative_to(dest).parts]
        self.assertEqual(len(written), 1)
        written[0].write_text("my late edit")
        self.assertIn("modified since interruption", self.run_tool(TOOL, "update", "--recover", ok=False))
        self.assertEqual(written[0].read_text(), "my late edit")
        self.assertTrue((dest / PENDING).is_file())

    # Projects

    def test_projects_get_procedures_but_no_shortcuts(self):
        project = self.base / "project"
        project.mkdir()
        (project / "notes.md").write_text("mine")
        self.install()
        self.assertEqual(snapshot(project).keys(), {"notes.md"})
        tool = self.shared / "chimera/scripts/tools/chimera.py"
        for root, skills in ((project, ".agents/skills/chimera"), (self.base / "custom", "Team Skills")):
            root.mkdir(exist_ok=True)
            self.run_tool(tool, "init", "--kind", "document", "--skills-root", skills, cwd=root)
            self.assertIn("Doctor: OK", self.run_tool(root / ".chimera/chimera.py", "doctor", cwd=root))
            names = snapshot(root).keys()
            self.assertFalse([n for n in names if any(entry in n for entry in NAMES)])
            for job in JOBS:
                with self.subTest(root=root.name, job=job):
                    self.assertIn(f"{skills}/references/{job}.md", names)

    def test_pinned_older_project_is_left_alone(self):
        old = self.package("old", "2.0.1", entries=False)
        for job in JOBS:
            (old / f".agents/skills/chimera/references/{job}.md").unlink(missing_ok=True)
        project = self.base / "project"
        project.mkdir()
        self.run_tool(old / "tools/chimera.py", "init", "--kind", "document", cwd=project)
        config = project / "chimera.yml"
        config.write_text(config.read_text() + "updates: pinned\n")
        before = snapshot(project)
        self.install()
        out = self.run_tool(self.shared / "chimera/scripts/tools/chimera.py", "update", "--apply", cwd=project)
        self.assertIn("pinned", out)
        self.assertEqual(snapshot(project), before)


if __name__ == "__main__":
    unittest.main()
