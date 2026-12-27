"""Check the real handoff between a complete plan and the installed skill."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "tests")]
import test_v260  # noqa: E402
import release  # noqa: E402


class Integration(unittest.TestCase):
    def test_partial_and_changed_requests_stop_before_packaging(self):
        # The fixture has its own engine, review identities and evidence.
        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.split()
        g.put("deliverables/guide.md", "Find.")
        g.cli("finish", "T-A")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.put("deliverables/book.md", "Book.")
        g.cli("finish", "T-A", "T-B", ok=False)
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.decide("result", who="Birch")
        g.cli("finish", "T-A", "T-B")
        files = release.completed(g.root, "T-B")
        self.assertIn("deliverables/guide.md", files)
        g.put("deliverables/guide.md", "New instructions.")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-B")

    def test_installable_guidance_from_skill_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            project = root / "new project"
            project.mkdir()
            zip_path = root / "skill.zip"
            release.skill_archive(ROOT, zip_path)
            with ZipFile(zip_path) as z:
                z.extractall(root)
            tool = root / "chimera/scripts/tools/chimera.py"
            env = dict(os.environ, HOME=td, CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
            def cmd(*args):
                return subprocess.check_output([sys.executable, "-B", *args], env=env, cwd=project, text=True)
            cmd(tool, "--root", ".", "init", "--kind", "document")
            checker = project / ".chimera/chimera.py"
            self.assertEqual(cmd(checker, "--version").strip(), "2.14.0")
            self.assertIn("Doctor: OK", cmd(checker, "doctor"))
            self.assertIn("build/automate", cmd(checker, "impact", "--situation", "repetition"))
            self.assertNotIn("build/automate", cmd(checker, "impact", "--situation", "Manual approval required"))
            refs = Path(".agents/skills/chimera/references")
            for name in ("principles.md", "build.md", "coordinate.md", "verify.md"):
                self.assertEqual((project / refs / name).read_bytes(), (ROOT / refs / name).read_bytes())
            self.assertIn("](build.md#automate)", (project / refs / "principles.md").read_text())
            self.assertFalse((project / "evals").exists())


if __name__ == "__main__":
    unittest.main()
