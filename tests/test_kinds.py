"""Built-in checks, policy profiles and `sdlc init`: support for projects that are not software."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import PACKAGE, run_cli  # noqa: E402

from chimera_engine import builtin, profiles  # noqa: E402
from chimera_engine.policy import Policy  # noqa: E402
from chimera_engine.records import ChimeraError, load_yaml  # noqa: E402


class Builtins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text(text, encoding="utf-8")

    def run_spec(self, **spec):
        return builtin.run(self.root, spec)

    def test_sections_and_missing_file(self):
        self.write("doc.md", "# Title\n\n## Purpose\ntext\n\n## Steps ##\n1. go\n")
        self.assertTrue(self.run_spec(builtin="sections", files=["doc.md"], require=["purpose", "steps"])[0])
        ok, msgs = self.run_spec(builtin="sections", files=["doc.md"], require=["Owner"])
        self.assertFalse(ok)
        self.assertIn("Owner", msgs[0])
        self.assertFalse(self.run_spec(builtin="sections", files=["nope.md"], require=["x"])[0])
        self.assertTrue(self.run_spec(builtin="sections", files=["nope.md"], require=["x"], allow_none=True)[0])
        ok, msgs = self.run_spec(builtin="sections", files=["doc.md", "missing.md"], require=["purpose"])
        self.assertFalse(ok)
        self.assertTrue(any("missing file: missing.md" in m for m in msgs))

    def test_phrases_match_whole_words_and_ignore_spacing(self):
        self.write("doc.md", "We use Mastodon.\nRefunds are available\nwithin 30 days.")
        self.assertTrue(self.run_spec(builtin="phrases", files=["doc.md"], forbid=["TODO"])[0])
        self.assertTrue(self.run_spec(builtin="phrases", files=["doc.md"], require=["refunds are available within 30 days."])[0])
        self.write("doc.md", "Finish this TODO later")
        ok, msgs = self.run_spec(builtin="phrases", files=["doc.md"], forbid=["todo"])
        self.assertFalse(ok)
        self.assertNotIn("Finish", " ".join(msgs), "messages must not echo file contents")

    def test_links_resolve_and_stay_inside(self):
        self.write("a.md", "[b](b.md) [web](https://example.com) [top](#x) [anchor](b.md#part)")
        self.write("b.md", "x")
        self.assertTrue(self.run_spec(builtin="links", files=["a.md"])[0])
        self.write("a.md", "[gone](missing.md) [out](../../etc/passwd)")
        ok, msgs = self.run_spec(builtin="links", files=["a.md"])
        self.assertFalse(ok)
        self.assertTrue(any("broken link" in m for m in msgs) and any("leaves the project" in m for m in msgs))

    def test_words_table_exists(self):
        self.write("w.md", "one two three")
        self.assertFalse(self.run_spec(builtin="words", files=["w.md"], min=5)[0])
        self.assertTrue(self.run_spec(builtin="words", files=["w.md"], min=1, max=3)[0])
        self.write("d.csv", "id,source,value\n1,survey,3\n2,,4\n")
        ok, msgs = self.run_spec(builtin="table", files=["d.csv"], columns=["id", "date"], nonempty=["source"])
        self.assertFalse(ok)
        self.assertTrue(any("date" in m for m in msgs) and any("line(s) 3" in m for m in msgs))
        self.assertTrue(self.run_spec(builtin="exists", files=["d.csv", "w.md"])[0])
        self.assertFalse(self.run_spec(builtin="exists", files=["d.csv", "report.pdf"])[0])

    def test_symlinks_are_not_read(self):
        secret = self.root / "outside.txt"
        secret.write_text("TODO", encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "link.md").symlink_to(secret)
        ok, msgs = self.run_spec(builtin="phrases", files=["docs/*.md"], forbid=["TODO"])
        self.assertFalse(ok)
        self.assertIn("symlink", msgs[0])

    def test_policy_rejects_bad_builtin_and_resolves_against(self):
        base = {"version": 1, "checks": {"c": {"builtin": "phrases", "files": ["a.md"], "require": ["x"]},
                                         "c-bad": {"against": "c", "files": ["bad.md"]}}}
        policy = Policy(base)
        self.assertEqual(policy.checks["c-bad"]["require"], ["x"])
        self.assertEqual(policy.checks["c-bad"]["files"], ["bad.md"])
        for broken in ({"builtin": "magic", "files": ["a"]}, {"builtin": "sections", "files": ["a"]},
                       {"against": "missing", "files": ["a"]}, {"builtin": "words", "files": ["a"], "min": -1}):
            with self.assertRaises(ChimeraError):
                Policy({"version": 1, "checks": {"x": broken}})
        with self.assertRaises(ChimeraError):
            Policy({"version": 1, "acceptance": {"standard": {"reviews": 1, "author_may_fill": "yes"}}})


class Init(unittest.TestCase):
    def test_every_kind_and_shape_produces_a_valid_policy(self):
        for kind in profiles.KINDS:
            for me in (None, "me-login"):
                Policy(load_yaml(profiles.render(kind, me), kind))

    def test_init_writes_a_project_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = run_cli("--root", tmp, "init", "--kind", "process", "--solo", "me-login")
            self.assertEqual(out.returncode, 0, out.stderr)
            policy_text = (Path(tmp) / "chimera.yml").read_text()
            self.assertIn("author_may_fill: true", policy_text)
            self.assertIn(".agents/skills/chimera/**", policy_text)
            self.assertIn(".chimera/chimera_engine/**", policy_text)
            self.assertIn("start TASK-ID", (Path(tmp) / "AGENTS.md").read_text())
            self.assertEqual((Path(tmp) / "CLAUDE.md").read_text(), "@AGENTS.md\n")
            self.assertTrue((Path(tmp) / ".claude/skills/chimera/SKILL.md").is_file())
            self.assertIn("CLAUDE.md", policy_text)
            self.assertIn(".claude/**", policy_text)
            self.assertTrue((Path(tmp) / "PROJECT.md").is_file())
            gitignore = (Path(tmp) / ".gitignore").read_text()
            self.assertIn(".chimera/local/", gitignore)
            self.assertIn("__pycache__/", gitignore)
            self.assertIn(".claude/settings.local.json", gitignore)
            self.assertEqual(run_cli("--root", tmp, "validate").returncode, 0)
            again = run_cli("--root", tmp, "init", "--kind", "process")
            self.assertEqual(again.returncode, 2)
            self.assertIn("already exists", again.stderr)
            # Preserves existing CLAUDE.md and prints @AGENTS.md hint when missing, even on --force.
            (Path(tmp) / "CLAUDE.md").write_text("# Existing Claude instructions\n", encoding="utf-8")
            forced = run_cli("--root", tmp, "init", "--kind", "process", "--force")
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertIn("Existing Claude instructions", (Path(tmp) / "CLAUDE.md").read_text())
            self.assertIn("@AGENTS.md", forced.stdout)
            bad = run_cli("--root", tmp, "init", "--kind", "process", "--solo", "a b", "--force")
            self.assertEqual(bad.returncode, 2)

    def test_init_bridges_preserves_existing_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            custom_policy = (root / "chimera.yml").read_text(encoding="utf-8") + "# custom policy comment\n"
            (root / "chimera.yml").write_text(custom_policy, encoding="utf-8")
            (root / "CLAUDE.md").unlink()
            (root / ".claude/skills/chimera/SKILL.md").unlink()
            res = run_cli("--root", tmp, "init", "--bridges")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual((root / "chimera.yml").read_text(encoding="utf-8"), custom_policy)
            self.assertEqual((root / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
            self.assertTrue((root / ".claude/skills/chimera/SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
