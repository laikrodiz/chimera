"""Independent, project-only acceptance checks. No registration in generated projects."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))
BASE = ROOT / ".chimera/local/release-inputs/chimera-2.13.0.zip"
EXPECTED = "b716b74605d03673c5d3c0d13104c53a16b4796a02df5cb0cef266c18d927b34"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class RegressionRunner(unittest.TestCase):
    def run_example(self, test_code, success=False):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            (repo / "evals").mkdir()
            (repo / "tests").mkdir()
            (repo / ".venv").mkdir()
            (repo / ".chimera/local").mkdir(parents=True)
            (repo / ".chimera/local/private").write_text("private")
            (repo / "tests/test_sample.py").write_text("import unittest\n" + test_code)
            cli = repo / "evals/regress.py"
            shutil.copyfile(ROOT / "evals/regress.py", cli)
            result = subprocess.run([sys.executable, "-B", str(cli)], cwd=repo,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
            return result.stdout + result.stderr

    def test_isolated_discovery(self):
        text = self.run_example("""from pathlib import Path
class Trial(unittest.TestCase):
    def test_home(self):
        root = Path(__file__).parent.parent
        self.assertNotEqual(Path.home(), root)
        self.assertFalse((root / '.venv').exists())
        self.assertFalse((root / '.chimera/local/private').exists())
        (Path.home() / "unique").write_text("private")
    def test_ok(self):
        self.assertTrue(True)
""", True)
        self.assertIn("2 tests", text)

    def test_incomplete_or_failed_run_cannot_pass(self):
        for body in ("self.fail('observable')", "self.skipTest('unexpected')", "raise ValueError()"):
            self.run_example("class Trial(unittest.TestCase):\n    def test_bad(self): " + body)
        self.run_example("")
        self.run_example("raise ImportError('broken collection')")
        self.run_example("""class Trial(unittest.TestCase):
    @unittest.expectedFailure
    def test_bad(self): self.fail("unsolved")
""")
        self.run_example("""class Trial(unittest.TestCase):
    def test_once(self): pass
def load_tests(loader, tests, pattern):
    return unittest.TestSuite([tests, tests])
""")

    def test_partial_stdout_does_not_hide_report(self):
        self.run_example("""class Trial(unittest.TestCase):
    def test_partial(self): print("note", end="")
""", True)


class Packaging(unittest.TestCase):
    def setUp(self):
        import release
        self.r = release
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name).resolve()
        self.out = self.home / "artifacts"

    def test_project_points_to_one_command(self):
        self.assertIn("evals/release.py", (ROOT / "docs/release.md").read_text())
        self.assertIn("docs/release.md", (ROOT / "PROJECT.md").read_text())

    def test_no_silent_adversarial_skip(self):
        self.r.check_adversarial("....\nRan 4 tests in 0.1s\n\nOK\n")
        for text in ("", "OK", "Ran 0 tests in 0s\nOK", "Ran 2 tests in 0s\nOK (skipped=1)"):
            with self.assertRaises(self.r.ChimeraError):
                self.r.check_adversarial(text)

    def test_untracked_files_need_explicit_scope(self):
        files = self.r.work.working_files(self.r.Project(ROOT))
        existing = set(files)
        files.update({"docs/unexpected.env": "draft", "tasks/TASK-X.md": "private",
                      ".env": "private", ".chimera/local/keep": "private"})
        with self.assertRaisesRegex(self.r.ChimeraError, "untracked"):
            self.r.public_files(files, self.home, existing)
        del files["docs/unexpected.env"]
        files["docs/new-note.md"] = "note"
        selected = self.r.public_files(files, self.home, existing | {"./docs/new-note.md"})
        self.assertIn("docs/new-note.md", selected)
        self.assertTrue({"tasks/TASK-X.md", ".env", ".chimera/local/keep"}.isdisjoint(selected))

    def test_no_downgrade_or_invalid_baseline(self):
        self.assertEqual(sha(BASE), EXPECTED)
        for name in ("2.14.0", "9.0.0", "2.13.1"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                f = self.home / f"chimera-{name}.zip"
                shutil.copyfile(BASE, f)
                (self.home / "SHA256SUMS").write_text(f"{sha(f)}  {f.name}\n")
                with self.assertRaises((ValueError, self.r.ChimeraError)):
                    self.r.previous(f, Path(td))
        for content in [None, b"", b"invalid"]:
            f = self.home / BASE.name
            if content is not None:
                f.write_bytes(content)
            with self.assertRaises((OSError, ValueError, self.r.ChimeraError, BadZipFile)):
                self.r.previous(f, self.home / "old")

    def test_reject_unsafe_members_and_corrupted_archive(self):
        f = self.home / "guide"
        f.write_bytes(b"approved")
        link = self.home / "link"
        link.symlink_to(f)
        hashed = {"guide": self.r.work._hash_path(self.home, "guide")}
        dest = self.home / "sample.zip"
        for bad in [{}, {"link": hashed["guide"]}, {"../guide": hashed["guide"]}]:
            with self.assertRaises((OSError, ValueError, self.r.ChimeraError)):
                self.r.archive(self.home, bad, self.home / "invalid.zip")
        self.r.archive(self.home, hashed, dest)
        with ZipFile(dest, "a") as z:
            z.writestr("chimera/extra", "late")
        with self.assertRaises((ValueError, self.r.ChimeraError)):
            self.r.check_archive(dest, hashed)
        f.write_bytes(b"later")
        with self.assertRaises((ValueError, self.r.ChimeraError)):
            self.r.archive(self.home, hashed, self.home / "changed.zip")

    def test_transaction_refuses_overwrite_and_aborts_before_checksums(self):
        self.out.mkdir()
        original = self.out / "SHA256SUMS"
        original.write_text("owner")
        with self.assertRaises((OSError, ValueError, self.r.ChimeraError)):
            with self.r.destination(self.out):
                self.fail("overwrote prior output")
        self.assertEqual(original.read_text(), "owner")
        target = self.home / "retry"
        with self.assertRaises(InterruptedError):
            with self.r.destination(target) as stage:
                (stage / "sample.zip").write_bytes(b"partial")
                raise InterruptedError()
        self.assertFalse(target.exists())
        self.assertEqual(set(self.home.iterdir()), {self.out})
        with self.r.destination(target) as stage:
            (stage / "sample.zip").write_bytes(b"valid")
            (stage / "SHA256SUMS").write_text("complete")
        self.assertEqual((target / "sample.zip").read_bytes(), b"valid")

    def test_real_archives_and_upgrade(self):
        self.assertEqual(sha(BASE), EXPECTED, "provide the published test baseline")
        self.assertEqual(self.r.VERSION, "2.14.0")
        checked = self.r.work.working_files(self.r.Project(ROOT))
        self.r.prepare(BASE, self.out, checked, lambda: checked, owned=checked)
        entries = (self.out / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(entries), 3)
        for entry in entries:
            value, name = entry.split()
            self.assertEqual(sha(self.out / name), value)
        record = json.loads((self.out / "validation.json").read_text())
        self.assertEqual((record["previous"], record["version"]), ("2.13.0", "2.14.0"))
        self.assertTrue(record["upgrade"] and record["fresh"])
        with ZipFile(self.out / "chimera-2.14.0.zip") as z:
            self.assertTrue({"chimera/evals/release.py", "chimera/engine/chimera_engine/__init__.py",
                             "chimera/.agents/skills/chimera-clean/SKILL.md"} <= set(z.namelist()))
            for n in z.namelist():
                self.assertFalse(n.startswith(("chimera/.chimera/local/", "chimera/.git/", "chimera/tasks/TASK-",
                                               "chimera/knowledge/product/", "chimera/.claude/settings")))
        with ZipFile(self.out / "chimera-2.14.0-skill.zip") as z:
            self.assertNotIn("chimera/scripts/evals/release.py", z.namelist())
            self.assertNotIn("chimera/scripts/tools/release.py", z.namelist())
            self.assertFalse(any(".chimera/local/" in n for n in z.namelist()))
            self.assertEqual(z.read("chimera/scripts/engine/chimera_engine/__init__.py"),
                             (ROOT / "engine/chimera_engine/__init__.py").read_bytes())

    def test_drift_at_publication_is_not_a_release(self):
        files = self.r.work.working_files(self.r.Project(ROOT))
        with self.assertRaisesRegex(self.r.ChimeraError, "changed"):
            self.r.prepare(BASE, self.out, files, lambda: {**files, "new.md": "late"}, owned=files)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
