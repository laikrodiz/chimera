"""Isolated releases through the public CLI. Reviewers, destinations and receipts are synthetic."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160  # noqa: E402  Import the module, so its tests are not discovered twice.
from chimera_engine.records import ChimeraError, Project  # noqa: E402

GUIDE, OTHER = "deliverables/guide.md", "tests/other.py"
RECEIPT = dict(ref="desk", sha256="0" * 64, version="rev-1", access=True, behavior=True)


class Isolated(unittest.TestCase):
    cli, put, change = test_v160.Gates.cli, test_v160.Gates.put, test_v160.Gates.change
    record, task = test_v160.Gates.record, test_v160.Gates.task
    git = False

    def setUp(self):
        test_v160.Gates.setUp(self)
        self.root = self.root.resolve()
        self.put(OTHER, "value = 1\n")
        if self.git:
            self.run_git("init", "-q")
            self.commit()
        self.at = None
        self.tid = self.accept("Deliver guide", "New guide.\n")

    def run_git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def commit(self):
        self.run_git("add", "-A")
        self.run_git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "base")

    def call(self, *args, **kw):
        return self.cli(*(["--root", str(self.at)] if self.at else []), *args, **kw)

    def decide(self, stage, tid, approve=True):
        packet = json.loads(self.call("review", stage, tid))
        self.call("review", stage, tid, "--by", {"plan": "Pine", "result": "Slate"}[stage],
                  "--approve" if approve else "--reject", "--revision", packet["revision"],
                  stdin=json.dumps({k: f"Fixture {stage} evidence for {k}" for k in packet["required"]}))

    def begin(self, outcome):
        task = dict(outcome=outcome, source=["F-A"], owns=[GUIDE], delivery={"ref": "desk"},
                    check="no-placeholders", proves=["readiness", "authorization"])
        root = self.at or self.root
        before = set(Project(root).records)
        self.call("plan", "release", "--submit", stdin=json.dumps(dict(request=outcome + ".", tasks=[task])))
        tid, = set(Project(root).records) - before
        self.decide("plan", tid)
        self.call("start", tid)
        return tid

    def accept(self, outcome, text=None):
        tid = self.begin(outcome)
        if text:
            self.put(GUIDE, text)
        self.call("finish", tid, ok=False)
        self.decide("result", tid)
        self.assertIn("REQUEST VERIFIED", self.call("finish", tid))
        return tid

    def prepare(self, name="v1", *extra, tid=None, ok=True):
        out = self.cli("scratch", "--release", name, "--from", tid or self.tid, *map(str, extra), ok=ok)
        return Path(out.strip().splitlines()[-1]) if ok else out

    def guard(self, phase, copy):
        from chimera_engine import candidate
        return candidate.guard(candidate.open_root(copy), phase)

    def blocked(self, copy, text="."):
        for phase in ("verify", "before"):
            with self.assertRaisesRegex(ChimeraError, text):
                self.guard(phase, copy)
        self.assertRegex(" ".join(self.guard("after", copy)), text)

    # Exact inputs

    def test_release_is_verified_while_the_project_moves_on(self):
        self.put("tests/unfinished.py", "broken(")
        copy = self.prepare()
        self.assertFalse((copy / "tests/unfinished.py").exists())
        self.assertEqual((copy / GUIDE).read_text(), "New guide.\n")
        self.at = copy
        tid = self.accept("Publish the approved guide")
        self.put(OTHER, "value = 2\n")
        self.assertEqual(self.guard("before", copy), [])
        self.assertEqual(Project(self.root).task(self.tid).status, "accepted")
        self.assertNotIn(tid, Project(self.root).records)

    def test_only_the_original_project_can_prepare_a_release(self):
        self.at = self.prepare()
        tid = self.accept("Send the approved guide")
        error = self.call("scratch", "--release", "nested", "--from", tid, ok=False)
        self.assertIn("original project", error)
        self.assertFalse((self.at / ".chimera/local/scratch/releases/nested").exists())
        self.assertEqual(self.guard("before", self.at), [])

    def test_existing_nested_release_never_confirms_delivery(self):
        from chimera_engine import candidate
        self.at = self.prepare()
        tid = self.accept("Send the approved guide")
        # Reproduce an older copy made before the single-level restriction.
        with mock.patch.object(candidate, "registered", return_value=False):
            nested = candidate.prepare(candidate.open_root(self.at), "older", tid)
        self.change("chimera.yml", independent_review="off")
        self.blocked(self.at)
        self.blocked(nested, "original project")

    def test_neighbouring_task_progress_does_not_block_a_copy(self):
        self.task("T-B", "Change second", [1])
        tid = self.accept("Deliver newer guide", "Newer guide.\n")
        self.change("knowledge/T-B.md", status="active")
        copy = self.prepare(tid=tid)
        self.assertEqual(Project(copy).task("T-B").status, "proposed")

    def test_changed_original_needs_its_exact_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp).resolve() / "archive"
            shutil.copytree(self.root, archive)
            self.put(GUIDE, "Later draft.\n")
            self.assertIn(GUIDE, self.prepare(ok=False))
            self.assertFalse((self.root / ".chimera/local/scratch/releases/v1").exists())
            self.assertEqual((self.prepare("v1", "--source", archive) / GUIDE).read_text(), "New guide.\n")
            self.cli("scratch", "--released", "v1")
            self.assertFalse((self.root / ".chimera/local/scratch/releases/v1").exists())
            (archive / GUIDE).write_text("Almost the same.\n")
            self.assertIn(GUIDE, self.prepare("v2", "--source", archive, ok=False))

    def test_unaccepted_or_revoked_work_cannot_be_released(self):
        tid = self.begin("Deliver another guide")
        self.prepare(tid=tid, ok=False)
        self.prepare(tid="TASK-404", ok=False)
        for name in ("", "../x", "a/b"):
            self.prepare(name, ok=False)

    def test_unfinished_neighbour_inside_the_accepted_version_is_refused(self):
        self.task("T-B", "Change second", [1])
        self.change("knowledge/T-B.md", owns=[OTHER], depends_on=[])
        self.cli("plan", "feature", "T-B", stdin="Change second.")
        self.decide("plan", "T-B")
        self.cli("start", "T-B")
        tid = self.begin("Deliver mixed guide")
        self.put(GUIDE, "Mixed.\n")
        self.put(OTHER, "value = 3\n")
        self.cli("finish", tid, ok=False)
        self.decide("result", tid)
        self.cli("finish", tid)
        self.assertIn(OTHER, self.prepare(tid=tid, ok=False))

    def test_a_project_tool_missing_from_the_copy_stops_early(self):
        policy = yaml.safe_load((self.root / "chimera.yml").read_text())
        policy["checks"]["tool"] = dict(command=[".venv/bin/tool"], covers=[GUIDE], reusable=False)
        policy["always"] = ["tool"]
        (self.root / "chimera.yml").write_text(yaml.safe_dump(policy))
        self.put(".venv/bin/tool", "#!/bin/sh\nexit 0\n")
        (self.root / ".venv/bin/tool").chmod(0o755)
        tid = self.accept("Deliver with tool", "Tool guide.\n")
        self.assertIn("tool", self.prepare(tid=tid, ok=False))

    def checked_by(self, **spec):
        """An ordinary command that nobody classified as safe to reuse."""
        policy = yaml.safe_load((self.root / "chimera.yml").read_text())
        policy["checks"]["build"] = dict(command=[sys.executable, "-c", "print('ok')"], covers=[GUIDE],
                                         reusable=False) | spec
        policy["always"] = ["build"]
        (self.root / "chimera.yml").write_text(yaml.safe_dump(policy))
        return self.accept("Deliver built guide", "Built guide.\n")

    def test_ordinary_fresh_commands_can_be_released(self):
        tid = self.checked_by()
        report = json.loads((self.root / ".chimera/local/work" / tid / "finish.json").read_text())
        self.assertIn("inputs", report["external_inputs"])
        self.put("tests/unfinished.py", "broken(")
        self.at = self.prepare(tid=tid)
        self.accept("Publish the built guide")

    def test_checks_that_used_ignored_files_cannot_be_released(self):
        with (self.root / ".gitignore").open("a") as f:
            f.write("\nprivate/\n")
        self.put("private/data.txt", "hidden\n")
        tid = self.checked_by(covers=[GUIDE, "private/data.txt"])
        self.assertIn("ignored", self.prepare(tid=tid, ok=False))

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_installed_packages_are_private_or_the_release_stops(self):
        from chimera_engine import candidate
        with (self.root / ".gitignore").open("a") as f:
            f.write("\nnode_modules/\n")
        self.put("node_modules/pkg/index.js", "module.exports = 1\n")
        tid = self.checked_by(command=["node", "-e", "if (require('pkg') !== 1) process.exit(1)"])
        copy = self.prepare(tid=tid)
        self.put("node_modules/pkg/index.js", "module.exports = 2\n")
        self.at = copy
        self.accept("Publish the built guide")
        self.at = None
        package = copy / "node_modules/pkg/index.js"
        package.write_text("module.exports = 3\n")
        self.blocked(copy, "node_modules")
        package.write_text("module.exports = 1\n")
        (copy / "node_modules/.cache").mkdir()
        (copy / "node_modules/.cache/x").write_text("tool cache")
        self.assertEqual(self.guard("before", copy), [])
        candidate.preserve(candidate.open_root(copy), RECEIPT)
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())
        self.put("node_modules/pkg/index.js", "module.exports = 1\n")
        (self.root / "node_modules/live").symlink_to(self.root / "tests", target_is_directory=True)
        self.assertIn("node_modules", self.prepare("v2", tid=tid, ok=False))

    # Guard

    def test_only_release_records_may_be_added(self):
        copy = self.prepare()
        self.at = copy
        self.begin("Publish the approved guide")
        self.assertEqual(self.guard("verify", copy), [])
        for name, text in ((GUIDE, "Edited.\n"), ("tests/new.py", "v=1"), ("knowledge/F-A.md", "Changed.\n")):
            with self.subTest(name=name):
                path = copy / name
                old = path.read_bytes() if path.exists() else None
                path.write_text(text)
                self.blocked(copy)
                path.write_bytes(old) if old else path.unlink()
        self.assertEqual(self.guard("before", copy), [])

    def test_parent_authority_is_rechecked(self):
        copy = self.prepare()
        work = self.root / ".chimera/local/work" / self.tid
        policy = yaml.safe_load((self.root / "chimera.yml").read_text())
        policy["checks"]["no-placeholders"]["files"] = ["nothing/**"]
        rule = (self.root / "knowledge/F-A.md").read_text()
        record = self.root / Project(self.root).task(self.tid).path
        changes = {
            work / "request.json": None,
            work / "review-result.json": "{}",
            work / "incomplete.json": "{}",
            work / "review-plan.json": None,
            work / "start.json": None,
            self.root / "chimera.yml": yaml.safe_dump(policy),
            self.root / "knowledge/F-A.md": rule.replace("Current", "Different"),
            record: record.read_text().replace("status: accepted", "status: cancelled"),
            self.root / ".chimera/chimera_engine/__init__.py": "VERSION = '0'\n",
        }
        for path, text in changes.items():
            with self.subTest(path=path.name):
                old = path.read_bytes() if path.exists() else None
                path.unlink() if text is None else path.write_text(text)
                self.blocked(copy)
                self.prepare(ok=False)
                path.write_bytes(old) if old else path.unlink()
        self.assertEqual(self.guard("before", copy), [])

    def test_a_denied_plan_or_result_cannot_use_an_old_receipt(self):
        copy = self.prepare()
        for stage in ("plan", "result"):
            path = self.root / ".chimera/local/work" / self.tid / f"review-{stage}.json"
            old = path.read_text()
            with self.subTest(stage=stage):
                path.write_text(json.dumps(dict(json.loads(old), approved=False)))
                self.blocked(copy, "approval")
                path.write_text(old)

    def test_new_rules_stop_a_release_but_a_new_unrelated_check_does_not(self):
        copy = self.prepare()
        path = self.root / "chimera.yml"
        policy = yaml.safe_load(path.read_text())
        policy["checks"]["later"] = dict(command=["true"], covers=[OTHER], reusable=False)
        path.write_text(yaml.safe_dump(policy))
        self.assertEqual(self.guard("before", copy), [])
        path.write_text(yaml.safe_dump(dict(policy, always=["later"])))
        self.blocked(copy, "chimera.yml|checks changed")
        path.write_text(yaml.safe_dump(policy))
        self.record("R-NEW", type="rule", status="active", owner="lead", scope=["global"], enforcement="review")
        self.blocked(copy, "governing|approval")

    def test_ordinary_folders_are_untouched(self):
        from chimera_engine import candidate
        plain = Path(self.cli("scratch", "--release", "plain").strip().splitlines()[-1])
        for root in (self.root, plain):
            self.assertIsNone(candidate.open_root(root))
            self.assertFalse(candidate.registered(root))
        for phase in ("verify", "before", "after"):
            self.assertEqual(candidate.guard(Project(self.root), phase), [])

    def test_resume_returns_the_same_copy_only_for_the_same_request(self):
        copy = self.prepare()
        self.assertEqual(self.prepare(), copy)
        self.prepare(tid=self.accept("Deliver later guide", "Later.\n"), ok=False)
        marker = copy.parent / "owner.json"
        marker.write_text("{}")
        from chimera_engine import candidate
        with self.assertRaises(ChimeraError):
            candidate.open_root(copy)
        self.assertTrue(candidate.registered(copy))
        marker.unlink()
        with self.assertRaises(ChimeraError):
            candidate.open_root(copy)
        self.assertTrue(candidate.registered(copy))
        self.assertNotIn("Traceback", self.cli("--root", str(copy), "status", ok=False))

    def test_interrupted_preparation_leaves_no_release(self):
        from chimera_engine import candidate
        with mock.patch.object(candidate.work, "save", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                candidate.prepare(Project(self.root), "v1", self.tid)
        self.assertFalse((self.root / ".chimera/local/scratch/releases/v1").exists())
        self.prepare()

    # Evidence and cleanup

    def linked(self):
        """A project with an approved link and a copy whose release is recorded."""
        self.put("tests/real.txt", "x")
        (self.root / "tests/link.txt").symlink_to("real.txt")
        self.tid = self.accept("Deliver linked guide", "Linked.\n")
        return self.delivered()

    def test_a_refused_cleanup_leaves_links_intact(self):
        candidate, copy = self.linked()
        candidate.preserve(candidate.open_root(copy), RECEIPT)
        link = copy / "tests/link.txt"
        for problem in ("unknown", "late failure"):
            with self.subTest(problem=problem):
                if problem == "unknown":
                    (copy / ".env").write_text("mine")
                    with self.assertRaisesRegex(ChimeraError, "env"):
                        candidate.retire(Project(self.root), "v1")
                    (copy / ".env").unlink()
                else:
                    with mock.patch.object(candidate.Snapshot, "read", side_effect=ChimeraError("metadata")):
                        with self.assertRaisesRegex(ChimeraError, "metadata"):
                            candidate.retire(Project(self.root), "v1")
                self.assertEqual(link.readlink(), Path("real.txt"))
                self.assertEqual(self.guard("before", copy), [])
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())

    def test_cancelled_release_is_archived_without_a_receipt(self):
        from chimera_engine import candidate
        copy = self.at = self.prepare()
        tid = self.begin("Publish the approved guide")
        with self.assertRaisesRegex(ChimeraError, "cancel"):
            candidate.preserve(candidate.open_root(copy), None)
        self.call("move", tid, "cancelled")
        self.at = None
        observed = copy / ".chimera/local/work" / tid / "delivery-observed.json"
        observed.write_text("{}")
        with self.assertRaisesRegex(ChimeraError, "sent"):
            candidate.preserve(candidate.open_root(copy), None)
        observed.unlink()
        kept = candidate.preserve(candidate.open_root(copy), None)
        self.assertIsNone(json.loads((kept / "delivery.json").read_text())["receipt"])
        with self.assertRaises(ChimeraError):
            candidate.preserve(candidate.open_root(copy), RECEIPT)
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())
        self.assertIn("v1", self.prepare(ok=False))

    def test_finished_release_cannot_be_archived_as_cancelled(self):
        candidate, copy = self.delivered()
        with self.assertRaisesRegex(ChimeraError, "cancel"):
            candidate.preserve(candidate.open_root(copy), None)

    def test_open_copies_are_limited(self):
        from chimera_engine import candidate
        copy = self.prepare("v0")
        self.assertIn("v0", self.prepare("extra", ok=False))
        self.assertEqual(self.prepare("v0"), copy)
        self.cli("scratch", "--released", "v0")
        self.assertFalse(copy.exists())
        self.prepare("extra")

    def delivered(self):
        from chimera_engine import candidate
        copy = self.prepare()
        self.at = copy
        self.release = self.accept("Publish the approved guide")
        self.at = None
        return candidate, copy

    def test_evidence_outlives_the_copy(self):
        candidate, copy = self.delivered()
        # Large requests keep their starting file list here, and start.json only points to it.
        shared = copy / ".chimera/local/baselines/shared.json"
        shared.parent.mkdir()
        shared.write_text("{}")
        with self.assertRaisesRegex(ChimeraError, "preserve"):
            candidate.retire(Project(self.root), "v1")
        for bad in (dict(RECEIPT, token="never-log-this"), {}):
            with self.assertRaises(ChimeraError) as error:
                candidate.preserve(candidate.open_root(copy), bad)
            self.assertNotIn("never-log-this", str(error.exception))
        kept = candidate.preserve(candidate.open_root(copy), RECEIPT)
        self.assertEqual(kept, self.root / ".chimera/local/deliveries/v1")
        self.assertEqual(candidate.preserve(candidate.open_root(copy), RECEIPT), kept)
        with self.assertRaises(ChimeraError):
            candidate.preserve(candidate.open_root(copy), dict(RECEIPT, version="rev-2"))
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())
        self.assertEqual(json.loads((kept / "delivery.json").read_text())["receipt"], RECEIPT)
        self.assertTrue((kept / "work" / self.release / "finish.json").is_file())
        self.assertTrue((kept / "baselines/shared.json").is_file())
        candidate.retire(Project(self.root), "v1")
        self.assertIn("v1", self.prepare(ok=False))

    def test_unknown_or_late_content_is_kept(self):
        candidate, copy = self.delivered()
        candidate.preserve(candidate.open_root(copy), RECEIPT)
        late = copy / ".chimera/local/work" / self.release / "late.json"
        cache = copy / "deliverables/__pycache__/x.pyc"
        cache.parent.mkdir()
        cache.write_bytes(b"0")
        for path in (copy / "notes.md", late, copy / ".env", copy / ".venv", copy / ".chimera/local/keep.txt"):
            with self.subTest(path=path.name):
                path.write_text("{}")
                with self.assertRaises(ChimeraError):
                    candidate.retire(Project(self.root), "v1")
                self.assertTrue(path.exists())
                path.unlink()
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())

    def test_interrupted_cleanup_resumes_but_never_removes_new_files(self):
        candidate, copy = self.delivered()
        candidate.preserve(candidate.open_root(copy), RECEIPT)
        with mock.patch.object(candidate.storage, "discard", side_effect=OSError("stopped")):
            with self.assertRaises(OSError):
                candidate.retire(Project(self.root), "v1")
        (copy / OTHER).unlink()
        with self.assertRaises(ChimeraError):
            candidate.open_root(copy)
        (copy / "new.txt").write_text("mine")
        with self.assertRaises(ChimeraError):
            candidate.retire(Project(self.root), "v1")
        (copy / "new.txt").unlink()
        candidate.retire(Project(self.root), "v1")
        self.assertFalse(copy.parent.exists())

    def test_the_next_release_clears_a_finished_copy(self):
        candidate, copy = self.delivered()
        candidate.preserve(candidate.open_root(copy), RECEIPT)
        self.assertTrue(self.prepare("v2").is_dir())
        self.assertFalse(copy.parent.exists())


class IsolatedInGit(Isolated):
    """The copy sits in an ignored folder, so Git in the parent would otherwise report no files."""
    git = True

    def test_committed_originals_are_recovered_by_content(self):
        self.commit()
        self.put(GUIDE, "Later draft.\n")
        self.put(OTHER, "value = 9\n")
        copy = self.prepare()
        self.assertEqual((copy / GUIDE).read_text(), "New guide.\n")
        self.assertEqual((copy / OTHER).read_text(), "value = 1\n")


    def test_neighbour_created_during_the_task_and_edited_after_it(self):
        tid = self.begin("Deliver overlapping guide")
        self.task("T-B", "Change second", [1])
        self.change("knowledge/T-B.md", owns=[OTHER], depends_on=[])
        self.cli("plan", "feature", "T-B", "--review", stdin="Change second.")
        self.decide("plan", "T-B")
        self.cli("start", "T-B")
        self.put(GUIDE, "Overlapping.\n")
        self.cli("finish", tid, ok=False)
        self.decide("result", tid)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", tid))
        self.put(OTHER, "value = 5\n")
        self.put("tests/later.py", "v=1\n")
        copy = self.prepare(tid=tid)
        self.assertEqual((copy / OTHER).read_text(), "value = 1\n")
        self.assertEqual(Project(copy).task("T-B").status, "active")
        self.assertFalse((copy / "tests/later.py").exists())


def batch(names):
    # Each test creates its own installed project. Keep mocks isolated in child processes.
    run = subprocess.run([sys.executable, "-B", __file__, *names], text=True, capture_output=True)
    if run.returncode or f"Ran {len(names)} tests in " not in run.stderr or not run.stderr.rstrip().endswith("OK"):
        raise SystemExit(run.stderr or "incomplete isolation tests")
    return len(names)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        unittest.main()
    else:
        from concurrent.futures import ThreadPoolExecutor

        tests = [f"{cls.__name__}.{n}" for cls in (Isolated, IsolatedInGit)
                 for n in unittest.defaultTestLoader.getTestCaseNames(cls)]
        if len(tests) < 54 or len(set(tests)) != len(tests):
            raise SystemExit("missing or duplicate isolation tests")
        with ThreadPoolExecutor(4) as pool:
            total = sum(pool.map(batch, [tests[i::4] for i in range(4)]))
        print(f"{total} isolation tests passed")
