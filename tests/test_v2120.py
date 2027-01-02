"""Local verification scheduling, repeat output, baseline storage and isolation."""

import contextlib
import io
import json
import unittest
from unittest.mock import patch

import yaml
import test_v260
from chimera_engine import board_reads, cli, local_work as work, rolling
from chimera_engine.records import ChimeraError, Project, WorkTree


class Verification(unittest.TestCase):
    fixture = test_v260.Amendments
    setUp, put, change = fixture.setUp, fixture.put, fixture.change
    cli, record, task, plan = fixture.cli, fixture.record, fixture.task, fixture.plan
    focus, decide, inspect = fixture.focus, fixture.decide, fixture.inspect
    folder, amend, split = fixture.folder, fixture.amend, fixture.split
    software, criterion = fixture.software, fixture.criterion
    ids = ("T-A", "T-B")

    def setup_pair(
        self, *, reuse=False, parallel=True, workers=2, scripts=None, reads_status=False, operand=None, **settings
    ):
        self.software()
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        checks = cfg["checks"]
        for name in ("verify-a", "verify-b"):
            checks[name].update(parallel_safe=parallel, reusable=reuse)
        checks["together"].update(reusable=reuse)
        if reads_status:
            checks["verify-b"]["covers"].append("knowledge/T-A.md")
        if operand:
            checks["verify-b"]["command"].append(operand)
        for key, code in (scripts or {}).items():
            self.put(f"tests/{key}.py", "from pathlib import Path\nlocal=Path('.chimera/local')\n" + code)
        self.change("chimera.yml", checks=checks, independent_review="off", check_workers=workers, **settings)
        self.cli("plan", "product", *self.ids, "--integration", "together", stdin=self.request)
        self.cli("start", *self.ids)
        for key in "ab":
            self.put("src/" + key + ".py", "value=1")

    def report(self, tid):
        return json.loads((self.folder(tid) / "finish.json").read_bytes())

    def overlap(self):
        # Both processes have to signal before either one can exit. No timing threshold.
        result = {}
        for a, b in (("a", "b"), ("b", "a")):
            result["verify-" + a] = f"""import time
p=local/'seen-{a}'
with p.open('a') as f: f.write('x')
for _ in range(300):
    if (local/'seen-{b}').exists() and len((local/'seen-{b}').read_bytes()) >= len(p.read_bytes()):
        break
    time.sleep(.01)
else: raise AssertionError('no overlap')
(local/'done-{a}').touch()
"""
        result["together"] = "assert all((local/('done-'+x)).is_file() for x in 'ab')\n"
        return result

    def test_independent_tasks_overlap_then_integration_runs_once(self):
        self.setup_pair(scripts=self.overlap(), reuse=True)
        for n in (1, 2):
            if n == 2:
                self.put("src/b.py", "value=2")
            self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))
            for tid in self.ids:
                c = tid[-1].lower()
                self.assertEqual((self.root / f".chimera/local/seen-{c}").read_text(), "x" * n)
                checks = self.report(tid)["checks"]
                self.assertEqual(
                    checks["verify-" + c]["execution"]["reason"], "first_run" if n == 1 else "inputs_changed"
                )
                self.assertEqual(checks["always/together"]["state"], "passing")

    def test_preview_batches_tasks_but_keeps_per_command_reuse(self):
        self.setup_pair(scripts=self.overlap(), reuse=True)
        self.cli("check", *self.ids)
        self.assertFalse((self.folder("T-A") / "finish.json").exists())
        self.assertIn("0 run · 3 reused", self.cli("finish", *self.ids))
        for tid in self.ids:
            name = "verify-" + tid[-1].lower()
            self.assertEqual(self.report(tid)["checks"][name]["execution"]["reason"], "unchanged")
        self.put("src/b.py", "value=2")
        self.assertIn("3 run · 0 reused", self.cli("finish", *self.ids))

    def test_serial_order_with_one_worker(self):
        self.setup_pair(
            workers=1,
            scripts={
                "verify-a": "(local/'ordered').write_text('yes')",
                "verify-b": "assert (local/'ordered').read_text()=='yes'",
            },
        )
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))

    def test_preflight_holds_every_process(self):
        self.setup_pair(scripts={"verify-a": "(local/'called').touch()"})
        self.change("knowledge/T-B.md", outcome="Different outcome")
        self.cli("finish", *self.ids, ok=False)
        self.assertFalse((self.root / ".chimera/local/called").exists())

    def test_failed_member_stops_expensive_integration_and_can_recover(self):
        self.setup_pair(
            reuse=True,
            scripts={
                "verify-b": "assert Path('src/b.py').read_text()=='correct'",
                "together": "(local/'integration').touch()",
            },
        )
        for command in ["check", "finish"]:
            out = self.cli(command, *self.ids, ok=False)
            self.assertIn("verify-b", out)
            self.assertIn("integration", out.lower())
            self.assertFalse((self.root / ".chimera/local/integration").exists())
            self.assertFalse((self.folder("T-A") / "request.json").exists())
        self.assertEqual(self.report("T-B")["checks"]["verify-b"]["state"], "failing")
        self.put("src/b.py", "correct")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))
        self.assertTrue((self.root / ".chimera/local/integration").exists())

    def test_parallel_change_to_another_task_blocks_verification(self):
        self.setup_pair(reuse=True, scripts={"verify-b": "Path('src/a.py').write_text('changed')"})
        out = self.cli("finish", *self.ids, ok=False)
        self.assertIn("changed", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertFalse((self.folder("T-A") / "request.json").is_file())

    def test_repeated_output_groups_only_unchanged_results(self):
        self.setup_pair(reuse=True)
        before = self.cli("finish", *self.ids)
        after = self.cli("finish", *self.ids)
        self.assertIn("AC-1", before)
        self.assertIn("unchanged", after)
        self.assertIn("REQUEST VERIFIED", after)
        self.assertIn("0 run · 3 reused", after)
        self.assertEqual(after.count(".chimera/local/work/"), 1)
        for tid in self.ids:
            self.assertIn(tid + "/finish.json", after)
            self.assertIn("AC-1", self.report(tid)["checks"])
        self.put("src/b.py", "value=2")
        self.assertIn("AC-1", self.cli("finish", *self.ids))

    def test_repeat_verification_does_not_list_per_pattern_or_skip_content(self):
        self.split()
        self.put("deliverables/book.md", "Booking")
        self.put("deliverables/guide.md", "Find")
        self.cli("finish", *self.ids, ok=False)
        self.decide("result", who="Birch")
        self.cli("finish", *self.ids)
        listings, hashes = [], []
        real, original = WorkTree.files, work._hash_path

        def count(tree, dirs):
            listings.append(dirs)
            return real(tree, dirs)

        def hashed(root, name):
            hashes.append(name)
            return original(root, name)

        with (
            patch.object(WorkTree, "files", count),
            patch.object(work, "_hash_path", hashed),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(["--root", str(self.root), "finish", *self.ids]), 0)
        self.assertLessEqual(len(listings), 18, listings)
        self.assertGreaterEqual(hashes.count("deliverables/guide.md"), 3)
        self.assertIsNone(board_reads.active())
        self.put("deliverables/late.md", "[missing](other.md)")
        self.assertIn("broken link 'other.md'", self.cli("finish", *self.ids, ok=False))

    def test_added_checked_file_during_command_blocks_completion(self):
        self.software()
        checks = yaml.safe_load((self.root / "chimera.yml").read_text())["checks"]
        checks["docs"] = dict(builtin="links", files=["docs/*.md"])
        self.put("docs/one.md", "OK")
        self.put("tests/verify-a.py", "from pathlib import Path\nPath('docs/two.md').write_text('[a](gone)')\n")
        self.change("chimera.yml", checks=checks, always=["docs"])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "a=1")
        self.assertIn("gone", self.cli("finish", "T-A", ok=False))

    def large(self):
        for i in range(400):
            self.put(f"data/record-{i}.txt", str(i))
        self.split(start=False)

    def test_bulk_start_shares_unchanging_hashes_and_preserves_task_deltas(self):
        self.large()
        before = work.working_files(Project(self.root))
        self.cli("start", *self.ids)
        starts = [self.folder(tid) / "start.json" for tid in self.ids]
        a, b = map(work.load, starts)
        self.assertEqual(a["files"], before)
        self.assertEqual(b["files"]["knowledge/T-A.md"], work._hash_path(self.root, "knowledge/T-A.md"))
        self.assertEqual(b["files"]["knowledge/T-B.md"], before["knowledge/T-B.md"])
        self.assertNotEqual(a["files"], b["files"])
        self.assertLess(sum(p.stat().st_size for p in starts), len(json.dumps(before)))
        self.amend()
        for start, data in zip(starts, [a, b]):
            self.assertEqual(work.load(start)["files"], data["files"])
        self.assertLess(sum(p.stat().st_size for p in starts), len(json.dumps(before)))

    def test_corrupt_shared_inventory_fails_closed(self):
        self.large()
        self.cli("start", *self.ids)
        manifests = list((self.root / ".chimera/local/baselines").glob("*.json"))
        self.assertEqual(len(manifests), 1)
        manifest = manifests[0]
        self.put("deliverables/book.md", "Book.")
        self.put("deliverables/guide.md", "Guide.")
        raw = manifest.read_bytes()
        for bad in (b"{}", None, b"not JSON"):
            if bad is None:
                manifest.unlink()
            else:
                manifest.write_bytes(bad)
            out = self.cli("finish", *self.ids, ok=False)
            self.assertIn("baseline", out.lower())
            self.assertNotIn("REQUEST VERIFIED", out)
            manifest.write_bytes(raw)
        self.assertIn("review result", self.cli("finish", *self.ids, ok=False))

    def test_single_start_stays_self_contained(self):
        for i in range(300):
            self.put(f"data/{i}.txt", str(i))
        self.focus()
        self.cli("start", "T-A")
        self.assertIn("data/0.txt", json.loads((self.folder("T-A") / "start.json").read_text())["files"])
        self.assertFalse((self.root / ".chimera/local/baselines").exists())

    def test_separate_starts_in_one_plan_share_only_identical_inputs(self):
        self.large()
        self.cli("start", "T-A")
        self.cli("start", "T-B")
        a, b = [self.folder(t) / "start.json" for t in self.ids]
        self.assertIn("inventory", json.loads(a.read_bytes()))
        self.assertEqual(json.loads(a.read_bytes())["inventory"], json.loads(b.read_bytes())["inventory"])
        self.assertNotEqual(work.load(a)["files"]["knowledge/T-A.md"], work.load(b)["files"]["knowledge/T-A.md"])

    def test_between_starts_input_edit_keeps_two_distinct_baselines(self):
        self.large()
        self.cli("start", "T-A")
        self.put("data/record-5.txt", "new")
        self.cli("start", "T-B")
        a, b = [self.folder(t) / "start.json" for t in self.ids]
        self.assertNotEqual(work.load(a)["files"]["data/record-5.txt"], work.load(b)["files"]["data/record-5.txt"])
        self.assertEqual(len(list((self.root / ".chimera/local/baselines").glob("*.json"))), 2)

    def status_reader(self, **options):
        self.setup_pair(
            scripts={"verify-b": "assert 'status: active' in Path('knowledge/T-A.md').read_text()"}, **options
        )
        if options.get("reads_status") or options.get("operand"):
            out = self.cli("finish", *self.ids, ok=False)
            self.assertIn("finish T-A separately", out)
            self.assertFalse((self.folder("T-A") / "finish.json").exists())
        # Establish the accepted input in a previous invocation. A combined
        # run must never publish an early acceptance just to satisfy a reader.
        self.cli("finish", "T-A")
        out = self.cli("finish", *self.ids, ok=False)
        self.assertIn("verify-b: failing", out)
        self.assertFalse((self.folder("T-A") / "request.json").exists())

    def test_fresh_commands_do_not_move_across_task_writes(self):
        self.status_reader(reuse=False)

    def test_untrackable_inputs_prevent_cross_task_execution(self):
        self.status_reader(reuse=True, reads_status=True)

    def test_task_input_in_option_is_not_reusable_or_parallel_across_tasks(self):
        self.status_reader(reuse=True, operand="--record=knowledge/T-A.md")

    def test_relative_task_input_keeps_the_original_order(self):
        self.setup_pair(
            reuse=True,
            operand="./knowledge/T-A.md",
            scripts={"verify-b": "assert 'status: accepted' in Path('knowledge/T-A.md').read_text()"},
        )
        self.assertIn("finish T-A separately", self.cli("finish", *self.ids, ok=False))
        self.cli("finish", "T-A")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))
        self.assertEqual(self.report("T-B")["checks"]["verify-b"]["execution"]["reason"], "unknown_inputs")

    def test_fresh_check_sees_real_status_before_and_after_the_joint_result(self):
        self.setup_pair(reuse=False, scripts={
            "verify-b": "state=Path('knowledge/T-A.md').read_text()\n"
                        "with (local/'seen').open('a') as f: f.write('active' if 'status: active' in state else 'accepted')"})
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", *self.ids))
        self.assertEqual((self.root/".chimera/local/seen").read_text(), "activeaccepted")

    def test_builtin_cannot_approve_a_peer_record_it_will_change(self):
        self.software()
        checks = yaml.safe_load((self.root / "chimera.yml").read_text())["checks"]
        for key, pattern in (("named", "knowledge/T-A.md"), ("pattern", "knowledge/T-?.md")):
            checks[key] = dict(builtin="phrases", files=[pattern], require=["status: active"])
        self.change("knowledge/T-B.md", acceptance=[
            self.criterion("B"), self.criterion("B", id="AC-2", check="named"),
            self.criterion("B", id="AC-3", check="pattern")])
        self.change("chimera.yml", checks=checks, independent_review="off")
        self.cli("plan", "product", *self.ids, "--integration", "together", stdin=self.request)
        self.cli("start", *self.ids)
        for key in "ab":
            self.put("src/" + key + ".py", "value=1")
        out = self.cli("finish", *self.ids, ok=False)
        for key in ("named", "pattern"):
            self.assertIn(key + " names a changing task input", out)
        for path in ("request.json", "finish.json"):
            self.assertFalse((self.folder("T-A") / path).exists())

    def test_shared_builtin_reading_active_members_stops_every_launch(self):
        for role in ("always", "integration"):
            with self.subTest(role=role):
                g = Verification()
                self.addCleanup(g.doCleanups)
                g.setUp()
                g.software()
                checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
                g.put("tests/verify-a.py", "from pathlib import Path\nPath('.chimera/local/started').touch()")
                checks["active-records"] = dict(builtin="phrases", files=["knowledge/T-?.md"], require=["status: active"])
                g.change("chimera.yml", checks=checks, independent_review="off",
                         always=["active-records"] if role == "always" else [])
                if role == "integration":
                    # Document work can use a built-in as the combined check.
                    g.change("chimera.yml", coverage={"code_requires_command_check": False})
                joint = "active-records" if role == "integration" else "together"
                g.cli("plan", "product", *g.ids, "--integration", joint, stdin=g.request)
                g.cli("start", *g.ids)
                for key in "ab":
                    g.put("src/" + key + ".py", "value=1")
                out = g.cli("finish", *g.ids, ok=False)
                self.assertIn("active-records names a changing task input", out)
                self.assertFalse((g.root / ".chimera/local/started").exists())
                self.assertFalse((g.folder("T-A") / "request.json").exists())

    def test_replaced_report_cannot_complete_request(self):
        self.setup_pair(parallel=False, scripts={"verify-b": "(local/'work/T-A/finish.json').write_text('{}')"})
        out = self.cli("finish", *self.ids, ok=False)
        self.assertIn("finish.json", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertFalse((self.folder("T-A") / "request.json").exists())

    def test_missing_earlier_report_blocks_repeat_success(self):
        self.setup_pair(
            parallel=False,
            scripts={"verify-b": "if (local/'go').exists(): (local/'work/T-A/finish.json').unlink()"},
        )
        self.cli("finish", *self.ids)
        (self.root / ".chimera/local/go").touch()
        out = self.cli("finish", *self.ids, ok=False)
        self.assertNotIn("Evidence unchanged", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))

    def test_changed_plan_during_final_check_cannot_authorize_delivery(self):
        self.setup_pair(parallel=False, scripts={"verify-b": "(local/'work/T-A/plan.json').unlink()"})
        self.cli("finish", *self.ids, ok=False)
        self.assertFalse((self.folder("T-A") / "request.json").exists())

    def test_last_command_cannot_remove_the_inventory_before_acceptance(self):
        for i in range(300):
            self.put(f"data/{i}.txt", str(i))
        self.setup_pair(scripts={"verify-b": "next((local/'baselines').glob('*.json')).unlink()"}, parallel=False)
        out = self.cli("finish", *self.ids, ok=False)
        self.assertIn("baseline", out.lower())
        self.assertFalse((self.folder("T-A") / "request.json").exists())
        self.assertNotIn("status: accepted", (self.root / "knowledge/T-B.md").read_text())

    def test_late_command_cannot_change_an_earlier_start_before_verdict(self):
        self.setup_pair(scripts={"verify-b": "(local/'work/T-A/start.json').unlink()"}, parallel=False)
        self.cli("finish", *self.ids, ok=False)
        self.assertFalse((self.folder("T-A") / "request.json").exists())

    def test_isolation_fallback_copies_bytes_and_mode_without_linking(self):
        self.root = self.root.resolve()
        self.put("demo/run", "first")
        src = self.root / "demo/run"
        src.chmod(0o755)
        dest = self.root / "copy"
        with patch.object(rolling, "_clone", return_value=False) as clone:
            rolling.copy_inputs(self.root, ["demo/run"], dest)
            self.assertTrue(clone.called)
        dst = dest / "demo/run"
        self.assertNotEqual(src.stat().st_ino, dst.stat().st_ino)
        self.assertEqual(src.stat().st_mode, dst.stat().st_mode)
        self.assertEqual(dst.read_text(), "first")
        dst.write_text("changed")
        self.assertEqual(src.read_text(), "first")

    def test_clone_isolation_restore_and_link_refusal(self):
        self.root = self.root.resolve()
        self.put("data/file", "first")
        dest = self.root / "copy"
        src = self.root / "data/file"
        dst = dest / "data/file"
        with patch.object(rolling, "_clone", wraps=rolling._clone) as clone:
            rolling.copy_inputs(self.root, ["data/file"], dest)
            self.assertTrue(clone.called)
        dst.write_text("other")
        self.assertEqual(src.read_text(), "first")
        rolling.copy_inputs(self.root, ["data/file"], dest)
        self.assertEqual(dst.read_text(), "first")
        (self.root / "linked").symlink_to(src)
        with self.assertRaises(ChimeraError):
            rolling.copy_inputs(self.root, ["linked"], dest)
