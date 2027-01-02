"""Run checks and classify results.

Every check ends in one of four states, and every attempt is kept:
  passing   the first attempt passed
  failing   every attempt failed or the measurement missed a required goal
  flaky     identical inputs gave both passes and failures
  invalid   the check could not run properly (missing command, permission, timeout)

Only `passing` satisfies a criterion. `flaky` and `invalid` can be covered by an approved,
unexpired waiver in the protected policy; `failing` cannot be waived.

A sensitivity check runs the acceptance test against a known defect (a mutant or a bad
fixture). Exit status 1 means the defect was caught; 0 means the test is insensitive.
Checks run with a scrubbed environment: no tokens or credentials unless explicitly listed.
Built-in checks (builtin.py) run inside the trusted engine instead of as commands.

Local projects may mark a command `parallel_safe: true`. Adjacent marked checks then overlap,
up to `check_workers` at a time. Every other check runs alone, after everything declared before
it and before everything declared after it. Overlap is never inferred from `covers`.
"""
from __future__ import annotations

import copy
import itertools
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import activity, board_reads, builtin
from .records import ChimeraError, digest

SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "USER", "LOGNAME",
            "SHELL", "TMPDIR", "SYSTEMROOT", "TERM", "SSL_CERT_FILE")
HEARTBEAT_SECONDS = 30  # local checks stay silent for this long, then report at this interval
CANCEL_POLL_SECONDS = 0.25
REAP_SECONDS = 5  # a descendant that left the process group may hold the output pipe open
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|API_?KEY|PRIVATE", re.I)


class Cancelled(BaseException):
    """The run was abandoned. Never a check result, so nothing may turn it into one."""


def scrubbed_env(allow=()):
    env = {k: os.environ[k] for k in (*SAFE_ENV, *allow) if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def redact(text):
    for name, value in os.environ.items():
        if SECRET_NAME.search(name) and len(value) >= 6:
            text = text.replace(value, "[redacted]")
    return text


@dataclass
class Attempt:
    code: int
    seconds: float
    kind: str  # pass | fail | invalid
    note: str = ""
    tail: str = ""


@dataclass
class CheckResult:
    check: str
    state: str
    attempts: list = field(default_factory=list)
    waiver: dict | None = None
    execution: dict = field(default_factory=dict)

    def as_dict(self):
        return {"check": self.check, "state": self.state, "waiver": self.waiver,
                "attempts": [a.__dict__ for a in self.attempts],
                **({"execution": self.execution} if self.execution else {})}


def run_builtin(root, spec):
    start = time.monotonic()
    try:
        ok, messages = builtin.run(root, spec)
    except (OSError, ChimeraError, ValueError, StopIteration) as exc:
        return Attempt(2, round(time.monotonic() - start, 2), "invalid", f"built-in check could not run: {exc}")
    return Attempt(0 if ok else 1, round(time.monotonic() - start, 2), "pass" if ok else "fail", "",
                   "\n".join(messages)[-1500:])


def _kill_tree(proc):
    """Kill the check's process group and return the output collected so far."""
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        proc.kill()
    try:
        return proc.communicate(timeout=REAP_SECONDS)[0]
    except subprocess.TimeoutExpired as exc:
        if os.name == "posix":
            proc.stdout.close()
        proc.wait()
        return exc.output or b""


def _communicate(proc, deadline, cancel):
    """Wait for the check, waking regularly to notice cancellation when `cancel` is given."""
    while True:
        left = max(0, deadline - time.monotonic())
        try:
            return proc.communicate(timeout=left if cancel is None else min(left, CANCEL_POLL_SECONDS))[0]
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel.is_set():
                raise Cancelled() from None
            if time.monotonic() >= deadline:
                raise


def run_once(root, spec, *, inspect_output=None, cancel=None, files=None):
    if cancel is not None and cancel.is_set():
        raise Cancelled()
    if "builtin" in spec:
        return run_builtin(root, spec)
    if "snapshot" in spec:
        from .snapshot import private_copy
        try:
            with private_copy(root, spec, files) as isolated:
                inner = {k: v for k, v in spec.items() if k != "snapshot"}
                return run_once(isolated, inner, inspect_output=inspect_output, cancel=cancel)
        except (ChimeraError, OSError) as exc:
            return Attempt(2, 0, "invalid", f"cannot isolate check: {exc}")
    board_reads.invalidate()  # Includes environment probes on the coordinator thread.
    board_reads.recheck_inventories()
    start = time.monotonic()
    try:
        proc = subprocess.Popen(spec["command"], cwd=root, env=scrubbed_env(spec.get("env", [])),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=(os.name == "posix"))
    except OSError as exc:
        return Attempt(127, 0.0, "invalid", f"cannot start: {exc}")
    try:
        out = _communicate(proc, time.monotonic() + spec.get("timeout", 60), cancel)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        out = _kill_tree(proc)
        return Attempt(124, round(time.monotonic() - start, 2), "invalid", "timeout",
                       redact(out.decode(errors="replace"))[-1500:])
    except BaseException:
        # The check has its own session, so Ctrl-C never reaches it: do not leave it running.
        _kill_tree(proc)
        raise
    output = redact(out.decode(errors="replace"))
    if inspect_output is not None:
        inspect_output(output)
    tail = output[-1500:]
    # A previous contradictory result must not disappear behind the log limit.
    if "CHIMERA_COMPARE " in tail:
        lines = output.rstrip().splitlines()
        marker = "CHIMERA_COMPARE "
        if (len(lines[-1]) > 1500 or not lines[-1].startswith(marker)
                or sum(line.startswith(marker) for line in lines) != 1):
            tail = tail[-1440:] + "\nInvalid or multiple CHIMERA_COMPARE records"
    seconds = round(time.monotonic() - start, 2)
    if code in (126, 127) or code < 0:
        return Attempt(code, seconds, "invalid", "command could not run or was killed", tail)
    return Attempt(code, seconds, "pass" if code == 0 else "fail", "", tail)


def run_check(root, check_id, spec, *, inspect_output=None, cancel=None, files=None, scheduled=False):
    result = _check(root, check_id, spec, inspect_output, cancel, files)
    if not scheduled:  # Independent witness, defect restoration and original tests.
        activity.measured(result)
    return result


def _check(root, check_id, spec, inspect_output, cancel, files):
    result = CheckResult(check_id, "invalid")
    first = run_once(root, spec, inspect_output=inspect_output, cancel=cancel, files=files)
    result.attempts.append(first)
    if first.kind == "invalid":
        return result
    if first.kind == "pass":
        if paths := spec.get("outputs"):
            from .reuse import generated
            missing = [p for p, h in generated(root, paths).items() if h is None]
            if missing:
                first.kind, first.note = "invalid", "missing or linked build outputs: " + ", ".join(missing)
                return result
        result.state = "passing"
        return result
    for _ in range(spec.get("retries", 0)):
        result.attempts.append(run_once(root, spec, inspect_output=inspect_output, cancel=cancel, files=files))
    kinds = {a.kind for a in result.attempts}
    result.state = "flaky" if "pass" in kinds else ("invalid" if kinds == {"invalid"} else "failing")
    return result


def run_sensitivity(root, check_id, spec, *, cancel=None):
    if "builtin" in spec:
        selected = builtin.select(root, spec["files"])
        if not all(selected.values()):
            return CheckResult(check_id, "invalid", [Attempt(2, 0, "invalid", "known-bad sample missing")])
        for name in {f for group in selected.values() for f in group}:
            if (Path(root) / name).is_symlink():
                return CheckResult(check_id, "invalid", [Attempt(2, 0, "invalid", "linked sample")])
            if spec["builtin"] != "exists" and (error := builtin._read(root, name)[1]):
                return CheckResult(check_id, "invalid", [Attempt(2, 0, "invalid", error)])
    attempt = run_once(root, spec, cancel=cancel)
    state = {0: "insensitive", 1: "sensitive"}.get(attempt.code, "invalid") if attempt.kind != "invalid" else "invalid"
    return CheckResult(check_id, state, [attempt])


@dataclass(frozen=True)
class Item:
    """One check to run. `label` names it in results, durations and the heartbeat."""
    check: str
    spec: dict
    sensitivity: bool = False
    files: dict | None = field(default=None, compare=False, repr=False)
    previous_pass: float | None = field(default=None, compare=False, repr=False)
    goals: tuple = ()

    @property
    def label(self):
        return self.check + (" (sensitivity)" if self.sensitivity else "")

    @property
    def parallel(self):
        # Specs restored from a start receipt skip Policy validation, so accept only a real `true`.
        return (not self.sensitivity and "builtin" not in self.spec
                and "command" in self.spec and self.spec.get("parallel_safe") is True)

    def run(self, root, cancel=None):
        if self.sensitivity:
            return run_sensitivity(root, self.check, self.spec, cancel=cancel)
        if self.files is not None:
            return run_check(root, self.check, self.spec, scheduled=True, cancel=cancel, files=self.files)
        return run_check(root, self.check, self.spec, scheduled=True, cancel=cancel)


def cache_key(root, check_id, spec, sensitivity=False, goals=()):
    # Coverage belongs to each consumer, not to the underlying execution.
    if spec.get("reusable") is True and not sensitivity:
        spec = {k: v for k, v in spec.items() if k != "covers"}
        check_id = None
    token = digest([spec, goals]) if goals and not sensitivity else digest(spec)
    return (str(Path(root).resolve()), check_id, sensitivity, token)


def _start_order(items, durations):
    """Longest first. A check without a usable duration may be the longest, so it starts first."""
    def known(item):
        value = (durations or {}).get(item.label)
        usable = isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
        return value if usable else math.inf
    return sorted(items, key=known, reverse=True)


def _report(started, now):
    parts = [f"{item.label} {int(now - since)}s ("
             + (f"previous pass {item.previous_pass:g}s, " if item.previous_pass else "")
             + f"timeout {item.spec.get('timeout', 60):g}s"
             + (" per attempt)" if item.spec.get("retries") and not item.sensitivity else ")")
             for item, since in started if now - since >= HEARTBEAT_SECONDS]
    if parts and sys.stderr is not None:  # print(file=None) would write to stdout
        try:
            print("still running: " + ", ".join(parts), file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass  # a closed stderr must not change a verdict


@contextmanager
def _terminate_checks():
    """Let normal pool cleanup run on termination. Respect a host's own handler."""
    if (os.name != "posix" or threading.current_thread() is not threading.main_thread()
            or signal.getsignal(signal.SIGTERM) != signal.SIG_DFL):
        yield
        return

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    previous = signal.signal(signal.SIGTERM, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def _run_group(root, items, workers, durations, observed=None):
    """Run checks that may overlap. Return results in the order of `items`, or raise and return none."""
    # Also invalidate for serial subprocesses launched in a worker thread.
    board_reads.invalidate()
    cancel, waiting, running, done = threading.Event(), _start_order(items, durations), {}, {}
    beat = time.monotonic() + HEARTBEAT_SECONDS
    with _terminate_checks(), ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        try:
            while waiting or running:
                while waiting and len(running) < workers:
                    item = waiting.pop(0)
                    running[pool.submit(item.run, root, cancel)] = (item, time.monotonic())
                finished, _ = wait(running, max(0, beat - time.monotonic()), FIRST_COMPLETED)
                for future in finished:
                    result = future.result()
                    if observed:
                        observed(result)
                    done[id(running.pop(future)[0])] = result
                now = time.monotonic()
                if now >= beat:
                    _report(running.values(), now)
                    beat = now + HEARTBEAT_SECONDS
        except BaseException:
            cancel.set()  # each worker kills its own process tree; the pool then waits for them
            raise
    return [done[id(item)] for item in items]


def _groups(items, policy):
    """Group before filtering. Even a completed serial check separates parallel groups."""
    enabled = policy.workflow == "local" and policy.check_workers > 1
    # Look up consumers only after a producer has materialized its outputs.
    for key, group in itertools.groupby(items, key=lambda i: object() if i.spec.get("outputs") else enabled and i.parallel):
        yield key is True, group


def _execute(root, items, policy, parallel, durations=None, observed=None):
    if parallel:
        return _run_group(root, items, policy.check_workers, durations, observed)
    # Serial results are lazy so a failed staging check stops the next command.
    # Built-ins use context-local state and stay on this thread.
    return (_run_group(root, [item], 1, None)[0]
            if policy.workflow == "local" and "builtin" not in item.spec else item.run(root)
            for item in items)


def check_staged(root, policy, task_cache):
    """Require each remaining project check before copying any worker edits."""
    items = (Item(name, policy.checks[name]) for name in policy.always)
    seen = {}
    for parallel, group in _groups(items, policy):
        todo = []
        for item in group:
            key = cache_key(root, item.check, item.spec)
            if key not in task_cache and seen.setdefault(key, item.check) == item.check:
                todo.append(item)
        if not todo:
            continue
        # Preserve explicitly repeated staging checks, without racing a command against itself.
        distinct = len({i.check for i in todo}) == len(todo)
        results = _execute(root, todo, policy, parallel and distinct)
        if parallel and distinct:
            for result in results:
                activity.measured(result)
        for result in results:
            if not (parallel and distinct):
                activity.measured(result)
            if result.state != "passing":
                raise ChimeraError(f"combined inputs failed {result.check} ({result.state})")


def _task_goals(task, name):
    return tuple(c["improve"] for c in task.meta.get("acceptance", ()) if isinstance(c, dict)
                 and c.get("check") == name and c.get("method") == "automated" and "improve" in c)


def _qualify(raw, goals):
    """The command exit code is evidence. Each consumer also needs its requested gains."""
    if raw.state == "passing":
        for goal in goals:
            if problem := improvement_error(goal, raw):
                last = replace(raw.attempts[-1], kind="fail", note=problem)
                return replace(raw, state="failing", attempts=[*raw.attempts[:-1], last])
    return raw


def _run_items(root, items, cache, policy, durations=None):
    """Launch once per command. Qualify each use before publishing any evidence."""
    lookup = getattr(cache, "lookup", None)
    observed = getattr(cache, "observed", None)
    raw = getattr(cache, "raw", cache)
    required = getattr(cache, "goals", {})
    for parallel, group in _groups(items, policy):
        todo, consumers = {}, {}
        for item in group:
            base = cache_key(root, item.check, item.spec, item.sensitivity)
            key = cache_key(root, item.check, item.spec, item.sensitivity, item.goals) if item.goals else base
            if key in cache or key in consumers.get(base, {}):
                continue
            goals = item.goals or (() if item.sensitivity else required.get(item.check, ()))
            scheduled = key in getattr(cache, "pending", {})
            previous = lookup(key, item) if lookup else None
            if not scheduled and base in raw:
                prior = raw[base]
                previous = replace(prior, check=item.check, execution={"reason": "shared", "source": prior.check})
            if previous is not None:
                result = _qualify(previous, goals)
                cache[key] = result
                if not scheduled:
                    if observed and result.state != previous.state:
                        observed(result)
                    activity.measured(result, getattr(cache, "used", {}).get(key))
                continue
            if "snapshot" in item.spec and getattr(cache, "files", None) is not None:
                item = replace(item, files=cache.files)
            todo.setdefault(base, item)
            consumers.setdefault(base, {})[key] = item, goals
        if not todo:
            continue

        def checkpoint(result):
            # A different worker may hang after this one completes. Persist the
            # qualified failure immediately, while all other workers are running.
            base = by_name[result.check]
            for _, goals in consumers[base].values():
                observed(_qualify(result, goals))

        by_name = {item.check: key for key, item in todo.items()}
        results = _execute(root, list(todo.values()), policy, parallel, durations,
                           checkpoint if parallel and observed else None)
        for base, result in zip(todo, results):
            item = todo[base]
            if item.sensitivity:
                reason = "negative_control"
            elif "builtin" in item.spec:
                reason = "builtin"
            elif policy.workflow == "github" or item.spec.get("reusable") is True:
                reason = "first_run"
            else:
                reason = "reuse_disabled" if item.spec.get("reusable") is False else "not_declared"
            result.execution = {"reason": reason}
            if len(result.attempts) > 1:
                result.execution["retries"] = "initial_failure"
            if not item.sensitivity:
                raw[base] = result
            for index, (key, (consumer, goals)) in enumerate(consumers[base].items()):
                value = _qualify(result, goals)
                if index:
                    value = replace(value, check=consumer.check, execution={"reason": "shared", "source": result.check})
                if not parallel and observed:
                    observed(value)
                cache[key] = value
                activity.measured(value, getattr(cache, "used", {}).get(key))


def _consume(shared, key, name, previous):
    result = copy.deepcopy(shared[key])
    if result.check != name or key in previous:
        result.execution = {"reason": "shared", "source": result.check}
        result.check = name
    return result


def run_required(root, policy, names, shared_cache, *, durations=None, prior=None):
    """Run the named project checks once, into `shared_cache`; return {name: CheckResult} in order.

    Undefined names are skipped: the caller reports them. `durations` maps a check name to its
    previous seconds and affects only the start order.
    """
    names = [n for n in names if n in policy.checks]
    previous = set(shared_cache)
    _run_items(root, [Item(n, policy.checks[n], previous_pass=(prior or {}).get(n)) for n in names],
               shared_cache, policy, durations)
    checks = {n: _consume(shared_cache, cache_key(root, n, policy.checks[n]), n, previous) for n in names}
    if not hasattr(shared_cache, "raw"):
        # Standalone gates share a plain dict. Its raw exit code may also
        # serve other goals, but a required check must report any missed goal.
        for result in shared_cache.values():
            if (result.check in checks and result.state == "failing"
                    and result.attempts and result.attempts[-1].code == 0):
                checks[result.check] = copy.deepcopy(result)
    return checks


@dataclass
class TaskVerification:
    task: str
    results: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.problems


def critical_sources(project, criterion):
    sources = (project.resolve(s) if project.get(s).type in {"rule", "policy", "feature"} else s
               for s in criterion.get("source", []) or [] if s in project.records)
    return [s for s in sources if project.get(s).meta.get("critical") is True]


def improvement_error(goal, result):
    """The check samples the workload. Judge its final observation even on a cached pass."""
    metric = goal["metric"]

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError
        return dict(pairs)

    try:
        last = result.attempts[-1].tail.rstrip().splitlines()[-1]
        if not last.startswith("CHIMERA_COMPARE "):
            raise ValueError
        row = json.loads(last.removeprefix("CHIMERA_COMPARE "), object_pairs_hook=unique)[metric]
        before, after = row["before"], row["after"]
        if not all(type(v) in (int, float) and math.isfinite(v) for v in (before, after)):
            raise ValueError
        if row["baseline_condition"] != goal["condition"] or row["candidate_condition"] != goal["condition"]:
            return f"{metric}: measurements do not both use the required condition"
        if row["status"] != "met":
            return f"{metric}: improvement unproven or unmet"
    except (ValueError, KeyError, TypeError, IndexError, RecursionError, OverflowError):
        return f"{metric}: missing or invalid final CHIMERA_COMPARE measurement"
    if not (after < before if goal["direction"] == "lower" else after > before):
        return f"{metric}: required {goal['direction']} value, observed {before} to {after}"


def verify_task(project, task_id, run_root=None, shared_cache=None, durations=None, *, prior=None):
    """Run every automated criterion of a task under `project.policy` and judge the outcome."""
    policy, task = project.policy, project.task(task_id)
    root = run_root or project.root
    v = TaskVerification(task_id)
    cache = {}
    shared = {} if shared_cache is None else shared_cache
    previous = set(shared)
    criteria = [c for c in task.meta.get("acceptance", []) or []
                if isinstance(c, dict) and c.get("method") == "automated"]
    # Run everything first, in criterion order, then judge the results one by one below.
    goals_by_check = {c["check"]: _task_goals(task, c["check"]) for c in criteria if c.get("improve")}
    wanted = [pair for c in criteria for pair in
              [(c.get("check"), False)] + ([(c["sensitivity"], True)] if c.get("sensitivity") else [])]
    _run_items(root, [Item(name, policy.checks[name], sensitivity,
                           previous_pass=None if sensitivity else (prior or {}).get(name),
                           goals=() if sensitivity else goals_by_check.get(name, ()))
                      for name, sensitivity in wanted
                      if policy.checks.get(name) is not None], shared, policy, durations)

    def run(check_id, sensitivity=False):
        key = (check_id, sensitivity)
        if key not in cache:
            spec = policy.checks.get(check_id)
            if spec is None:
                cache[key] = CheckResult(check_id, "missing")
            else:
                goals = () if sensitivity else goals_by_check.get(check_id, ())
                cache[key] = _consume(shared, cache_key(root, check_id, spec, sensitivity, goals), check_id, previous)
                if not sensitivity and cache[key].state in {"flaky", "invalid"}:
                    waiver, expired = policy.waiver(check_id, task_id, project.today)
                    if waiver and not expired:
                        cache[key].waiver = waiver
            v.results[f"{check_id}{' (sensitivity)' if sensitivity else ''}"] = cache[key].as_dict()
        return cache[key]

    for c in criteria:
        cid, r = c.get("id"), run(c.get("check"))
        if r.state == "missing":
            v.problems.append(f"{cid}: check {c.get('check')} is not defined in the protected policy")
        elif r.state == "passing":
            pass
        elif r.waiver and "improve" in c:
            v.problems.append(f"{cid}: required improvement needs a passing measurement")
        elif r.waiver and isinstance(c.get("proves"), list) and "sequence" in c["proves"]:
            v.problems.append(f"{cid}: sequence check {r.check} must pass without a waiver")
        elif r.waiver:
            v.notes.append(f"{cid}: {r.state} check {r.check} accepted under waiver until "
                           f"{r.waiver['expires']} ({r.waiver['reason']}, approved by {r.waiver['approved_by']})")
        elif r.state == "failing" and r.attempts and r.attempts[-1].code == 0 and goals_by_check.get(c.get("check")):
            if "improve" in c and (problem := improvement_error(c["improve"], r)):
                v.problems.append(f"{cid}: {problem}")
            elif "improve" not in c:
                v.problems.append(f"{cid}: check {r.check} failed a required improvement measurement")
        else:
            detail = {"failing": "failed on every attempt",
                      "flaky": f"gave mixed results over {len(r.attempts)} attempts; investigate or obtain a waiver",
                      "invalid": f"could not run properly ({r.attempts[-1].note})"}[r.state]
            v.problems.append(f"{cid}: check {r.check} {detail}")
        crit = critical_sources(project, c)
        if crit and not c.get("sensitivity"):
            v.problems.append(f"{cid}: covers critical rule {', '.join(crit)} but declares no sensitivity check")
        if c.get("sensitivity"):
            s = run(c["sensitivity"], sensitivity=True)
            if s.state == "sensitive" and "command" in policy.checks[s.check]:
                # Exit 1 alone also means import errors and missing fixtures. Keep
                # the old convention only outside the new local plan contract.
                from . import planning
                plan = planning.path(project, task_id) if policy.workflow == "local" else None
                if plan and plan.is_file() and "policy" in planning.saved_plan(plan):
                    ids = [x["id"] for x in criteria if x.get("sensitivity") == s.check]
                    signal = "CHIMERA_SENSITIVITY " + " ".join(ids)
                    lines = s.attempts[-1].tail.splitlines()
                    if not lines or lines[-1] != signal:
                        v.results[s.check + " (sensitivity)"]["state"] = "invalid"
                        v.problems.append(f"{cid}: {s.check} needs exit 1 with final line {signal} "
                                          f"only for the intended defect. Got: {lines[-1][:160] if lines else 'no signal'}")
                else:
                    v.notes.append(f"{cid}: legacy exit-only sensitivity from {s.check}; inspect the failure.")
            if s.state == "insensitive":
                v.problems.append(f"{cid}: sensitivity check {s.check} passed, so the test does not detect the known defect")
            elif s.state != "sensitive":
                v.problems.append(f"{cid}: sensitivity check {s.check} is {s.state}")
    return v
