"""Private, bounded diagnostics. Nothing here participates in an acceptance decision."""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
import time
from contextlib import contextmanager
from contextvars import ContextVar

from .records import ChimeraError, digest


LIMIT = 65536
_current = ContextVar("local_activity", default=None)


def _path(project, member):
    from . import planning
    from .local_work import state_dir

    if not member:
        return state_dir(project) / "_direct" / "activity.json"
    anchor = project.task(member).id
    path = planning.path(project, anchor)
    if path.is_file():
        anchor = project.task(min(planning.saved_plan(path)["tasks"])).id
    return state_dir(project) / anchor / "activity.json"


def _read(path):
    if path.resolve() != path or path.is_symlink():
        raise ValueError("redirected history")
    try:
        info = path.stat()
    except FileNotFoundError:
        return [], False
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("unsafe history")
    if info.st_size <= LIMIT:
        try:
            data = json.loads(path.read_bytes())
            seal = data.pop("seal")
            if digest(data) == seal and isinstance(data["events"], list) and type(data["partial"]) is bool:
                return data["events"], data["partial"]
        except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
            pass
    return [], True


def _append(path, event):
    rows, partial = _read(path)
    rows.append(event)
    while True:
        doc = dict(partial=partial, events=rows)
        payload = json.dumps(dict(doc, seal=digest(doc)), separators=(",", ":")).encode()
        if len(payload) <= LIMIT:
            break
        partial = True
        if len(rows) == 1:
            rows = [dict(event, checks=[], omitted=len(event["checks"]))]
            if not event["checks"]:
                return
            event = rows[0]
        else:
            del rows[:max(1, len(rows) // 8)]
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with handle:
            handle.write(payload)
        os.replace(handle.name, path)
    finally:
        if os.path.exists(handle.name):
            os.unlink(handle.name)


@contextmanager
def operation(project, action, ids, revision=None):
    """Record only identifiers, measured work and outcomes, never raw arguments or notes."""
    start = time.monotonic()
    if not re.fullmatch(r"[a-fA-F0-9]{7,64}", revision or ""):
        revision = None
    event = dict(action=action, tasks=[i for i in ids if i in project.records], start=time.time_ns() // 1_000_000,
                 revision=revision, outcome="blocked", checks=[])
    parent = _current.get()
    token = _current.set(event)
    try:
        yield event
    finally:
        _current.reset(token)
        event.update(end=time.time_ns() // 1_000_000, ms=round(1000 * (time.monotonic() - start)))
        if parent is not None:
            parent["child_ms"] = parent.get("child_ms", 0) + event["ms"]
        try:
            from .cli import _id_lock
            path = _path(project, ids[0] if ids else None)
            if path.parent.is_dir() and path.parent.resolve() == path.parent:
                with _id_lock(project.root, timeout=0.5, name=".activity.lock"):
                    _append(path, event)
        except (OSError, ValueError, ChimeraError, KeyError, TypeError, RecursionError, RuntimeError):
            pass  # Failure to save measurements must never change the result.


def mark(outcome=None, revision=None):
    event = _current.get()
    if event is not None:
        if outcome:
            event["outcome"] = outcome
        if revision:
            event["revision"] = revision


def measured(result, binding=None):
    event = _current.get()
    if event is None:
        return
    reason = result.execution.get("reason", "trial")
    if reason == "shared":
        # Reusing an already-launched command in this run adds no process launch,
        # but a failing goal qualification must remain visible in raw history.
        if result.state != "passing":
            for row in reversed(event["checks"]):
                if row["name"] == result.execution.get("source", result.check):
                    row["state"] = result.state
                    break
        return
    attempts = [] if reason == "unchanged" else result.attempts
    event["checks"].append(dict(name=result.check, reason=reason, state=result.state,
                                input=digest(binding)[:16] if binding else None,
                                attempts=len(attempts), ms=round(1000 * sum(a.seconds for a in attempts))))


def review_cost(project, data, tasks, reports):
    """Describe real launches. No new checks, estimates or authority from history."""
    from .fingerprint import request_checks

    names = request_checks(project.policy, tasks, data["integration"])
    controls = {c["sensitivity"] for task in tasks for c in task.meta.get("acceptance", []) if c.get("sensitivity")}
    fresh = {k for k in names if "command" in (spec := project.policy.checks[k])
             and (k in controls or spec.get("reusable") is not True)}
    if not fresh:
        return {}
    cost = {"check_cost": {"fresh_commands": len(fresh)}}
    if not reports:
        return cost
    try:
        scopes = {r.get("review_snapshot") for r in reports.values()}
        if len(scopes) != 1 or None in scopes:
            return cost
        events, _ = _read(_path(project, min(data["tasks"])))
        seen, other_files = set(), set()
        last = None
        for e in events:
            if (e["action"] not in ("finish", "collect") or e["outcome"] not in ("pending", "verified")
                    or not e["revision"] or set(e["tasks"]) != set(data["tasks"])):
                continue
            launches = {c["name"]: c["ms"] for c in e["checks"]
                        if c["name"] in fresh and c["attempts"] > 0
                        and type(c["ms"]) is int and c["ms"] >= 0}
            if e["revision"] not in scopes:
                other_files.update(launches)
            elif launches and type(e["ms"]) is int and e["ms"] >= 0:
                last = dict(last_finish_ms=e["ms"], slowest_fresh=max(launches.items(), key=lambda pair: pair[1]))
                repeated = seen.intersection(launches)
                if repeated:
                    last["repeat"] = max(sorted(repeated), key=launches.get)
                elif earlier := other_files.intersection(launches):
                    last["after_edit"] = max(sorted(earlier), key=launches.get)
                seen.update(launches)
        if last:
            cost["check_cost"].update(last)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, RuntimeError, AttributeError):
        pass
    return cost


def costliest_repeat(events):
    """Rank actual extra work, not potential savings. External inputs can still change."""
    seen, costs = {}, {}
    for event in events:
        if event["action"] not in ("finish", "collect") or not event.get("revision"):
            continue
        scope = event["revision"], tuple(sorted(event["tasks"]))
        # A retry inside one invocation is not a second decision to run the check.
        launched = {c["name"]: c for c in event["checks"]
                    if c["reason"] == "reuse_disabled" and c["attempts"] > 0}
        for name, check in launched.items():
            key = scope, name
            if key in seen:
                row = costs.setdefault(name, dict(check=name, runs=0, ms=0, changed=False))
                row["runs"] += 1
                row["ms"] += check["ms"]
                row["changed"] |= seen[key] != check["state"]
            seen[key] = check["state"]
    return max(costs.values(), key=lambda row: row["ms"], default=None)


def report(project, member):
    """Pure inspection, including when there are no events or history is damaged."""
    path = _path(project, member)
    try:
        events, partial = _read(path)
        checks = [c for event in events for c in event["checks"]]
        totals = dict(attempts=sum(c["attempts"] for c in checks),
                      reused=sum(c["reason"] == "unchanged" for c in checks),
                      decisions=sum(e["outcome"] in ("approved", "rejected") for e in events),
                      check_ms=sum(c["ms"] for c in checks),
                      operation_ms=sum(max(0, e["ms"] - e.get("child_ms", 0)) for e in events))
        repeat = costliest_repeat(events)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, RuntimeError, AttributeError):
        events, partial, totals, repeat = [], True, None, None
    print(json.dumps(dict(events=events, partial=partial, totals=totals, repeat=repeat,
                          host=dict(tokens=None, sessions=None, temporary_bytes=None)), separators=(",", ":")))
    return 0
