"""Public 2.8 regressions. All named review identities here are test fixtures."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stderr
from io import StringIO

import yaml
import test_v181
from chimera_engine import cli, rolling


class Preparation(unittest.TestCase):
    fixture = test_v181.LeanExecution
    setUp = fixture.setUp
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

    def folder(self, tid):
        return self.root / ".chimera/local/work" / tid

    def prepare(self, *ids, ok=True):
        p = subprocess.run([sys.executable, "-B", self.tool, "wave", "--prepare", *ids], cwd=self.root,
                           capture_output=True, text=True, timeout=30)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        if not ok:
            self.assertFalse(p.stdout.strip())
            return p.stderr
        return json.loads(p.stdout)

    def untouched(self):
        for tid in ("T-A", "T-B"):
            self.assertFalse((self.folder(tid) / "start.json").exists())
            self.assertFalse((self.folder(tid) / "wave.json").exists())
            self.assertFalse((self.folder(tid) / "engineer").exists())

    def test_exact_assignments_preserve_contract_and_review(self):
        self.independent()
        self.record("RULE-X", type="rule", status="active", authority="Owner",
                    source="Policy", paths=["deliverables/**"])
        self.change("knowledge/T-B.md", out_of_scope=["Do not change sign-in."])
        self.plan()
        self.assertIn("review plan", self.prepare("T-A", "T-B", ok=False))
        self.untouched()
        self.decide("plan")
        result = self.prepare("T-B", "T-A")
        self.assertEqual(list(result), ["T-B", "T-A"])
        plain = json.loads(self.cli("wave", "T-B", "T-A"))
        for tid, data in result.items():
            brief = data.pop("brief")
            self.assertEqual(data, plain[tid])
            self.assertEqual(data["name"], "Engineer " + tid)
            self.assertIn("### RULE-X", brief)
            self.assertIn(data["root"], brief)
            self.assertIn("Active wave siblings:", brief)
            self.assertIn("status: active", brief)
            self.assertIn("No commits", brief)
            self.assertIn(brief, self.cli("brief", tid, "--role", "engineer"))
            path = Path(data["root"]) / data["owns"][0]
            path.parent.mkdir(exist_ok=True)
            path.write_text("Done.")
        self.assertIn("Do not change sign-in.", self.cli("brief", "T-B", "--role", "engineer"))
        self.assertIn("active", self.prepare("T-A", ok=False))
        for tid in result:
            self.cli("collect", tid)
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.decide("result", who="Birch")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_partial_readiness_never_starts_an_eligible_subset(self):
        self.plan()
        self.decide("plan")
        self.assertIn("Blocked:", self.cli("ready", "T-A", "T-B"))
        self.assertIn("dependency", self.prepare("T-A", "T-B", ok=False))
        self.untouched()
        first = self.prepare("T-A")
        self.assertEqual(list(first), ["T-A"])
        self.assertFalse((self.folder("T-B") / "start.json").exists())

    def test_duplicate_unplanned_and_mixed_requests(self):
        self.assertIn("plan", self.prepare("T-A", ok=False))
        self.independent()
        self.task("T-B", "Book", [1])
        self.change("knowledge/T-B.md", owns=["deliverables/b.md"])
        self.focus()
        self.cli("plan", "feature", "T-B", stdin="Book.")
        self.assertIn("duplicate", self.prepare("T-A", "T-A", ok=False))
        self.assertIn("one plan", self.prepare("T-A", "T-B", ok=False))
        self.untouched()

    def test_external_active_ownership_conflict_does_not_start(self):
        self.independent()
        self.record("F-C", type="feature", status="active")
        self.task("T-C", "External work", [1])
        self.change("knowledge/T-C.md", status="active", owns=["deliverables/b.md"])
        self.plan()
        self.decide("plan")
        self.assertIn("overlap", self.prepare("T-A", "T-B", ok=False))
        self.untouched()

    def test_untracked_worker_preserved_before_any_start(self):
        self.independent()
        self.plan()
        self.decide("plan")
        other = self.folder("T-B") / "engineer" / "draft"
        self.put(other, "Owner edit")
        self.assertIn("preserv", self.prepare("T-A", "T-B", ok=False))
        self.assertEqual(other.read_text(), "Owner edit")
        self.assertFalse((self.folder("T-A") / "start.json").exists())
        self.assertFalse((self.folder("T-B") / "start.json").exists())

    def test_stale_contract_fails_before_any_start(self):
        self.independent()
        self.plan()
        self.decide("plan")
        self.change("knowledge/T-B.md", outcome="Different")
        self.assertIn("stale plan", self.prepare("T-A", "T-B", ok=False))
        self.untouched()

    def test_context_limit_fails_before_any_start(self):
        self.independent()
        self.change("knowledge/F-B.md", summary="Important exception. " * 120)
        self.change("chimera.yml", context={"max_chars": 1600})
        self.cli("plan", "product", "T-A", "T-B", "--integration", "links-resolve",
                 "--max-chars", "9000", stdin=self.request)
        self.decide("plan")
        self.assertIn("OVERFLOW", self.prepare("T-A", "T-B", ok=False))
        self.untouched()

    def test_interrupted_copy_never_publishes_partial_assignments(self):
        self.independent()
        self.plan()
        self.decide("plan")
        real = rolling.copy_inputs
        calls = []

        def interrupt(*args):
            calls.append(1)
            real(*args)
            if len(calls) == 2:
                raise OSError("disk full")

        self.assertIn("--prepare", self.cli("wave", "--help"))
        with patch.object(rolling, "copy_inputs", side_effect=interrupt), patch("sys.stdout") as stdout, \
                redirect_stderr(StringIO()):
            self.assertNotEqual(cli.main(["--root", str(self.root), "wave", "--prepare", "T-A", "T-B"]), 0)
            stdout.write.assert_not_called()
        self.assertFalse((self.folder("T-B") / "engineer").exists())
        self.assertFalse((self.folder("T-B") / "wave.json").exists())
        # Starts survive. Plain wave can recover without erasing any existing copy.
        a = self.folder("T-A") / "engineer/draft"
        self.put(a, "Keep")
        self.assertEqual(set(json.loads(self.cli("wave", "T-A", "T-B"))), {"T-A", "T-B"})
        self.assertEqual(a.read_text(), "Keep")

    def test_changed_during_copy_does_not_dispatch(self):
        self.focus()
        real = rolling.copy_inputs

        def edit(*args):
            real(*args)
            self.put("new-input.md", "Edited during dispatch")

        with patch.object(rolling, "copy_inputs", side_effect=edit), patch("sys.stdout") as stdout, \
                redirect_stderr(StringIO()):
            self.assertNotEqual(cli.main(["--root", str(self.root), "wave", "--prepare", "T-A"]), 0)
            stdout.write.assert_not_called()
        self.assertEqual((self.root / "new-input.md").read_text(), "Edited during dispatch")

    def test_prepared_dispatch_leaves_a_late_dependency_for_the_next_wave(self):
        self.independent()
        self.record("F-C", type="feature", status="active")
        self.task("T-C", "Complete the guide", [3], depends_on=["T-A"])
        self.change("knowledge/T-C.md", owns=["deliverables/final.md"])
        self.cli("plan", "product", "T-A", "T-B", "T-C", "--integration", "links-resolve",
                 stdin=self.request + "\nComplete it.")
        self.decide("plan")
        first = self.prepare("T-A", "T-B")
        self.put(Path(first["T-A"]["root"]) / "deliverables/guide.md", "Ready.")
        self.cli("collect", "T-A")
        last = self.prepare("T-C")
        self.assertIn("T-B", last["T-C"]["brief"])
        self.assertEqual((Path(last["T-C"]["root"]) / "deliverables/guide.md").read_text(), "Ready.")

    def test_github_rejects_local_preparation(self):
        self.change("chimera.yml", workflow="github")
        self.assertIn("local", self.prepare("T-A", ok=False))
        self.untouched()


# One log per command, always outside the project. Rendezvous, not elapsed time,
# establishes overlap on both the staged and the installed copy.
PROBE = """
from pathlib import Path
import sys,time
base, label, peer, action = sys.argv[1:]
base = Path(base)
stage = base / ('pre' if Path.cwd().name == 'combined' else 'post')
stage.mkdir(exist_ok=True)
def stamp(name):
    with (stage / name).open('a') as f:
        print(time.monotonic_ns(),file=f)
stamp(label)
if peer != "-":
    until = time.monotonic()+3
    while not (stage / peer).exists():
        if time.monotonic()>until: raise SystemExit(2)
        time.sleep(.01)
if action.startswith('edit:'):
    Path(action[5:]).write_text('Concurrent edit')
if action == 'timeout':
    time.sleep(6)
stamp(label+'.done')
if action in ('fail',stage.name) or (action=='retry' and len((stage/label).read_text().splitlines())==1):
    raise SystemExit(1)
"""


class Collection(unittest.TestCase):
    fixture = test_v181.LeanExecution
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    focus = fixture.focus
    change = fixture.change
    record = fixture.record
    task = fixture.task

    def begin(self, steps, workers=4, own_check=False):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name)
        config = yaml.safe_load((self.root / "chimera.yml").read_text())
        checks = config["checks"]
        for key, safe, peer, action in steps:
            if key in checks:
                continue
            checks[key] = dict(command=[sys.executable, "-B", "-c", PROBE, str(self.log), key, peer or "-", action or "pass"],
                               parallel_safe=safe, reusable=False, covers=["deliverables/guide.md"],
                               timeout=0.25 if action == "timeout" else 10,
                               retries=1 if action == "retry" else 0)
        self.change("chimera.yml", checks=checks, always=[key for key, *_ in steps], check_workers=workers)
        if own_check:
            self.change("knowledge/T-A.md", acceptance=[dict(id="AC-1", method="automated", check="owned",
                          source=["F-A"], expect="Find it", lines=[1])])
        self.focus()
        self.cli("start", "T-A")
        self.output = self.root / "deliverables/guide.md"
        self.worker = Path(json.loads(self.cli("wave", "T-A"))["T-A"]["root"]) / "deliverables/guide.md"
        self.put(self.worker, "A working guide")
        self.evidence = self.root / ".chimera/local/work/T-A/finish.json"

    def test_explicit_groups_overlap_and_a_cached_barrier_still_separates_them(self):
        self.begin([("a", True, "b", ""), ("b", True, "a", ""), ("owned", False, "", ""),
                    ("c", True, "d", ""), ("d", True, "c", "")], own_check=True)
        self.assertIn("REQUEST VERIFIED", self.cli("collect", "T-A"))
        report = json.loads(self.evidence.read_text())
        for phase in ("pre", "post"):
            def stamp(name):
                return int((self.log / phase / name).read_text())
            self.assertLess(max(stamp("a.done"), stamp("b.done")), min(stamp("c"), stamp("d")))
            self.assertLess(stamp("owned.done"), min(stamp("a"), stamp("b")))
        for key in ("owned", "a", "b", "c", "d"):
            self.assertEqual(report["checks"]["always/" + key]["state"], "passing")

    def test_serial_fallback_preserves_order(self):
        self.begin([("a", True, "", ""), ("b", True, "", ""), ("c", False, "", "")], workers=1)
        self.cli("collect", "T-A")
        for stage in ("pre", "post"):
            base = self.log / stage
            for x, y in (("a", "b"), ("b", "c")):
                self.assertLess(int((base / (x + ".done")).read_text()), int((base / y).read_text()))

    def test_parallel_failure_never_crosses_barrier_or_copies(self):
        self.begin([("a", True, "b", "pre"), ("b", True, "a", ""), ("stop", False, "", ""),
                    ("later", True, "", "")])
        self.assertIn("combined inputs failed a", self.cli("collect", "T-A", ok=False))
        self.assertTrue((self.log / "pre/b.done").exists())
        self.assertFalse((self.log / "pre/stop").exists())
        self.assertFalse((self.log / "pre/later").exists())
        self.assertFalse(self.output.exists())
        self.assertFalse(self.evidence.exists())
        self.assertEqual(self.worker.read_text(), "A working guide")

    def test_repeated_always_entries_still_execute_in_the_staging_copy(self):
        self.begin([("repeat", False, "", ""), ("repeat", False, "", "")])
        self.cli("collect", "T-A")
        self.assertEqual(len((self.log / "pre/repeat").read_text().splitlines()), 2)
        self.assertEqual(len((self.log / "post/repeat").read_text().splitlines()), 1)

    def test_recovered_failure_is_not_a_pass(self):
        self.begin([("unstable", True, "", "retry"), ("peer", True, "", ""), ("later", False, "", "")])
        self.assertIn("unstable", self.cli("collect", "T-A", ok=False))
        self.assertEqual(len((self.log / "pre/unstable").read_text().splitlines()), 2)
        self.assertFalse((self.log / "pre/later").exists())
        self.assertFalse(self.output.exists())

    def test_timeout_preserves_worker_and_destination(self):
        self.begin([("slow", True, "", "timeout"), ("peer", True, "", "")])
        self.assertIn("slow", self.cli("collect", "T-A", ok=False))
        self.assertTrue(self.worker.exists())
        self.assertFalse(self.output.exists())

    def test_changed_worker_blocks_after_overlap(self):
        target = self.root / ".chimera/local/work/T-A/engineer/deliverables/guide.md"
        self.begin([("edit", True, "b", "edit:" + str(target)), ("b", True, "edit", "")])
        self.assertIn("inputs changed", self.cli("collect", "T-A", ok=False))
        self.assertEqual(self.worker.read_text(), "Concurrent edit")
        self.assertFalse(self.output.exists())

    def test_changed_destination_blocks_after_overlap(self):
        target = self.root / "other.md"
        self.begin([("edit", True, "b", "edit:" + str(target)), ("b", True, "edit", "")])
        self.assertIn("inputs changed", self.cli("collect", "T-A", ok=False))
        self.assertEqual(target.read_text(), "Concurrent edit")
        self.assertFalse(self.output.exists())

    def test_post_copy_checks_cannot_reuse_staged_success(self):
        self.begin([("a", True, "b", "post"), ("b", True, "a", "")])
        self.assertIn("failing", self.cli("collect", "T-A", ok=False))
        self.assertTrue(self.output.is_file())
        self.assertEqual(json.loads(self.evidence.read_text())["result"], "failed")
        self.assertFalse(self.evidence.with_name("request.json").exists())
