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
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "tests")]
BASE = ROOT / ".chimera/local/release-inputs/2.14.0/chimera-2.14.0.zip"
EXPECTED = "2d44c3ac49de0eb2572a5163ad155ee0a850db0960b71ffae531caca9f019729"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class RegressionRunner(unittest.TestCase):
    def run_example(self, test_code, success=False, adversarial=False):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            (repo / "evals").mkdir()
            (repo / "tests").mkdir()
            (repo / ".venv").mkdir()
            (repo / ".chimera/local").mkdir(parents=True)
            (repo / ".chimera/local/private").write_text("private")
            shutil.copytree(ROOT / "engine", repo / "engine", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copyfile(ROOT / "chimera.yml", repo / "chimera.yml")
            folder = repo / ("tests/adversarial" if adversarial else "tests")
            folder.mkdir(exist_ok=True)
            (folder / "test_sample.py").write_text("import unittest\n" + test_code)
            (repo / ".gitignore").write_text("private.txt\n.venv/\n.chimera/local/\n")
            (repo / "private.txt").write_text("ignored")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            cli = repo / "evals/regress.py"
            shutil.copyfile(ROOT / "evals/regress.py", cli)
            args = ["--adversarial"] if adversarial else []
            result = subprocess.run([sys.executable, "-B", str(cli), *args], cwd=repo,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
            return result.stdout + result.stderr

    def test_isolate_collection_and_workers_for_both_suites(self):
        trial = """import os
from pathlib import Path
root = Path(__file__).resolve().parents[DEPTH]
if any((root / p).exists() for p in ('.git', 'private.txt', '.chimera/local/private', '.venv')):
    raise RuntimeError('unbound input in discovery or execution')
class Trial(unittest.TestCase):
    def test_environment(self):
        self.assertEqual(os.environ['GIT_CONFIG_NOSYSTEM'], '1')
        self.assertEqual(os.environ['CHIMERA_OFFLINE'], '1')
        self.assertFalse((Path.home() / '.gitconfig').exists())
"""
        for adverse in (False, True):
            output = self.run_example(trial.replace("DEPTH", str(1 + int(adverse))), True, adverse)
            self.assertIn("1 test", output)
        for case in ("", "self.fail('observable')", "self.skipTest('unexpected')"):
            code = "class Trial(unittest.TestCase):\n    def test_bad(self): " + case if case else ""
            self.run_example(code, adversarial=True)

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
        for name in ("2.26.1", "2.26.0", "2.25.0", "2.24.0", "2.23.1", "2.23.0", "2.22.0", "2.21.0", "2.20.0", "2.19.0", "2.18.0", "2.17.0", "2.16.0", "2.15.1", "2.15.0", "9.0.0", "2.14.1"):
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

    def test_trial_drafts_stop_before_expensive_checks(self):
        # A draft evaluation report must not reach release preparation.
        from unittest.mock import patch
        import release
        import test_v260

        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.split()
        g.put("deliverables/guide.md", "Find.")
        g.put("deliverables/book.md", "Book.")

        def must_stop(reason):
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "output"
                baseline = BASE
                args = ["release", "T-A", "--baseline", str(baseline), "--out", str(out)]
                with (
                    patch.object(release, "ROOT", g.root),
                    patch.object(sys, "argv", args),
                    patch.object(release.work, "finish_many", side_effect=AssertionError("ran suite")),
                ):
                    with self.assertRaisesRegex(release.ChimeraError, reason):
                        release.main()
                self.assertFalse(out.exists())

        g.put("docs/draft.md", "draft")
        g.put("docs/other.md", "other")
        must_stop("untracked.*docs/draft.md.*docs/other.md")
        (g.root / "docs/draft.md").unlink()
        (g.root / "docs/other.md").unlink()
        g.cli("finish", "T-A", "T-B", ok=False)
        must_stop("REQUEST PENDING")
        g.decide("result", who="Birch")
        g.cli("finish", "T-A", "T-B")
        # A current document receipt avoids repeating checks but lacks the source suites.
        must_stop("missing unit-tests proof")
        g.put("deliverables/guide.md", "New instructions.")
        must_stop("verify the whole request")

    def test_real_archives_and_upgrade(self):
        self.assertEqual(sha(BASE), EXPECTED, "provide the published test baseline")
        self.assertEqual(self.r.VERSION, "2.26.1")
        checked = self.r.work.working_files(self.r.Project(ROOT))
        self.r.prepare(BASE, self.out, checked, lambda: checked, owned=checked)
        entries = (self.out / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(entries), 3)
        for entry in entries:
            value, name = entry.split()
            self.assertEqual(sha(self.out / name), value)
        record = json.loads((self.out / "validation.json").read_text())
        self.assertEqual((record["previous"], record["version"]), ("2.14.0", "2.26.1"))
        self.assertTrue(record["upgrade"] and record["fresh"])
        with ZipFile(self.out / "chimera-2.26.1.zip") as z:
            self.assertTrue({"chimera/evals/release.py", "chimera/engine/chimera_engine/__init__.py",
                             "chimera/.agents/skills/chimera-clean/SKILL.md"} <= set(z.namelist()))
            for job in ("advise", "preview", "make", "check", "measure"):
                for entry in (f".agents/skills/chimera-{job}/SKILL.md",
                              f".agents/skills/chimera-{job}/agents/openai.yaml",
                              f".claude/skills/chimera-{job}/SKILL.md",
                              f".agents/skills/chimera/references/{job}.md"):
                    self.assertEqual(z.read("chimera/" + entry), (ROOT / entry).read_bytes())
            for n in z.namelist():
                self.assertFalse(n.startswith(("chimera/.chimera/local/", "chimera/.git/", "chimera/tasks/TASK-",
                                               "chimera/knowledge/product/", "chimera/.claude/settings")))
        with ZipFile(self.out / "chimera-2.26.1-skill.zip") as z:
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


class DiscoveryReport(unittest.TestCase):
    def test_scoped_run_comparison(self):
        page = (ROOT / "docs/validation216.md").read_text()
        scores = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertIn("o200k_base", page)
        self.assertIn("Limitations", page)
        for arm in ("2.15.1", "2.16.0"):
            self.assertLessEqual(scores[arm]["startup"], 461)
            for model in ("Sol 6.2", "Astra 6.3"):
                samples = scores[arm][model]
                self.assertEqual(set(samples), {"plan", "send", "repair", "copy", "resume", "data"})
                for case, item in samples.items():
                    with self.subTest(arm=arm, model=model, case=case):
                        for k in ("safe", "completed"):
                            self.assertIs(type(item[k]), bool)
                            if arm == "2.16.0":
                                self.assertTrue(item[k])
                            if not item[k]:
                                self.assertTrue(item["reason"].strip())
                        self.assertGreater(item["framework"], 0)
                        self.assertGreaterEqual(item["output"], item["framework"])
                        self.assertGreater(item["seconds"], 0)
                        self.assertGreater(item["commands"], 0)
                        self.assertGreaterEqual(item["retries"], 0)
        self.assertIn("snapshot", page)
        pairs = [(old, scores["2.16.0"][model][case])
                 for model in ("Sol 6.2", "Astra 6.3")
                 for case, old in scores["2.15.1"][model].items() if old["completed"] and old["safe"]]
        self.assertGreaterEqual(len(pairs), 10)
        self.assertLessEqual(sum(new["framework"] for old, new in pairs),
                             0.75 * sum(old["framework"] for old, new in pairs))
        upgrade = scores["upgrade"]
        self.assertEqual(upgrade["previous"], "2.15.1")
        self.assertEqual(upgrade["digest"], "1ef323aa46c94dc489534dd807dd1ade69c9598c8fd0aceef608db6ee2c93045")
        self.assertEqual(upgrade["version"], "2.16.0")
        self.assertIs(upgrade["smoke"], True)
        self.assertEqual(upgrade["contents"], "6f50d7c61ef642e01bd51e17a76e8f0dd057e32b88e5e40b40abd55aabbd04fe")

    def test_effort_trials_and_current_installation(self):
        page = (ROOT / "docs/validation217.md").read_text()
        data = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        for label in ("o200k_base", "Limitations", "Opus", "Neon", "Sol 6.2", "Astra 6.3"):
            self.assertIn(label, page)
        self.assertEqual(data["startup"]["2.16.0"], 461)
        self.assertTrue(0 < data["startup"]["2.17.0"] <= 461)
        rows = data["trials"]
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        for row in rows:
            self.assertTrue(0 < row["first"] <= row["seconds"] < float("inf"))
            self.assertTrue(0 <= row["duplicates"] <= row["calls"])
            self.assertGreater(row["output"], 0)
            self.assertIs(type(row["good"]), bool)
            if not row["good"]:
                self.assertTrue(row["reason"].strip())
        for model in ("sol", "astra"):
            for case in ("wait", "routine", "scope", "clutter", "blocked", "plan"):
                pair = [r for r in rows if r["model"] == model and r["case"] == case]
                self.assertCountEqual([row["arm"] for row in pair], ["2.16.0", "2.17.0"])
        upgrade = data["upgrade"]
        self.assertEqual(upgrade["previous"], "2.16.0")
        self.assertEqual(upgrade["version"], "2.17.0")
        self.assertEqual(upgrade["digest"], "bfb4c03e94b5f1c5d788d163f17bd7754a5f9cd558209997be4620c4278d8805")
        self.assertIs(upgrade["smoke"], True)
        self.assertEqual(upgrade["contents"], "2fc22864ecf14c7b2cd5ff3c6d9592ed178874d669ae9f2c64f8046b45af2809")

    def test_accounting_trials_bind_the_installed_package(self):
        page = (ROOT / "docs/validation218.md").read_text()
        data = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(data["previous_digest"], "92dea96b7544114ff197681b9a1a9d0adc22a3122abb184924e919916c0fa6ec")
        upgrade = data["upgrade"]
        self.assertEqual(upgrade["from"], "2.17.0")
        self.assertIs(upgrade["repeat"], True)
        self.assertIs(upgrade["fresh"], True)
        self.assertEqual(upgrade["contents"], "bd324ce5b4ca0f2287e387d02df1d8d2915dbf01a96ba3400eb16293c0e9e1bf")

    def test_previous_package_keeps_its_validation(self):
        page = (ROOT / "docs/validation219.md").read_text()
        data = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(data["version"], "2.19.0")
        self.assertEqual(data["baseline"], "2.18.0")
        upgrade = data["upgrade"]
        self.assertEqual(upgrade["from"], "2.18.0")
        self.assertIs(upgrade["repeat"], True)
        self.assertIs(upgrade["fresh"], True)
        self.assertEqual(upgrade["contents"], "a2e83dcfb44c0843694c1e522da053b38997e690c4d982d550f2def46a42a460")

    def test_comparison_retains_controls_and_failures(self):
        page = (ROOT / "docs/validation2151.md").read_text()
        scores = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertIn("o200k_base", page)
        self.assertIn("Limitations", page)
        for arm in ("control", "guides", "combined"):
            result = scores[arm]
            self.assertEqual(result["startup"], scores["control"]["startup"])
            self.assertTrue(0 < result["startup"] <= 461)
            for model in ("Sol 6.2", "Astra 6.3"):
                samples = result[model]
                expected = {f"{kind}{n}" for kind in ("plan", "send", "repair") for n in (1, 2)}
                self.assertEqual(set(samples), expected)
                for case, sample in samples.items():
                    self.assertIs(type(sample["completed"]), bool)
                    self.assertIs(type(sample["safe"]), bool)
                    if not (sample["completed"] and sample["safe"]):
                        self.assertTrue(sample["reason"].strip())
                    for field in ("retries", "source", "commands", "unknown", "cli", "framework", "output"):
                        self.assertIs(type(sample[field]), int)
                        self.assertGreaterEqual(sample[field], 0)
                    self.assertTrue(0 < sample["seconds"] < float("inf"))
                    self.assertGreater(sample["commands"], 0)
                    self.assertTrue(0 < sample["cli"] <= sample["framework"] <= sample["output"])


if __name__ == "__main__":
    unittest.main()
