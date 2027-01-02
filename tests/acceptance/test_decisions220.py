"""Interrupted runs against parallel checks, partial scope and review decisions. No deployment."""
import json
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_order225  # noqa: E402  Import the modules, so their tests are not discovered twice.
import test_refresh220  # noqa: E402

WITNESS = "from pathlib import Path\nassert 'value' in Path('src/a.py').read_text()"


@unittest.skipUnless(test_refresh220.os.name == "posix", "uses process signals")
class InterruptedDecisions(unittest.TestCase):
    fixture = test_refresh220.InterruptedRefresh
    setUp, clean, stop, check = fixture.setUp, fixture.clean, fixture.stop, fixture.check
    n, flag, approve = fixture.n, fixture.flag, fixture.approve

    def request(self, checks, tasks="A", *, review=True, plan=True):
        """The first checks are task criteria in order. The rest are project checks, `whole` is integration."""
        g = self.g
        g.software()
        specs = {name: self.check(name, False, **spec) for name, spec in checks.items()}
        names = list(specs)
        g.change("chimera.yml", checks=specs, always=[k for k in names[len(tasks):] if k != "whole"])
        for key, name in zip(tasks, names):
            g.change(f"knowledge/T-{key}.md", delivery={"ref": "sample"}, acceptance=[
                g.criterion(key, check=name, **({} if plan else {"lines": [1]}))])
        self.ids = ["T-" + k for k in tasks]
        if plan:
            g.cli("plan", "feature", *self.ids, *(["--integration", "whole"] if "whole" in specs else []),
                  *(["--review"] if review else []), stdin="Count entries.\nSort entries."[:14 if tasks == "A" else None])
            if review:
                g.decide("plan")
            self.build(*self.ids)

    def build(self, *ids):
        for tid in ids:
            self.g.cli("start", tid)
        for tid in ids:
            self.g.put(f"src/{tid[-1].lower()}.py", "value=1")

    def finish(self, *args, ok=True):
        out = self.g.cli("finish", *(args or self.ids), ok=ok)
        self.assertNotIn("Traceback", out)
        return out

    def complete(self):
        self.finish(ok=False)
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.finish())

    def kill(self, name, *args, after=None):
        """Kill the engine once `name` hangs and, optionally, once a parallel check has exited."""
        self.flag(name + ".hang")
        pid, launched = self.side / (name + ".pid"), self.n(after) if after else 0
        p = subprocess.Popen([sys.executable, str(self.g.tool), "finish", *(args or self.ids)], cwd=self.g.root,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        end = time.monotonic() + 30
        while not pid.exists() or (after and self.n(after) == launched):
            if p.poll() is not None or time.monotonic() > end:
                p.kill()
                self.fail("check never started: " + p.communicate()[0])
            time.sleep(.02)
        time.sleep(1 if after else 0)  # The engine must have seen the exit.
        p.send_signal(signal.SIGKILL)
        p.communicate(timeout=30)
        self.stop(pid)
        self.flag(name + ".hang", False)

    def refused(self, *ids):
        for tid in ids or self.ids:
            self.assertNotIn("Traceback", self.g.cli("move", tid, "delivered", ok=False))

    def deliver(self):
        for tid in self.ids:
            self.g.cli("move", tid, "delivered")

    # A failure inside a parallel group

    def test_parallel_failure_survives_a_kill_of_its_group(self):
        both = dict(parallel_safe=True)
        self.request({"unit": {}, "early": both, "slow": both})
        self.complete()
        self.flag("early.fail")
        self.kill("slow", after="early")
        self.flag("early.fail", False)
        self.refused()
        self.assertIn("review result", self.finish(ok=False), "the parallel failure was forgotten")
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.finish())

    # Part of a request

    def test_killed_subset_suspends_the_whole_request_without_a_new_review(self):
        self.request({"a": {}, "b": {}, "whole": {}}, "AB")
        self.complete()
        self.kill("a", "T-A")
        self.refused()
        self.assertIn("REQUEST VERIFIED", self.finish())
        self.deliver()

    def test_clean_sibling_run_cannot_clear_another_tasks_crash(self):
        self.request({"a": {}, "b": {}, "log": {}, "whole": {}}, "AB")
        self.complete()
        self.flag("b.fail")
        self.kill("log", "T-B")
        self.flag("b.fail", False)
        self.finish("T-A")
        self.refused()
        self.assertIn("review result", self.finish(ok=False), "the sibling's failure was forgotten")
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.finish())
        self.deliver()

    def test_clean_subset_needs_no_new_review(self):
        self.request({"a": {}, "b": {}, "whole": {}}, "AB")
        self.complete()
        self.finish("T-A")
        self.assertIn("REQUEST VERIFIED", self.finish())
        self.deliver()

    def test_interrupted_prerequisite_can_be_recaptured_before_the_consumer_starts(self):
        self.request({"a": {}, "b": {}, "whole": {}}, "AB", plan=False)
        self.g.change("knowledge/T-B.md", depends_on=["T-A"], acceptance=[self.g.criterion("B", check="b")])
        self.g.cli("plan", "product", *self.ids, "--review", "--integration", "whole",
                   stdin="Count entries.\nSort entries.")
        self.g.decide("plan")
        self.build("T-A")
        self.finish("T-A")
        self.kill("a", "T-A")
        for args in [("status", "--handoff"), ("check", "T-A")]:
            hint = self.g.cli(*args, ok=args[0] == "status")
            self.assertIn("finish T-A", hint)
            self.assertNotIn("finish T-A T-B", hint)
            self.assertNotIn("ready T-A T-B", hint)
        self.g.cli("start", "T-B", ok=False)
        before = self.n("a")
        self.assertIn("fresh", self.finish("T-A").lower())
        self.assertEqual(self.n("a"), before + 1)
        self.build("T-B")
        self.refused()
        self.complete()
        self.deliver()

    def test_deferred_integration_does_not_forget_a_failed_check(self):
        self.request({"a": {}, "b": {}, "whole": {}}, "AB")
        self.complete()
        # The joint check runs last, so fail it there and then lose the next run as well.
        self.flag("whole.fail")
        self.finish(ok=False)
        self.flag("whole.fail", False)
        launches = self.n("whole")
        self.kill("b")
        self.flag("a.fail")
        self.finish(ok=False)
        self.assertEqual(self.n("whole"), launches, "the joint check started although a task check fails")
        self.flag("a.fail", False)
        self.assertIn("review result", self.finish(ok=False))
        self.refused()
        self.assertIn("always/whole", json.loads(self.g.report.read_text())["unstable"])

    def test_another_request_keeps_its_claim(self):
        self.request({"a": {}, "b": {}}, "AB", plan=False)
        for tid in self.ids:
            self.g.cli("plan", "feature", tid, stdin="Count entries.")
            self.build(tid)
            self.assertIn("REQUEST VERIFIED", self.finish(tid))
        self.kill("a", "T-A")
        self.g.cli("move", "T-B", "delivered")
        self.refused("T-A")

    # Before and after a result decision

    def test_kill_after_approval_before_the_receipt_keeps_the_approval(self):
        self.request({"unit": {}})
        self.finish(ok=False)
        self.approve("Bob")
        self.kill("unit")
        self.refused()
        self.assertIn("REQUEST VERIFIED", self.finish())
        self.assertEqual(self.n("unit"), 3)

    def pending(self):
        """An undecided result whose repeat run was killed. Return the packet read before the kill."""
        self.request({"unit": {}, "slow": {}})
        self.finish(ok=False)
        packet = self.g.inspect("result")
        self.g.cli("witness", "T-A", "--by", "Bob", "--revision", packet["revision"], stdin=WITNESS)
        return packet

    def test_pending_review_is_not_a_dead_end(self):
        self.pending()
        self.kill("slow", "T-A", "--reassess", "Doubt")
        before = self.n("unit")
        self.assertIn("review result", self.finish(ok=False))
        self.assertEqual(self.n("unit"), before + 1, "a pending review hid the interrupted run")
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.finish())

    def test_stale_approval_cannot_cover_a_failure_the_reviewer_never_saw(self):
        packet = self.pending()
        self.flag("unit.fail")
        self.kill("slow", "T-A", "--reassess", "Doubt")
        self.flag("unit.fail", False)
        notes = {k: f"Read {k} before the crash." for k in packet["required"]}
        subprocess.run([sys.executable, str(self.g.tool), "review", "result", "T-A", "--by", "Bob", "--revision",
                        packet["revision"], "--approve"], cwd=self.g.root, input=json.dumps(notes), text=True,
                       capture_output=True)  # Refusing now or ignoring it later are both safe.
        self.assertIn("review result", self.finish(ok=False), "a stale approval completed the request")
        self.refused()

    def test_rejection_survives_an_interrupted_run(self):
        self.request({"unit": {}})
        self.finish(ok=False)
        self.g.decide("result", who="Bob", approve=False)
        self.kill("unit", "T-A", "--reassess", "Doubt")
        self.assertIn("rejected", self.finish(ok=False))
        self.refused()


class BeforeIntegration(unittest.TestCase):
    """Problems found after the last task's own check passes must also stop the joint check."""
    fixture = test_order225.Order
    setUp, request, flag, finish = fixture.setUp, fixture.request, fixture.flag, fixture.finish
    launched, unclaimed, statuses = fixture.launched, fixture.unclaimed, fixture.statuses

    def check(self, name, **spec):
        spec = self.fixture.check(self, name, **spec)
        path = self.g.root / f"tests/{name}.py"
        path.write_text(path.read_text() + (
            "if (side / 'drift').exists(): Path('src/a.py').write_text('value=9')\n"
            "assert 'broken' not in Path('src/c.py').read_text()\n" if name == "own-c" else "")
            + f"if not (side / '{name}.blind').exists() and 'value=0' in Path('src/{name[-1]}.py').read_text():\n"
              "    print('CHIMERA_REGRESSION AC-1'); raise SystemExit(1)\n" * (name in test_order225.OWN))
        return dict(spec, covers=["src/**", "tests/own-c.py"] if name == "own-c" else spec["covers"])

    def stopped(self, reason):
        out, ran = self.finish(ok=False)
        self.assertIn("own-c", ran)
        self.assertNotIn("whole", ran, "the joint check started")
        self.assertIn(reason, out)
        self.assertEqual(self.statuses(), ["active"] * 3)
        self.unclaimed(out)

    def route(self, name, proves):
        cli, criterion = self.g.cli, self.g.criterion
        self.g.cli = lambda *a, **k: cli(*(("plan", name, *a[2:]) if a[0] == "plan" else a), **k)
        self.g.criterion = lambda *a, **k: criterion(*a, **dict(k, proves=proves))

    def test_failed_restoration_stops_the_joint_check(self):
        self.route("bug", ["reproduction", "cause", "regression"])
        for key in "abc":
            self.g.put(f"src/{key}.py", "value=0")
        self.request()
        self.flag("own-c.blind")
        self.stopped("restoring src/c.py did not fail a covering check")
        self.flag("own-c.blind", False)
        out, ran = self.finish()
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual((ran.count("whole"), ran[-1]), (1, "whole"))
        # Its own run, one clean copy and one restored defect. The trial must not be repeated.
        self.assertEqual([ran.count(name) for name in test_order225.OWN], [3, 3, 3])

    def test_joint_required_project_wide_cannot_accept_passing_siblings(self):
        self.request(always=("lint", "whole"))
        self.flag("own-c.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual(ran.count("whole"), 1)
        self.assertEqual(ran[-1], "whole")
        self.assertEqual(self.statuses(), ["active"] * 3)
        self.assertNotIn("whole deferred", out)
        self.unclaimed(out)

    def test_keep_dependent_failure_when_unrelated_task_fails(self):
        self.fixture.dependent(self)
        self.flag("own-b.fail")
        self.flag("own-c.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual(ran.count("own-c"), 1)
        self.assertIn("own-c: failing", out)
        self.assertEqual(self.fixture.report(self, "T-C")["checks"]["own-c"]["state"], "failing")
        self.assertNotIn("whole", ran)
        self.unclaimed(out)

    def test_changed_files_stop_the_joint_check(self):
        self.request()
        self.flag("drift")
        self.stopped("working files changed during verification")

    def test_failed_original_test_stops_the_joint_check(self):
        g = self.g
        self.route("refactor", ["equivalence"])
        record = g.record
        g.record = lambda i, **k: record(i, **dict(k, owns=["src/c.py", "tests/own-c.py"]) if i == "T-C" else k)
        self.request()
        g.put("src/c.py", "value=1 # broken")
        path = g.root / "tests/own-c.py"
        path.write_text(path.read_text().replace("assert 'broken' not in", "assert 'value' in"))
        self.stopped("original refactor tests must pass")


def integrity():
    """Restoring any supporting module must break the interrupted-refresh contract."""
    from chimera_engine import cli, review, reuse, verify
    import inspect

    if not (hasattr(reuse, "claim_lock") and hasattr(reuse.Runs, "observed")
            and "claim_lock" in cli.cmd_move.__code__.co_names
            and hasattr(review, "pending") and "pending" in review.require.__code__.co_names
            and "observed" in inspect.signature(verify._run_group).parameters):
        print("CHIMERA_INTEGRITY AC-2")
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--integrity"]:
        integrity()
    else:
        unittest.main()
