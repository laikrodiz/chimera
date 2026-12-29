"""Interrupted runs against parallel checks, partial scope and review decisions. No deployment."""
import json
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_refresh220  # noqa: E402  Import the module, so its tests are not discovered twice.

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
        self.flag("whole.fail")
        self.kill("b")
        self.flag("whole.fail", False)
        self.flag("a.fail")
        self.finish(ok=False)
        self.flag("a.fail", False)
        self.assertIn("review result", self.finish(ok=False))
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
