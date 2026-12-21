"""Run checks and classify results.

Every check ends in one of four states, and every attempt is kept:
  passing   the first attempt passed
  failing   every attempt failed: a reproducible violation
  flaky     identical inputs gave both passes and failures
  invalid   the check could not run properly (missing command, permission, timeout)

Only `passing` satisfies a criterion. `flaky` and `invalid` can be covered by an approved,
unexpired waiver in the protected policy; `failing` cannot be waived.

A sensitivity check runs the acceptance test against a known defect (a mutant or a bad
fixture). Exit status 1 means the defect was caught; 0 means the test is insensitive.
Checks run with a scrubbed environment: no tokens or credentials unless explicitly listed.
Built-in checks (builtin.py) run inside the trusted engine instead of as commands.
"""
from __future__ import annotations

import copy
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import builtin
from .records import ChimeraError, digest

SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "USER", "LOGNAME",
            "SHELL", "TMPDIR", "SYSTEMROOT", "TERM", "SSL_CERT_FILE")
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|API_?KEY|PRIVATE", re.I)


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

    def as_dict(self):
        return {"check": self.check, "state": self.state, "waiver": self.waiver,
                "attempts": [a.__dict__ for a in self.attempts]}


def run_builtin(root, spec):
    start = time.monotonic()
    try:
        ok, messages = builtin.run(root, spec)
    except (OSError, ChimeraError, ValueError, StopIteration) as exc:
        return Attempt(2, round(time.monotonic() - start, 2), "invalid", f"built-in check could not run: {exc}")
    return Attempt(0 if ok else 1, round(time.monotonic() - start, 2), "pass" if ok else "fail", "",
                   "\n".join(messages)[-1500:])


def run_once(root, spec, *, inspect_output=None):
    if "builtin" in spec:
        return run_builtin(root, spec)
    start = time.monotonic()
    try:
        proc = subprocess.Popen(spec["command"], cwd=root, env=scrubbed_env(spec.get("env", [])),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=(os.name == "posix"))
    except OSError as exc:
        return Attempt(127, 0.0, "invalid", f"cannot start: {exc}")
    try:
        out, _ = proc.communicate(timeout=spec.get("timeout", 60))
        code = proc.returncode
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            proc.kill()
        out, _ = proc.communicate()
        return Attempt(124, round(time.monotonic() - start, 2), "invalid", "timeout",
                       redact(out.decode(errors="replace"))[-1500:])
    output = redact(out.decode(errors="replace"))
    if inspect_output is not None:
        inspect_output(output)
    tail = output[-1500:]
    seconds = round(time.monotonic() - start, 2)
    if code in (126, 127) or code < 0:
        return Attempt(code, seconds, "invalid", "command could not run or was killed", tail)
    return Attempt(code, seconds, "pass" if code == 0 else "fail", "", tail)


def run_check(root, check_id, spec, *, inspect_output=None):
    result = CheckResult(check_id, "invalid")
    first = run_once(root, spec, inspect_output=inspect_output)
    result.attempts.append(first)
    if first.kind == "invalid":
        return result
    if first.kind == "pass":
        result.state = "passing"
        return result
    for _ in range(spec.get("retries", 0)):
        result.attempts.append(run_once(root, spec, inspect_output=inspect_output))
    kinds = {a.kind for a in result.attempts}
    result.state = "flaky" if "pass" in kinds else ("invalid" if kinds == {"invalid"} else "failing")
    return result


def run_sensitivity(root, check_id, spec):
    if "builtin" in spec and not all(builtin.select(root, spec["files"]).values()):
        return CheckResult(check_id, "invalid", [Attempt(2, 0, "invalid", "known-bad sample missing")])
    attempt = run_once(root, spec)
    state = {0: "insensitive", 1: "sensitive"}.get(attempt.code, "invalid") if attempt.kind != "invalid" else "invalid"
    return CheckResult(check_id, state, [attempt])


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


def verify_task(project, task_id, run_root=None, shared_cache=None):
    """Run every automated criterion of a task under `project.policy` and judge the outcome."""
    policy, task = project.policy, project.task(task_id)
    root = run_root or project.root
    v = TaskVerification(task_id)
    cache = {}

    def run(check_id, sensitivity=False):
        key = (check_id, sensitivity)
        if key not in cache:
            spec = policy.checks.get(check_id)
            if spec is None:
                cache[key] = CheckResult(check_id, "missing")
            else:
                shared_key = (str(Path(root).resolve()), check_id, sensitivity, digest(spec))
                if shared_cache is not None and shared_key in shared_cache:
                    raw_res = copy.deepcopy(shared_cache[shared_key])
                else:
                    raw_res = (run_sensitivity if sensitivity else run_check)(root, check_id, spec)
                    if shared_cache is not None:
                        shared_cache[shared_key] = copy.deepcopy(raw_res)
                cache[key] = raw_res
                if not sensitivity and cache[key].state in {"flaky", "invalid"}:
                    waiver, expired = policy.waiver(check_id, task_id, project.today)
                    if waiver and not expired:
                        cache[key].waiver = waiver
            v.results[f"{check_id}{' (sensitivity)' if sensitivity else ''}"] = cache[key].as_dict()
        return cache[key]

    for c in task.meta.get("acceptance", []) or []:
        if not isinstance(c, dict) or c.get("method") != "automated":
            continue
        cid, r = c.get("id"), run(c.get("check"))
        if r.state == "missing":
            v.problems.append(f"{cid}: check {c.get('check')} is not defined in the protected policy")
        elif r.state == "passing":
            pass
        elif r.waiver and isinstance(c.get("proves"), list) and "sequence" in c["proves"]:
            v.problems.append(f"{cid}: sequence check {r.check} must pass without a waiver")
        elif r.waiver:
            v.notes.append(f"{cid}: {r.state} check {r.check} accepted under waiver until "
                           f"{r.waiver['expires']} ({r.waiver['reason']}, approved by {r.waiver['approved_by']})")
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
            if s.state == "insensitive":
                v.problems.append(f"{cid}: sensitivity check {s.check} passed, so the test does not detect the known defect")
            elif s.state != "sensitive":
                v.problems.append(f"{cid}: sensitivity check {s.check} is {s.state}")
    return v
