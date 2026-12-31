"""Local handoffs. A provider observation is evidence, never authority to send."""
from __future__ import annotations

import json
from pathlib import Path
import re

from . import local_work as work, planning
from .records import ChimeraError, is_text, matches_owns


def valid_path(task, name):
    return (is_text(name) and name.isprintable() and name == name.strip()
            and not any(ch in name for ch in "\\:*?[]")
            and not set(name.split("/")) & {"", ".", "..", ".git", ".chimera"}
            and matches_owns(name, task.links("owns")))


def identity(project, plan, tid, files):
    """The object must actually be present in the input inventory used by the checks."""
    name = plan.get("artifacts", {}).get(tid)
    if not name:
        return None
    path = project.root / name
    value = files.get(name, "")
    if (not valid_path(project.task(tid), name) or not re.fullmatch(r"[0-7]+:[0-9a-f]{64}", value)
            or path.resolve() != path or not path.is_file()):
        raise ChimeraError(f"{tid}: delivery artifact must be a visible regular file. Check {name}.")
    return value.split(":")[1]


def _observation(project, path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ChimeraError("use an absolute path to the live receipt, without links")
    actual = path.resolve()
    if actual.is_relative_to(project.root) and not actual.is_relative_to(project.root / ".chimera/local"):
        raise ChimeraError("keep the provider receipt outside project inputs")
    # Reject unsolicited fields instead of retaining arbitrary provider output.
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError
        return dict(items)

    try:
        with Path(path).open("rb") as f:
            raw = f.read(4097)
        data = json.loads(raw, object_pairs_hook=unique) if len(raw) <= 4096 else None
    except (ValueError, RecursionError):
        data = None
    if (not isinstance(data, dict) or set(data) != {"ref", "version", "sha256", "access", "behavior"}
            or not is_text(data["version"]) or not re.fullmatch(r"[\w.:@/+-]{1,160}", data["version"])
            or not is_text(data["ref"]) or not is_text(data["sha256"])
            or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"])
            or not all(type(data[k]) is bool for k in ("access", "behavior"))):
        raise ChimeraError("invalid delivery receipt. Supply only ref, version, sha256, access and behavior.")
    return data


def _siblings(project, task, files):
    pending = work.unverified_sibling_exemptions(project, task, files=files)
    if pending:
        shown = ", ".join(pending[:5]) + (f" (+{len(pending) - 5} more)" if len(pending) > 5 else "")
        raise ChimeraError(
            f"cannot deliver {task.id} while sibling-exempt path(s) remain unverified by a finished sibling: "
            f"{shown}. Finish the sibling tasks or verify an isolated release before sending.")


def hint(project, plan, files):
    """A combined finish or handoff already inspected the request. Do not repeat checks."""
    if not plan.get("destinations"):
        return
    try:
        for tid in plan["tasks"]:
            _siblings(project, project.task(tid), files)
        guard(project, "before")
    except (ChimeraError, OSError, ValueError) as exc:
        print(f"DELIVERY BLOCKED · {exc}")
        return
    for tid in plan["destinations"]:
        print(f"DELIVERY · status {tid} --delivery to check local eligibility. Confirm the target and permission.")


def guard(project, phase):
    if project.root.parent.parent.name == "releases":
        from . import candidate
        return candidate.guard(project, phase)
    return []


def _approved_files(project, task, data, snap, last):
    """Select the *original* reviewed release for a sealed file only, never for a new finish.

    The full saved inventory digest must match. A sibling may have edited its own files
    since acceptance. No current source, build or check inherits a pass from this view.
    """
    from . import candidate, review
    if not (data and data.get("artifacts", {}).get(task.id) and data.get("review")
            and "release" in data["routes"] and last and not last.get("sibling_exempt")
            and len(data["tasks"]) == 1 and not getattr(snap, "nested", ())):
        return snap
    if identity(project, data, task.id, snap) != last.get("artifact_sha256"):
        raise ChimeraError("delivery artifact changed since verification")
    current = review.task_status_files(project, data, snap)
    if work.digest(current) == last.get("review_snapshot"):
        return snap
    # A changed release input or a new unowned edit requires ordinary verification.
    # An owner is never evidence. The historical hash and identical output are both required.
    _, reports, _ = candidate._accepted(project, task.id)
    approved = candidate._inventory(project, data, reports, None)
    others = {r.path for r in project.records.values() if r.type == "task" and r.id != task.id}
    protected = (task.links("owns") + work._task_extra_patterns(task)
                 + list(project.record_globs) + ["chimera.yml", ".gitignore", ".gitattributes", ".chimera/**"])
    siblings = work._sibling_exemption_state(project, task)
    for name in work._changed_paths(approved, current):
        if name in others:
            continue
        if (matches_owns(name, protected) or not any(
                matches_owns(name, owned) and start.get(name) == approved.get(name)
                and (not done or (verified is not None and verified.get(name) == current.get(name)))
                for done, owned, start, verified in siblings)):
            raise ChimeraError("working files diverged from the reviewed release. Check " + name)
    return approved


def inspect(project, task, receipt=None, *, record=False):
    """The same complete-request and freshness rules apply before and after the effect."""
    target = task.meta.get("delivery")
    if task.status not in ({"accepted"} if record else {"accepted", "delivered"}) or (
            not isinstance(target, dict) or not is_text(target.get("ref"))):
        raise ChimeraError("delivery needs a verified, accepted task and a delivery.ref")
    snap = work.working_files(project)
    data = planning.checked(project, task.id)
    files = snap
    if data and task.id in data.get("artifacts", {}):
        path = work.state_dir(project) / task.id / "finish.json"
        files = _approved_files(project, task, data, snap, work.load(path) if path.is_file() else None)
    probes = {}
    last, fresh = work.finish_status(project, task, files=files, probes=probes)
    ids = " ".join(data["tasks"]) if data else task.id
    if last and last.get("environment_issue"):
        message = f"{last['environment_issue']}. Run finish {ids} before delivery."
        if "environment" not in last:
            message += (f" If it flags changed Chimera files after an intentional upgrade, check the upgrade, "
                        f'run start --restart {task.id} --reason "upgraded Chimera" for each flagged task, '
                        f"then finish {ids} and repeat any required result review.")
        raise ChimeraError(message)
    if last is None or last.get("result") != "verified" or not fresh:
        raise ChimeraError(f"delivery needs a fresh verified finish for {task.id}; run finish {ids}")
    # All runtime probes have already run for a single-file release. Compare the
    # live listing below, not the historical input inventory, after these probes.
    planning.require_complete(project, data, files, {task.id: (last, fresh)},
                              probes=probes if files is snap else None)
    if probes:
        now = work.working_files(project)
        if now != snap and (files is snap or _approved_files(project, task, data, now, last) != files):
            raise ChimeraError("files changed during environment checks. Verify again before delivery.")
    for tid in data["tasks"] if data else [task.id]:
        _siblings(project, project.task(tid), snap)
    info = dict(status=task.status, ref=target["ref"])
    if files is not snap:
        info["scope"] = "approved artifact only, later workspace edits excluded"
    artifact = identity(project, data or {}, task.id, snap)
    if artifact:
        if artifact != last.get("artifact_sha256"):
            raise ChimeraError("delivery artifact changed since verification")
        info.update(artifact=target["artifact"], sha256=artifact)
    elif "artifact" in target or receipt:
        raise ChimeraError("a receipt requires a planned delivery artifact")
    if record and artifact and not receipt:
        raise ChimeraError("inspect the destination, then record with --receipt FILE. Do not send again.")
    if not record:
        guard(project, "before")
    if receipt:
        if receipt["ref"] != info["ref"] or receipt["sha256"] != artifact:
            raise ChimeraError("live destination or artifact differs from the verified request")
        if not receipt["access"] or not receipt["behavior"]:
            raise ChimeraError("live access or behavior failed")
        info["version"] = receipt["version"]
    return info


def status(project, task, path):
    from .reuse import claim_lock
    with claim_lock(project, [task]) as current:
        info = inspect(current, current.task(task), _observation(current, path) if path else None)
    print(json.dumps(info, sort_keys=True))
    return 0


def record(project, task, path):
    receipt = _observation(project, path) if path else None
    # Keep the observation even when a late policy change prevents clean delivery.
    # This file is never read to authorize a later operation or replace a live check.
    if receipt:
        folder = work.state_dir(project) / task.id
        plan = work.load(folder / "plan.json")
        if receipt["ref"] == plan.get("destinations", {}).get(task.id) and task.id in plan.get("artifacts", {}):
            observed = folder / "delivery-observed.json"
            if not observed.exists() or work.load(observed) != receipt:
                work.save(observed, receipt)
    if not receipt and project.root.parent.parent.name == "releases":
        from .candidate import registered
        if registered(project.root):
            raise ChimeraError("plan an artifact and use a live receipt for isolated delivery")
    inspect(project, task, receipt, record=True)
    issues = guard(project, "after")
    if issues:
        raise ChimeraError("delivery needs reconciliation. Do not resend. " + " ".join(issues))
    if receipt:
        work.save(work.state_dir(project) / task.id / "delivery.json", receipt)
    return receipt


def archive(project, observation):
    from . import candidate
    from .records import Project

    try:
        # Keep a durable copy of the receipt before retiring any disposable bytes.
        kept = candidate.preserve(Project(project.root), observation)
        print(f"Handoff evidence: {kept}")
        print(f"After closing the copy, from the parent run scratch --released {project.root.parent.name}.")
    except (OSError, ValueError, ChimeraError) as exc:
        print(f"Keep the release copy for recovery. Do not resend. {exc}")
