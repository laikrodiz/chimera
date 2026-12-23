"""2.4.1 runner: opt-in parallel checks, barriers, cancellation and the heartbeat."""
import contextlib
import io
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import helpers  # noqa: F401  (puts the engine on sys.path)
from chimera_engine import verify
from chimera_engine.policy import Policy
from chimera_engine.records import ChimeraError

# Logs "+name", waits, logs "-name". O_APPEND keeps concurrent short writes whole.
STEP = ("import os,sys,time\n"
        "def log(s):\n"
        "    fd=os.open('log',os.O_WRONLY|os.O_APPEND|os.O_CREAT); os.write(fd,(s+'\\n').encode()); os.close(fd)\n"
        "log('+'+sys.argv[1]); time.sleep(float(sys.argv[2])); log('-'+sys.argv[1]); sys.exit(int(sys.argv[3]))\n")
# Waits until the other named check has started: passes only if both really overlap.
MEET = ("import pathlib,sys,time\n"
        "pathlib.Path(sys.argv[1]).touch(); end=time.time()+10\n"
        "while not pathlib.Path(sys.argv[2]).exists():\n"
        "    if time.time()>end: sys.exit(1)\n"
        "    time.sleep(.01)\n")
# Starts a grandchild, records both pids, then hangs.
TREE = ("import os,pathlib,subprocess,sys,time\n"
        "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])\n"
        "t=pathlib.Path(sys.argv[1]+'.tmp'); t.write_text(f'{os.getpid()} {p.pid}'); t.rename(sys.argv[1])\n"
        "time.sleep(60)\n")


def py(code, *args, **spec):
    return {"command": [sys.executable, "-c", code, *map(str, args)], "timeout": 20, **spec}


def step(name, seconds=0.0, code=0, safe=True, **spec):
    return py(STEP, name, seconds, code, **({"parallel_safe": True} if safe else {}), **spec)


def policy(checks, **data):
    return Policy({"version": 1, "workflow": "local", "checks": checks, **data})


def alive(pid):
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def log(self):
        path = self.root / "log"
        return path.read_text().split() if path.exists() else []

    def verify(self, pol, acceptance, **kw):
        project = SimpleNamespace(policy=pol, root=self.root, today=None, records={},
                                  task=lambda _: SimpleNamespace(meta={"acceptance": acceptance}))
        return verify.verify_task(project, "T-A", **kw)

    def assert_dead(self, *pids):
        end = time.time() + 5
        while any(map(alive, pids)) and time.time() < end:
            time.sleep(.02)
        self.assertEqual([p for p in pids if alive(p)], [])


class PolicySchema(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(policy({"a": {"command": ["true"]}}).check_workers, 4)

    def test_workers_must_be_an_integer_from_1_to_8(self):
        for good in (1, 8):
            self.assertEqual(policy({}, check_workers=good).check_workers, good)
        for bad in (0, 9, -1, True, 2.0, "4", None, [4]):
            with self.subTest(bad), self.assertRaisesRegex(ChimeraError, "check_workers"):
                policy({}, check_workers=bad)

    def test_parallel_safe_must_be_a_boolean(self):
        for good in (True, False):
            policy({"a": {"command": ["true"], "parallel_safe": good}})
        for bad in ("true", "yes", 1, 0, None, []):
            with self.subTest(bad), self.assertRaisesRegex(ChimeraError, "parallel_safe"):
                policy({"a": {"command": ["true"], "parallel_safe": bad}})

    def test_builtin_cannot_be_marked(self):
        with self.assertRaisesRegex(ChimeraError, "parallel_safe"):
            policy({"a": {"builtin": "exists", "files": ["*"], "parallel_safe": True}})
        with self.assertRaisesRegex(ChimeraError, "parallel_safe"):
            policy({"a": {"builtin": "exists", "command": ["ignored"], "files": ["*"], "parallel_safe": True}})


class Scheduling(Base):
    def run_all(self, checks, workers=4, cache=None, names=None, **kw):
        cache = {} if cache is None else cache
        return verify.run_required(self.root, policy(checks, check_workers=workers), names or list(checks),
                                   cache, **kw)

    def test_marked_commands_overlap(self):
        r = self.run_all({"a": py(MEET, "a", "b", parallel_safe=True), "b": py(MEET, "b", "a", parallel_safe=True)})
        self.assertEqual({k: v.state for k, v in r.items()}, {"a": "passing", "b": "passing"})

    def test_unmarked_commands_never_overlap_even_with_disjoint_covers(self):
        self.run_all({n: step(n, .1, safe=False, covers=[f"{n}/**"]) for n in "abc"})
        self.assertEqual(self.log(), ["+a", "-a", "+b", "-b", "+c", "-c"])

    def test_unvalidated_truthy_marker_stays_serial(self):
        # Specs restored from a start receipt bypass Policy validation.
        pol = policy({n: step(n, .1, safe=False) for n in "ab"})
        for spec in pol.checks.values():
            spec["parallel_safe"] = "yes"
        verify.run_required(self.root, pol, ["a", "b"], {})
        self.assertEqual(self.log(), ["+a", "-a", "+b", "-b"])

    def test_unmarked_command_is_a_barrier(self):
        self.run_all({"a": step("a", .2), "b": step("b", .05), "x": step("x", .1, safe=False),
                      "c": step("c", .2), "d": step("d", .05)})
        log = self.log()
        self.assertEqual(set(log[:4]), {"+a", "-a", "+b", "-b"})
        self.assertEqual(log[4:6], ["+x", "-x"])
        self.assertEqual(set(log[6:]), {"+c", "-c", "+d", "-d"})

    def test_one_worker_restores_declared_order_despite_timing_history(self):
        self.run_all({"a": step("a"), "b": step("b")}, workers=1, durations={"a": 1, "b": 10})
        self.assertEqual(self.log(), ["+a", "-a", "+b", "-b"])

    def test_shared_check_does_not_remove_a_serial_barrier(self):
        checks = {"a": step("a", .2), "x": step("x", safe=False), "b": step("b")}
        shared = {}
        verify.run_required(self.root, policy(checks), ["x"], shared)
        verify.run_required(self.root, policy(checks), ["a", "x", "b"], shared)
        self.assertEqual(self.log(), ["+x", "-x", "+a", "-a", "+b", "-b"])

    def test_workers_are_bounded(self):
        self.run_all({n: step(n, .15) for n in "abcde"}, workers=2)
        live = peak = 0
        for line in self.log():
            live += 1 if line[0] == "+" else -1
            peak = max(peak, live)
        self.assertEqual(peak, 2)

    def test_longest_first_within_a_group_and_results_in_declared_order(self):
        checks = {"a": step("a"), "b": step("b"), "c": step("c"), "x": step("x", safe=False), "d": step("d")}
        with patch.object(verify, "_start_order", wraps=verify._start_order) as order:
            r = self.run_all(checks, durations={"a": 1, "b": 9, "c": 5, "d": 99})
        self.assertEqual(list(r), ["a", "b", "c", "x", "d"])
        items = order.call_args_list[0].args[0]
        self.assertEqual([i.check for i in verify._start_order(items, {"a": 1, "b": 9, "c": 5})], ["b", "c", "a"])

    def test_unknown_or_malformed_durations_start_first_in_declared_order(self):
        items = [verify.Item(n, {}) for n in "abcde"]
        junk = {"a": 3, "b": float("nan"), "c": "9", "d": True, "e": 7}
        self.assertEqual([i.check for i in verify._start_order(items, junk)], ["b", "c", "d", "e", "a"])
        self.assertEqual([i.check for i in verify._start_order(items, None)], list("abcde"))

    def test_failure_does_not_stop_siblings_and_retries_stay_flaky(self):
        flaky = "import pathlib,sys; p=pathlib.Path('seen'); s=p.exists(); p.touch(); sys.exit(0 if s else 1)"
        r = self.run_all({"bad": step("bad", code=1), "flaky": py(flaky, retries=2, parallel_safe=True),
                          "gone": {"command": ["/no/such/program"], "parallel_safe": True}, "ok": step("ok")})
        self.assertEqual({k: v.state for k, v in r.items()},
                         {"bad": "failing", "flaky": "flaky", "gone": "invalid", "ok": "passing"})
        self.assertEqual([a.kind for a in r["flaky"].attempts], ["fail", "pass", "pass"])

    def test_undefined_check_is_left_to_the_caller(self):
        self.assertEqual(list(self.run_all({"a": step("a")}, names=["ghost", "a", "a"])), ["a"])
        self.assertEqual(self.log(), ["+a", "-a"])

    def test_cache_is_reused_isolated_and_written_only_by_the_caller_thread(self):
        writers = set()

        class Cache(dict):
            def __setitem__(self, key, value):
                writers.add(threading.current_thread())
                super().__setitem__(key, value)
        cache, checks = Cache(), {"a": step("a"), "b": step("b")}
        first = self.run_all(checks, cache=cache)
        first["a"].state = "tampered"
        self.assertEqual(self.run_all(checks, cache=cache)["a"].state, "passing")
        self.assertEqual(len(self.log()), 4)
        self.assertEqual(writers, {threading.current_thread()})
        self.assertEqual(set(cache), {verify.cache_key(self.root, n, checks[n]) for n in "ab"})

    def test_builtins_run_on_the_calling_thread_as_barriers(self):
        # They use context-local state (one Git detection per run) that worker threads do not inherit.
        seen = []

        def fake(root, spec):
            seen.append((threading.current_thread(), len(self.log())))
            return True, []
        with patch.object(verify.builtin, "run", fake):
            self.run_all({"a": step("a", .1), "doc": {"builtin": "exists", "files": ["*"]}, "b": step("b")})
        self.assertEqual(seen, [(threading.current_thread(), 2)])

    def test_output_is_redacted(self):
        with patch.dict(os.environ, {"MY_TOKEN": "hunter2hunter2"}):
            r = self.run_all({n: py("import os; print(os.environ['MY_TOKEN'])", env=["MY_TOKEN"], parallel_safe=True)
                              for n in "ab"})
        self.assertEqual({v.attempts[0].tail.strip() for v in r.values()}, {"[redacted]"})


class TaskWiring(Base):
    def acceptance(self, *pairs):
        return [{"id": f"AC-{i}", "method": "automated", "check": c, **({"sensitivity": s} if s else {})}
                for i, (c, s) in enumerate(pairs, 1)]

    def test_sensitivity_follows_positive_control_even_when_marked(self):
        pol = policy({"a": step("a", .15), "b": step("b", code=1)})
        v = self.verify(pol, self.acceptance(("a", "b")))
        self.assertEqual(self.log(), ["+a", "-a", "+b", "-b"])
        self.assertEqual(v.problems, [])
        self.assertEqual(list(v.results), ["a", "b (sensitivity)"])

    def test_problems_keep_criterion_order(self):
        pol = policy({"a": step("a", .2, 1), "b": step("b", 0, 1), "weak": step("weak")})
        v = self.verify(pol, self.acceptance(("a", "weak"), ("ghost", None), ("b", None)))
        self.assertEqual([p.split(":")[0] for p in v.problems], ["AC-1", "AC-1", "AC-2", "AC-3"])
        self.assertIn("does not detect", v.problems[1])

    def test_only_the_tasks_own_automated_checks_run(self):
        pol = policy({n: step(n) for n in ("mine", "other", "manual")}, always=["other"])
        acceptance = self.acceptance(("mine", None)) + [{"id": "M", "method": "manual", "check": "manual"}, "junk"]
        self.verify(pol, acceptance)
        self.assertEqual(self.log(), ["+mine", "-mine"])

    def test_check_named_like_a_sensitivity_run_keeps_its_own_result(self):
        # "x" as a sensitivity run exits 1 (good); the check named "x (sensitivity)" also exits 1 (bad).
        pol = policy({"ok": step("ok"), "x": step("x", 0, 1), "x (sensitivity)": step("y", .3, 1)})
        v = self.verify(pol, self.acceptance(("ok", "x"), ("x (sensitivity)", None)))
        self.assertEqual(v.problems, ["AC-2: check x (sensitivity) failed on every attempt"])

    def test_unmarked_sensitivity_is_a_barrier(self):
        pol = policy({"a": step("a", .1), "s": step("s", .1, 1, safe=False), "b": step("b", .1)})
        self.verify(pol, self.acceptance(("a", "s"), ("b", None)))
        self.assertEqual(self.log(), ["+a", "-a", "+s", "-s", "+b", "-b"])

    def test_github_policy_stays_serial_and_silent(self):
        pol = policy({n: step(n, .15) for n in "ab"}, workflow="github")
        err = io.StringIO()
        with patch.object(verify, "HEARTBEAT_SECONDS", .03), contextlib.redirect_stderr(err):
            self.verify(pol, self.acceptance(("a", None), ("b", None)))
        self.assertEqual((self.log(), err.getvalue()), (["+a", "-a", "+b", "-b"], ""))


@unittest.skipUnless(os.name == "posix", "process groups are POSIX only")
class Cleanup(Base):
    def pids(self, name):
        end = time.time() + 10
        while not (self.root / name).exists():
            self.assertLess(time.time(), end, f"{name} did not start")
            time.sleep(.01)
        return [int(p) for p in (self.root / name).read_text().split()]

    def test_timeout_kills_only_its_own_tree(self):
        pol = policy({"slow": py(TREE, "slow", parallel_safe=True) | {"timeout": 1.5}, "ok": step("ok", 2)})
        r = verify.run_required(self.root, pol, ["slow", "ok"], {})
        self.assertEqual((r["slow"].state, r["slow"].attempts[0].note, r["slow"].attempts[0].code),
                         ("invalid", "timeout", 124))
        self.assertEqual(r["ok"].state, "passing")
        self.assert_dead(*self.pids("slow"))

    def interrupt(self, checks, names):
        seen = []

        def press():
            for name in names:
                seen.extend(self.pids(name))
            os.kill(os.getpid(), signal.SIGINT)
        thread, cache, start = threading.Thread(target=press), {}, time.monotonic()
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, previous)
        thread.start()
        with self.assertRaises(KeyboardInterrupt):
            verify.run_required(self.root, policy(checks, check_workers=2), list(checks), cache)
        thread.join()
        self.assertLess(time.monotonic() - start, 15)
        self.assertEqual(cache, {})
        self.assert_dead(*seen)

    def test_interrupt_kills_running_trees_and_never_starts_the_rest(self):
        # retries: a killed attempt must not be retried or recorded as a result.
        self.interrupt({"a": py(TREE, "a", parallel_safe=True, retries=5),
                        "b": py(TREE, "b", parallel_safe=True, retries=5), "c": step("c")}, ["a", "b"])
        self.assertEqual(self.log(), [])

    def test_interrupt_kills_a_serial_tree(self):
        self.interrupt({"a": py(TREE, "a")}, ["a"])

    def test_termination_reaps_parallel_process_groups(self):
        import json
        env = dict(os.environ, PYTHONPATH=str(Path(verify.__file__).resolve().parents[1]))
        checks = {k: py(TREE, k, parallel_safe=True) for k in ("left", "right")}
        cli = ("import json,sys; from pathlib import Path; from chimera_engine.policy import Policy; "
               "from chimera_engine.verify import run_required; "
               "p=Policy(json.loads(sys.argv[1])); run_required(Path.cwd(),p,list(p.checks),{})")
        proc = subprocess.Popen([sys.executable, "-c", cli, json.dumps(
            dict(version=1, workflow="local", checks=checks))], cwd=self.root, env=env)
        seen = []
        try:
            for name in checks:
                seen.extend(self.pids(name))
            proc.terminate()
            self.assertNotEqual(proc.wait(timeout=10), 0)
            self.assert_dead(*seen)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            for pid in seen[::2]:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_worker_crash_cancels_siblings_and_propagates(self):
        real = verify.run_check

        def crash(root, check, spec, **kw):
            if check == "boom":
                self.pids("a")
                raise RuntimeError("engine bug")
            return real(root, check, spec, **kw)
        cache = {}
        with patch.object(verify, "run_check", crash), self.assertRaisesRegex(RuntimeError, "engine bug"):
            verify.run_required(self.root, policy({"a": py(TREE, "a", parallel_safe=True), "boom": step("boom")}),
                                ["a", "boom"], cache)
        self.assertEqual(cache, {})
        self.assert_dead(*self.pids("a"))

    def test_escaped_descendant_holding_the_pipe_cannot_hang_a_timeout(self):
        code = ("import pathlib,subprocess,sys,time\n"
                "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'],start_new_session=True)\n"
                "pathlib.Path('escaped').write_text(str(p.pid)); print('before',flush=True); time.sleep(30)\n")
        start = time.monotonic()
        procs, real = [], subprocess.Popen

        def popen(*a, **k):
            procs.append(real(*a, **k))
            return procs[-1]
        with patch.object(verify, "REAP_SECONDS", .5, create=True), patch.object(verify.subprocess, "Popen", popen):
            attempt = verify.run_once(self.root, py(code) | {"timeout": 1.5})
        self.assertIsNotNone(procs[0].returncode, "killed leader was not reaped")
        self.assertTrue(procs[0].stdout.closed)
        self.addCleanup(os.kill, int((self.root / "escaped").read_text()), signal.SIGKILL)
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual((attempt.kind, attempt.note, attempt.tail.strip()), ("invalid", "timeout", "before"))


class Heartbeat(Base):
    def run_with(self, checks, interval):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(verify, "HEARTBEAT_SECONDS", interval), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            r = verify.run_required(self.root, policy(checks), list(checks), {})
        self.assertEqual(out.getvalue(), "")
        self.assertTrue(all(v.state == "passing" for v in r.values()))
        return err.getvalue()

    def test_fast_checks_are_silent(self):
        self.assertEqual(self.run_with({"a": step("a"), "b": step("b", safe=False)}, 30), "")

    def test_long_checks_report_elapsed_and_timeout_on_stderr(self):
        for safe in (True, False):
            with self.subTest(safe=safe):
                text = self.run_with({"slow": step("slow", .6, safe=safe)}, .2)
                self.assertRegex(text, r"(?m)^still running: slow \d+s \(timeout 20s\)$")

    def test_missing_stderr_does_not_fall_back_to_stdout(self):
        out = io.StringIO()
        with patch.object(verify, "HEARTBEAT_SECONDS", .05), patch.object(sys, "stderr", None), \
                contextlib.redirect_stdout(out):
            verify.run_required(self.root, policy({"a": step("a", .3)}), ["a"], {})
        self.assertEqual(out.getvalue(), "")

    def test_broken_stderr_does_not_change_the_result(self):
        class Broken(io.StringIO):
            def write(self, _):
                raise BrokenPipeError
        with patch.object(verify, "HEARTBEAT_SECONDS", .05), contextlib.redirect_stderr(Broken()):
            r = verify.run_required(self.root, policy({"a": step("a", .3)}), ["a"], {})
        self.assertEqual(r["a"].state, "passing")


if __name__ == "__main__":
    unittest.main()
