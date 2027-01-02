"""Verification of local working files. The saved start is a baseline, never an identity."""
from __future__ import annotations

import copy
from dataclasses import dataclass
import datetime as dt
import errno
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from . import activity, board_reads, builtin, reuse
from .context import closure
from .fingerprint import environment, environment_difference, requirements, task_checks
from .gate import readiness
from .policy import Policy
from .records import (
    FINISHED,
    ID_RE,
    MACHINERY,
    PRUNE_DIRS,
    GitRef,
    ChimeraError,
    digest,
    find_drift,
    find_rule_drift,
    git,
    is_text,
    load_yaml,
    matches,
    matches_owns,
    parse,
    set_field,
)
from .verify import run_required, verify_task

_LINK_UNSUPPORTED = {
    getattr(errno, name)
    for name in ("EPERM", "EXDEV", "ENOTSUP", "EOPNOTSUPP", "EINVAL")
    if hasattr(errno, name)
}


def state_dir(project):
    return project.root / ".chimera" / "local" / "work"


def save(path, data, *, first=False):
    """Publish a complete file. Concurrent starts cannot replace the original."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, default=str)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        tmp = Path(f.name)
    try:
        tmp.write_text(payload, encoding="utf-8")
        if first:
            try:
                os.link(tmp, path)
            except FileExistsError:
                raise
            except (OSError, AttributeError) as exc:
                if isinstance(exc, OSError) and exc.errno not in _LINK_UNSUPPORTED:
                    raise
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
        else:
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _parse(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load(path, *, expand=True):
    """Read saved JSON. Do not change the result: a status board may share it."""
    reads = board_reads.active()
    data = reads.load(path, _parse) if reads else _parse(path)
    if expand and path.name == "start.json" and isinstance(data, dict) and (data.get("schema") == 3 or "inventory" in data):
        return _expand_start(path, data)
    return data


def _inventory_path(local, key):
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
        raise ChimeraError("invalid baseline inventory reference")
    path = local / "baselines" / (key + ".json")
    if path.resolve() != local.resolve() / "baselines" / path.name:
        raise ChimeraError("redirected baseline inventory")
    return path


def _expand_start(path, data):
    """Reconstruct exactly the files at this task's own start, including earlier status writes."""
    key = data.get("inventory")
    delta = data.get("task_files")
    name = _inventory_path(path.parents[2], key)
    reads = board_reads.active()
    cache = reads.inventories if reads else {}
    if name not in cache:
        try:
            base = _parse(name)
        except (OSError, ValueError) as exc:
            raise ChimeraError("missing or unreadable baseline inventory") from exc
        if not isinstance(base, dict) or digest(base) != key:
            raise ChimeraError("damaged baseline inventory")
        cache[name] = base
    base = cache[name]
    if (data.get("schema") != 3 or not isinstance(delta, dict) or base.keys() & delta.keys()
            or data.get("seal") != digest([key, delta])):
        raise ChimeraError("damaged baseline inventory")
    return dict(data, files={**base, **delta})


def _shared_inventory(project, files, tasks):
    # Share immutable inputs only. Each task records the exact plan member
    # files it saw, since earlier starts can already have changed their status.
    if len(tasks) < 2 or len(files) < (256 if len(tasks) == 2 else 64):
        return
    paths = {task.path for task in tasks}
    base = {p: h for p, h in files.items() if p not in paths}
    key = digest(base)
    path = _inventory_path(state_dir(project).parent, key)
    try:
        save(path, base, first=True)
    except FileExistsError:
        if _parse(path) != base:
            raise ChimeraError("conflicting baseline inventory")
    return key, paths


def _check_evidence(path, expected):
    """Local evidence isn't in the working tree. A check may still have disturbed it."""
    value = load(path) if path.is_file() and not path.is_symlink() else None
    if value is None or digest(value) != expected:
        raise ChimeraError(f"{path.parent.name}/{path.name} changed during verification. Verify again.")
    return value


def save_start(path, data, *, first):
    # Amendments change the contract, never the original files.
    if data.get("schema") == 3:
        data = {k: v for k, v in data.items() if k != "files"}
    save(path, data, first=first)


def _git_user(root):
    try:
        proc = subprocess.run(["git", "config", "user.name"], cwd=root, capture_output=True, text=True)
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except OSError:
        return ""


def _is_pruned(path_str):
    parts = Path(path_str).parts
    if len(parts) >= 2 and parts[0] == ".chimera" and parts[1] in {"chimera.py", "chimera_engine", "install.json"}:
        # The project's own checker is hashed (integrity checks) but never a deliverable.
        rest = parts[2:]
        return any(part in PRUNE_DIRS for part in rest) or parts[-1] == ".DS_Store"
    return any(part in PRUNE_DIRS for part in parts) or (bool(parts) and parts[-1] == ".DS_Store")


def _hash_path(root, name):
    path = root / name
    if path.is_symlink():
        return "link:" + os.readlink(path)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return f"{path.stat().st_mode:o}:{h.hexdigest()}"


class WorkingFiles(dict):
    """The visible file hashes and Git links in the same listing. Only files are copied."""


def working_files(project):
    board_reads.invalidate()
    files = WorkingFiles()
    names = project.source.files(["."])
    if reads := board_reads.active(project.root):
        reads.snapshot(names)
    files.nested = getattr(project.source, "nested", ())
    files.untracked = getattr(project.source, "untracked", None)
    for name in names:
        if _is_pruned(name):
            continue
        files[name] = _hash_path(project.root, name)
    # The checker itself is always hashed, even when an ignore rule hides .chimera/ from Git.
    runtime = project.root / ".chimera"
    for found in [runtime / "chimera.py", runtime / "install.json", *sorted((runtime / "chimera_engine").rglob("*"))]:
        if found.is_file() and not found.is_symlink():
            rel = found.relative_to(project.root).as_posix()
            if rel not in files and not _is_pruned(rel):
                files[rel] = _hash_path(project.root, rel)
    return files


def _selected_hashes(project, files, patterns):
    if not patterns:
        return {}
    out = {}
    for found in builtin.select(project.root, patterns).values():
        for f in found:
            out[f] = files[f] if f in files else _hash_path(project.root, f)
    return out


def evidence_hashes(project, files, criteria):
    patterns = [p for c in criteria for p in (c.get("evidence") or []) if is_text(p)]
    return _selected_hashes(project, files, patterns)


def _manual_covered_hashes(project, files, criteria):
    patterns = [p for c in criteria for p in (c.get("covers") or []) if is_text(p) and p not in {"*", "**"}]
    return _selected_hashes(project, files, patterns)


def _checked_inputs(project, files, task=None):
    """Return (checked_file_hashes, link_target_states) for all active checks (even under pruned or excluded dirs)."""
    names = set(project.policy.always)
    selected = set(task_checks(task)) if task else set()
    names.update(selected)
    matched = {}
    links = {}
    for name in sorted(names):
        spec = project.policy.checks.get(name)
        if not isinstance(spec, dict):
            continue
        if "builtin" in spec:
            for found in builtin.select(project.root, spec["files"]).values():
                for f in found:
                    matched[f] = files[f] if f in files else _hash_path(project.root, f)
                    if spec["builtin"] == "links":
                        links[f] = builtin.link_targets(project.root, f)
        else:
            covers = [pat for pat in (spec.get("covers") or []) if is_text(pat) and pat not in {"*", "**"}]
            matched.update(_selected_hashes(project, files, covers))
    if task is not None:
        manual = [
            item
            for item in (task.meta.get("acceptance") or [])
            if isinstance(item, dict) and item.get("method") == "manual"
        ]
        matched.update(evidence_hashes(project, files, manual))
        matched.update(_manual_covered_hashes(project, files, manual))
        owns = _task_scope_patterns(task)
        if owns and not is_legacy_start(project, task):
            saved_tests = []
            start_path = state_dir(project) / task.id / "start.json"
            if start_path.is_file():
                try:
                    saved_tests = list((load(start_path, expand=False).get("tests") or {}).keys())
                except (ChimeraError, OSError, ValueError):
                    saved_tests = []
            # The request, not the historical prerequisite, binds the broader workspace.
            keep = owns + _task_extra_patterns(task) + saved_tests
            keep += [p for k in selected for p in project.policy.checks.get(k, {}).get("files", ())]
            matched = {p: h for p, h in matched.items() if matches_owns(p, keep)}
            links = {p: v for p, v in links.items() if matches_owns(p, keep)}
    return matched, links


def is_legacy_start(project, task):
    """Return True if task was started under Chimera <=1.2.0 (start.json predates schema 2)."""
    if task is None:
        return False
    start_path = state_dir(project) / task.id / "start.json"
    if not start_path.is_file():
        return False
    try:
        saved = load(start_path, expand=False)
    except (ChimeraError, OSError, ValueError):
        return False
    return isinstance(saved, dict) and "schema" not in saved


def _task_scope_patterns(task):
    """Return explicit owns: patterns if declared on a task, else empty list."""
    if task is None:
        return []
    owns = task.meta.get("owns")
    if not isinstance(owns, list):
        return []
    return [p.strip() for p in owns if is_text(p)]


def _task_extra_patterns(task):
    """Return manual criterion covers/evidence patterns for a task."""
    extra = []
    if task is None:
        return extra
    for item in (task.meta.get("acceptance") or []):
        if isinstance(item, dict) and item.get("method") == "manual":
            extra.extend(p for p in (item.get("covers") or []) if is_text(p))
            extra.extend(p for p in (item.get("evidence") or []) if is_text(p))
    return extra


def _verified_snapshot_info(project, task):
    """Return (verified_files, sibling_exempt) if task is accepted/delivered with a verified finish.json."""
    if task is None or task.status not in {"accepted", "delivered"}:
        return None
    fp = state_dir(project) / task.id / "finish.json"
    if not fp.is_file():
        return None
    try:
        rep = load(fp)
    except (ChimeraError, OSError, ValueError):
        return None
    if isinstance(rep, dict) and rep.get("result") == "verified" and isinstance(rep.get("verified_files"), dict):
        sib_ex = rep.get("sibling_exempt")
        return rep["verified_files"], (sib_ex if isinstance(sib_ex, dict) else {})
    return None


def _sibling_exemption_state(project, task):
    """Return [(is_finished, owns_patterns, start_files, verified_files)] for started active/finished siblings."""
    if task is None:
        return []
    out = []
    for r in project.records.values():
        if r.type != "task" or r.id == task.id or r.status not in {"active", "verified", "accepted", "delivered"}:
            continue
        other_owns = _task_scope_patterns(r)
        if not other_owns:
            continue
        sp = state_dir(project) / r.id / "start.json"
        if not sp.is_file():
            continue
        try:
            saved = load(sp)
        except (ChimeraError, OSError, ValueError):
            continue
        saved_files = saved.get("files") if isinstance(saved, dict) else None
        if not isinstance(saved_files, dict):
            continue
        is_finished = r.status in {"accepted", "delivered"}
        frozen = (saved.get("contract") or {}).get("owns") if isinstance(saved.get("contract"), dict) else None
        if is_finished or "schema" in saved:
            if not isinstance(frozen, list):
                continue
            frozen_set = {p.strip() for p in frozen if is_text(p)}
            other_owns = [p for p in other_owns if p in frozen_set]
            if not other_owns:
                continue
        vinfo = _verified_snapshot_info(project, r) if is_finished else None
        vfiles = vinfo[0] if vinfo is not None else None
        out.append((is_finished, other_owns, saved_files, vfiles))
    return out


def _sibling_exempts(rel_path, files, siblings, *, accepted=False):
    """Return True if a sibling task legitimately accounts for rel_path's current state.

    - Active sibling: its owns: matches and its start.json differs from cur_hash (its finish will inspect it).
    - Finished sibling: its owns: matches, its start.json differs from cur_hash, AND its own verified_files
      differs from its start.json (proving its finish actually inspected rel_path as a change).
      - When checking an already-accepted/delivered task (accepted=True): that verified finish keeps it exempt.
      - When checking an active task (accepted=False): verified_files must also match cur_hash.
    """
    cur_hash = files.get(rel_path)
    for is_finished, sib_owns, sib_start, sib_verified in siblings:
        if not matches_owns(rel_path, sib_owns):
            continue
        if sib_start.get(rel_path) == cur_hash:
            continue
        if not is_finished:
            return True
        if sib_verified is None or sib_start.get(rel_path) == sib_verified.get(rel_path):
            continue
        if accepted or sib_verified.get(rel_path) == cur_hash:
            return True
    return False


def unverified_sibling_exemptions(project, task, files=None):
    """Return sibling-exempt paths on task that are NOT yet backed by a finished verified sibling."""
    vinfo = _verified_snapshot_info(project, task)
    if vinfo is None or not vinfo[1]:
        return []
    recorded = vinfo[1]
    siblings = _sibling_exemption_state(project, task)
    snap = files if files is not None else working_files(project)
    pending = []
    for p in sorted(recorded):
        backed = any(
            is_finished
            and sib_verified is not None
            and matches_owns(p, sib_owns)
            and sib_start.get(p) != snap.get(p)
            and sib_start.get(p) != sib_verified.get(p)
            and sib_verified.get(p) in (recorded.get(p), snap.get(p))
            for is_finished, sib_owns, sib_start, sib_verified in siblings
        )
        if not backed:
            pending.append(p)
    return pending


def _finish_changed(project, raw_changed, task, files):
    """Return (changed_for_checks, out_of_owns_files, sibling_exempt_map) during finish and freshness checks.

    - Accepted/delivered tasks with verified_files skip later out-of-owns edits EXCEPT paths that were
      previously waived through via sibling_exempt (which are re-verified against live siblings so
      cancelling or deleting that sibling revokes the exemption).
    - Active tasks exempt an out-of-owns file only if an active started sibling will verify it, or a
      finished sibling was accepted with the exact current file hash.
    - All other unowned deliverable edits stay in changed so coverage, drift, and rules catch them.
    """
    owns = _task_scope_patterns(task)
    if not owns or is_legacy_start(project, task):
        return set(raw_changed), [], {}
    knowledge = list(project.record_globs)
    controls = ["chimera.yml", ".gitignore", ".gitattributes"]
    allowed = owns + _task_extra_patterns(task)
    vinfo = _verified_snapshot_info(project, task)
    prev_sib_exempt = vinfo[1] if vinfo is not None else {}
    need_siblings = (vinfo is None) or bool(prev_sib_exempt)
    siblings = None if need_siblings else []
    out = set()
    out_of_owns = []
    sibling_exempt = {}
    for p in sorted(raw_changed):
        if (
            matches(p, controls + knowledge + project.policy.acceptance_tests)
            or matches_owns(p, allowed)
        ):
            out.add(p)
        elif matches(p, project.policy.artifacts_exclude):
            continue
        elif vinfo is not None and p not in prev_sib_exempt:
            continue
        else:
            if siblings is None:
                siblings = _sibling_exemption_state(project, task)
            if _sibling_exempts(p, files, siblings, accepted=vinfo is not None):
                sibling_exempt[p] = files.get(p)
                continue
            out.add(p)
            out_of_owns.append(p)
    return out, out_of_owns, sibling_exempt


def revision(project, files, task=None):
    # Exclude knowledge dirs and artifacts.exclude so unrelated docs or component updates
    # do not invalidate manual observations, while still hashing governing intent,
    # dependencies, declared evidence files, and explicit manual covers files.
    knowledge = list(project.record_globs)
    excluded = knowledge + project.policy.artifacts_exclude
    deliverables = {p: v for p, v in files.items() if not matches(p, excluded)}
    if task is None:
        return digest([None, deliverables])
    legacy = is_legacy_start(project, task)
    owns = _task_scope_patterns(task)
    if owns and not legacy:
        allowed = owns + _task_extra_patterns(task)
        deliverables = {p: v for p, v in deliverables.items() if matches_owns(p, allowed)}
    c = closure(project, task.id)
    sources = {
        i
        for item in (task.meta.get("acceptance") or [])
        if isinstance(item, dict)
        for i in (item.get("source") or [])
    }
    governing = {
        i: project.get(i).raw
        for i in c.full
        if i in sources or project.get(i).type in {"rule", "policy", "decision", "feature"}
    }
    deps = {
        dep: (project.records[dep].status if dep in project.records else None)
        for dep in task.links("depends_on")
    }
    if "delivered" in deps.values():
        # A delivery inside this request preserves the prerequisite's acceptance.
        # A dependency from another request still binds its exact status.
        path = state_dir(project) / task.id / "plan.json"
        if path.is_file():
            members = load(path)["tasks"]
            for dep in deps.keys() & members.keys():
                if deps[dep] == "delivered":
                    deps[dep] = "accepted"
    manual = [
        item
        for item in (task.meta.get("acceptance") or [])
        if isinstance(item, dict) and item.get("method") == "manual"
    ]
    evidence = evidence_hashes(project, files, manual)
    manual_covered = _manual_covered_hashes(project, files, manual)
    return digest([task.contract(include_owns=not legacy), deliverables, governing, deps, evidence, manual_covered])


def task_revision_tag(project, task, files=None):
    """Short 12-char revision tag for binding Verifier observations."""
    return revision(project, files if files is not None else working_files(project), task)[:12]


@dataclass
class _Assessment:
    """One assessment per task and snapshot. Never reuse across a write or a command."""
    version: str
    checked: dict
    links: dict
    errors: list
    warnings: list
    fingerprint: str = ""
    saved: dict | None = None
    changes: tuple = ()
    start_problems: tuple = ()
    drift: tuple = ()
    rules: tuple = ()
    plan: dict | None = None
    documents: tuple = ()


def _assess(project, files, task=None, *, issues=None, pending=(), dependency=False):
    # A caller reading one snapshot can share project validation. Task errors stay local.
    errors, warnings = project.issues() if issues is None else issues
    a = _Assessment(revision(project, files, task), *_checked_inputs(project, files, task),
                    list(errors), list(warnings))
    policy = project.policy
    settings = {"checks": policy.checks, "always": policy.always, "waivers": policy.waivers}
    if policy.component_paths:
        settings["component_paths"] = policy.component_paths
    if any(spec.get("parallel_safe") for spec in policy.checks.values()):
        settings["check_workers"] = policy.check_workers
    payload = [a.version, a.checked, a.links, a.errors]
    if task is None:
        a.fingerprint = digest([*payload, settings])
        return a
    path = state_dir(project) / task.id / "start.json"
    ready = readiness(project, project, task, policy, local=True, pending=pending)
    if path.is_file():
        a.saved = load(path)
        a.changes = _changes_since_start(project, task, files, a.saved)
        changed, outside, _ = a.changes
        if not (a.errors or ready):
            now = baseline(project, task, files, legacy="schema" not in a.saved)
            if dependency and a.saved.get("plan") and task.status == "accepted":
                # A subsequent unrelated exclusion does not reopen a completed
                # prerequisite. Its owned bytes and frozen contract still have to match.
                from . import planning
                if planning.has_receipt(project, load(path.with_name("plan.json"))):
                    now["excluded"] = a.saved.get("excluded", [])
            a.start_problems = compare_start(a.saved, now)
    else:
        changed, outside = set(), []
        a.start_problems = ["missing start"]
    reconciled = sorted(task.links("reconciled"))
    a.drift = find_drift(project, changed, reconciled)
    a.rules = find_rule_drift(project, changed, (a.saved or {}).get("records", {}), reconciled, task=task)
    payload.extend([ready, a.start_problems, settings, reconciled, a.drift])
    if a.saved and a.saved.get("plan"):
        from . import documentation
        a.plan = load(path.with_name("plan.json"))
        if "documents" in a.plan:
            a.documents = documentation.evidence(project, task, files, changed, a.plan)
            payload.append(a.documents)
    if a.rules:
        payload.append([r.id for r, _ in a.rules])
    if outside:
        payload.append(outside)
    a.fingerprint = digest(payload)
    a.errors.extend(ready)
    return a


def finish_status(project, task, *, files=None, probes=None, dependency=False, issues=None):
    path = state_dir(project) / task.id / "finish.json"
    if not path.exists():
        return None, False
    last = load(path)
    if task.status == "active" and last.get("result") == "verified":
        # A blocked finish or interrupted acceptance leaves the last pass as history.
        return last, False
    snap = files if files is not None else working_files(project)
    assessment = _assess(project, snap, task, issues=issues, dependency=dependency)
    if assessment.plan and reuse.incomplete(project, assessment.plan).exists():
        return last, False
    expected = assessment.fingerprint
    recorded = last.get("finish_fingerprint", last.get("revision"))
    fresh = recorded == expected and last.get("observations") == observation_signature(path.parent)
    if fresh and not dependency:
        if not reuse.current(project, assessment.plan, snap, last):
            return last, False
        current = environment(project.policy, project.root, task, integration=last.get("integration"), probes=probes)
        reason = environment_difference(last.get("environment"), current, passive=probes is None)
        if reason:
            return dict(last, environment_issue=reason), False
    return last, fresh


def baseline(project, task, files, *, legacy=False):
    policy = project.policy
    required = closure(project, task.id)
    checks = set(task_checks(task)).union(policy.always)
    data = {
        "policy": policy.guard(start=True),
        "excluded": policy.artifacts_exclude,
        "contract": task.contract(include_owns=not legacy),
        "records": {i: project.get(i).raw for i in required.full},
        "checks": {i: policy.checks.get(i) for i in sorted(checks)},
        "always": policy.always,
        "tests": {p: h for p, h in files.items() if matches(p, policy.acceptance_tests)},
        "files": files,
    }
    if required := requirements(policy):
        data["environment"] = required
    if not legacy:
        data["schema"] = 2
    return data


def _ensure_active_status(project, task):
    """Repair task status to active when start.json exists from an interrupted start."""
    if task.status not in (FINISHED | {"active", "verified"}):
        set_field(project.root / task.path, "status", "active")
        return True
    return False



_TEMPLATE_FIELDS = ("title", "summary", "outcome")
_TEMPLATE_TOKENS = {"REPLACE-WITH-RULE-OR-FEATURE-ID", "REPLACE-WITH-PROJECT-CHECK"}
_TASK_NOTES_LINE = "Free text: plan, progress and findings. Not part of the contract."


def _template_placeholders(project):
    """Sentences copied verbatim from the record templates (they mean 'not filled in yet')."""
    from .records import FRONT
    out = set(_TEMPLATE_TOKENS)
    folder = project.root / project.policy.skills_root / "assets" / "templates"
    for tpl in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        m = FRONT.match(tpl.read_text(encoding="utf-8"))
        if not m:
            continue
        try:
            meta, body = load_yaml(m.group(1), str(tpl)), m.group(2)
        except ChimeraError:
            continue
        if not isinstance(meta, dict):
            continue
        for key in _TEMPLATE_FIELDS:
            if is_text(meta.get(key)):
                out.add(meta[key].strip())
        for c in meta.get("acceptance") or []:
            if isinstance(c, dict) and is_text(c.get("expect")):
                out.add(c["expect"].strip())
        for line in body.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and line != _TASK_NOTES_LINE:
                out.add(line)
    return out


def placeholder_issues(project, task):
    """Template text left in a task or in the records it relies on blocks `start`."""
    placeholders = _template_placeholders(project)

    def bad(value):
        if not is_text(value):
            return False
        return value.strip() in placeholders

    issues = []
    for key in ("title", "summary", "outcome"):
        if bad(task.meta.get(key)):
            issues.append(f"{task.id}: {key} is still template text ({_short(task.meta[key], 60)})")
    for c in task.meta.get("acceptance") or []:
        if not isinstance(c, dict):
            continue
        for key in ("expect", "check"):
            if bad(c.get(key)):
                issues.append(f"{task.id}/{c.get('id')}: {key} is still template text")
        for src in c.get("source") or []:
            if bad(str(src)):
                issues.append(f"{task.id}/{c.get('id')}: source is still template text")
    for rid in sorted(set(task.links("implements")) | set(task.links("constrained_by"))):
        rec = project.records.get(rid)
        if rec is None or rec.type == "task":
            continue
        filled = [ln.strip() for ln in rec.body.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        leftovers = [ln for ln in filled if bad(ln)]
        if bad(rec.summary) or leftovers:
            what = leftovers[0] if leftovers else rec.summary
            issues.append(f"{rid}: still contains template text ({_short(what, 60)}); write the real content before start")
    return issues


def _announced_path(project):
    return project.root / ".chimera" / "local" / "announced.json"


def _load_announced(project):
    try:
        data = json.loads(_announced_path(project).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def unannounced_records(project, task):
    """Governing records this task relies on that no earlier Tell-the-user line has shown the user."""
    seen = _load_announced(project)
    fresh = []
    for rid in sorted(closure(project, task.id).full):
        rec = project.records.get(rid)
        if rec is not None and rec.type != "task" and seen.get(rid) != digest(rec.raw):
            fresh.append(rec)
    return fresh


def _mark_announced(project, records):
    try:
        seen = _load_announced(project)
        seen.update({r.id: digest(r.raw) for r in records})
        save(_announced_path(project), seen, first=False)
    except (OSError, ValueError, ChimeraError):
        pass  # an announcement must never fail a start


def _tell_start(project, task, text):
    """Keep new governing records visible. A plan already printed the task and criteria."""
    try:
        fresh = unannounced_records(project, task)
    except Exception:  # noqa: BLE001 - announcing must never break an otherwise valid start
        fresh = []
    if fresh:
        names = ", ".join(f"{r.id} \"{_short(r.meta.get('title') or r.id, 50)}\" ({r.status})" for r in fresh)
        if text:
            text += (f" It relies on records you haven't been shown yet: {names}; "
                     "check that they say what you want.")
        else:
            print(f"{task.id} governing records: {names}")
    if text:
        tell_user(text)
    if fresh:
        _mark_announced(project, fresh)


def _changed_paths(before, after):
    return sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))


def record_verifier_brief(project, task):
    """`brief --role verifier` leaves a marker that `observe` requires for verifier criteria."""
    folder = state_dir(project) / task.id
    if not (folder / "start.json").is_file():
        return None
    files = working_files(project)
    rev = revision(project, files, task)
    save(folder / "verifier-brief.json",
         {"revision": rev, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "files": files},
         first=False)
    return rev


def checker_integrity_paths(project):
    return [*MACHINERY, "tools/chimera.py", "engine/chimera_engine/**",
            f"{project.policy.skills_root}/**", ".claude/skills/chimera/**"]


def _checker_files(project, files):
    pats = checker_integrity_paths(project)
    return {p: h for p, h in files.items() if matches(p, pats)}


def _late_check_scripts(project, task, saved_files, files, policy):
    """Command-check script files that did not exist (or differed) when the task started."""
    names = set(task_checks(task)) | set(policy.always)
    late = []
    for name in sorted(names):
        spec = policy.checks.get(name) or {}
        for arg in spec.get("command") or []:
            if not isinstance(arg, str):
                continue
            rel = arg.replace("\\", "/")
            while rel.startswith("./"):
                rel = rel[2:]
            if rel in files and saved_files.get(rel) != files.get(rel) and rel not in late:
                late.append(rel)
    return late


def tell_user(text, *, stderr=False):
    """Print one deterministic user-facing milestone line (read even when SKILL.md is skimmed)."""
    import sys
    print(f"Tell the user: {text}", file=sys.stderr if stderr else sys.stdout)


def _short(text, limit=140):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def task_plan_summary(task):
    """One line naming a task, its owned files, and its acceptance criteria."""
    owns = task.meta.get("owns") or []
    owns_txt = ", ".join(str(o) for o in owns) if isinstance(owns, list) and owns else "(no owns: declared)"
    crit = []
    for c in task.meta.get("acceptance") or []:
        if isinstance(c, dict) and c.get("id"):
            crit.append(f"{c['id']} ({_short(c.get('expect'), 110)})")
    crit_txt = "; ".join(crit) if crit else "no acceptance criteria yet"
    return f"{task.id} \"{task.meta.get('title') or task.id}\" — owns {owns_txt}; success = {crit_txt}"


def start(project, task_id, *, restart=False, reason=None, files=None, inventory=None):
    with activity.operation(project, "restart" if restart else "start", [task_id]) as event:
        rc = _start(project, task_id, restart=restart, reason=reason, files=files, inventory=inventory)
        event["outcome"] = "started"
        return rc


def _start(project, task_id, *, restart=False, reason=None, files=None, inventory=None):
    task = project.task(task_id)
    if task.status in FINISHED:
        raise ChimeraError(f"{task.id} is {task.status}. Create a task for new work.")
    path = state_dir(project) / task.id / "start.json"
    if path.exists() and not restart:
        from . import planning
        planning.checked(project, task.id)
        if _ensure_active_status(project, task):
            print(f"Start already saved for {task.id}; repaired task status to active. The original requirements still apply.")
        else:
            print(f"Start already saved for {task.id}. The original requirements still apply.")
        return 0
    if restart and not is_text(reason):
        raise ChimeraError("--restart requires --reason explaining why the baseline changed")
    snap = files if files is not None else working_files(project)
    errors, warnings = project.issues()
    errors += readiness(project, project, task, project.policy, local=True, check_stale_deps=True, files=snap)
    errors += placeholder_issues(project, task)
    missing = set(project.policy.always) - project.policy.checks.keys()
    errors.extend(f"undefined required check {name}" for name in sorted(missing))
    if errors:
        raise ChimeraError("cannot start: " + "\n".join(errors))
    for w in warnings:
        if w.startswith(f"{task.id}:"):
            print(f"WARN  {w}")
    from . import planning
    plan = planning.checked(project, task.id, starting=snap)
    saved = baseline(project, task, snap)
    if plan:
        saved["plan"] = digest(plan)
        if ("bug" in plan["routes"] and project.policy.code_requires_command_check
                and any("regression" in c.get("proves", []) for c in task.meta["acceptance"])):
            from . import regression
            saved["regression"] = True
            if not path.exists():
                regression.capture(project, task, snap, path.parent)
        if "refactor" in plan["routes"] and not path.exists():
            from .regression import capture_tests
            capture_tests(project, task, snap, path.parent)
    if restart and path.exists():
        old = load(path)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        save(path.parent / "restarts" / f"{stamp}.json", old, first=False)
        changes = compare_start(old, saved)
        old_checker = old.get("checker_files")
        if old_checker is None:
            old_checker = _checker_files(project, old.get("files") or {})
        moved_checker = _changed_paths(old_checker, _checker_files(project, snap))
        if moved_checker:
            changes.append("Chimera checker/skill files re-baselined: " + ", ".join(moved_checker[:5])
                           + (f" (+{len(moved_checker) - 5} more)" if len(moved_checker) > 5 else ""))
        # Preserve the original file snapshot from the first start so earlier deliverable
        # changes still require coverage and drift reconciliation after a restart.
        saved["files"] = old["files"]
        # The checker baseline is refreshed on restart (e.g. after `init --upgrade`); the reason is recorded.
        saved["checker_files"] = _checker_files(project, snap)
        (path.parent / "verifier-brief.json").unlink(missing_ok=True)
        saved["restarts"] = [
            *old.get("restarts", []),
            {"at": stamp, "reason": reason.strip(), "changes": changes},
        ]
        save(path, saved, first=False)
        set_field(project.root / task.path, "status", "active")
        print(f"Restarted {task.id}. Archived previous requirements and recorded reason.")
        change_txt = "; ".join(changes) if changes else "no contract or check changes"
        _tell_start(project, project.task(task.id),
                    f"restarted {task.id} because {_short(reason, 120)} — what changed: {_short(change_txt, 220)}; "
                    f"current plan: {task_plan_summary(project.task(task.id))}.")
        return 0
    # The original checker is already in files. Restarts and upgrades store an
    # explicit override only when their checker baseline can differ.
    if not inventory and plan and len(plan["tasks"]) > 1:
        inventory = _shared_inventory(project, snap, [project.task(t) for t in plan["tasks"]])
    if inventory:
        key, paths = inventory
        delta = {p: snap[p] for p in paths if p in snap}
        saved.update(schema=3, inventory=key, task_files=delta, seal=digest([key, delta]))
    try:
        save_start(path, saved, first=True)
    except FileExistsError:
        _ensure_active_status(project, task)
        print(f"Start already saved for {task.id}.")
        return 0
    set_field(project.root / task.path, "status", "active")
    print(f"Started {task.id}" if plan else f"Started {task.id}. Saved the local requirements.")
    _tell_start(project, task, None if plan else f"starting {task_plan_summary(task)}.")
    return 0


def compare_start(saved, now):
    problems = []
    if "policy" in saved and (saved["policy"] != now["policy"] or set(now["excluded"]) - set(saved["excluded"])):
        problems.append("verification policy changed since start")
    before, after = saved["contract"], now["contract"]
    legacy_no_owns = "schema" not in saved and "owns" not in before
    for field in dict.fromkeys(list(before) + list(after)):
        if field in {"mode", "acceptance"}:
            continue
        if field == "owns" and legacy_no_owns:
            continue
        if before.get(field) != after.get(field):
            problems.append(f"original contract changed: {field}")
    rigor = ["lightweight", "standard", "rigorous"]
    if rigor.index(after["mode"] or "standard") < rigor.index(before["mode"] or "standard"):
        problems.append("rigor is lower than at start")
    current = {c["id"]: c for c in after["acceptance"]}
    for c in before["acceptance"]:
        if current.get(c["id"]) != c:
            problems.append(f"original criterion changed or removed: {c['id']}")
    sources = {i for c in before["acceptance"] for i in c.get("source", [])}
    for record_id, raw in saved["records"].items():
        if now["records"].get(record_id) == raw:
            continue
        record = parse(record_id, raw)
        if record_id in sources or record.type in {"rule", "policy", "decision", "feature"}:
            problems.append(f"governing record changed or removed since start: {record_id}")
    for key, label in (("checks", "check definition"), ("tests", "acceptance test"),
                       ("environment", "environment requirement")):
        for name, value in saved.get(key, {}).items():
            if now.get(key, {}).get(name) != value:
                problems.append(f"{label} changed or removed since start: {name}")
    for name in sorted(set(saved["always"]) - set(now["always"])):
        problems.append(f"required project check removed: {name}")
    return problems


def start_many(project, task_ids, *, restart=False, reason=None):
    """Start one or more tasks atomically against a single working-tree snapshot."""
    unique_ids = list(dict.fromkeys(task_ids))
    if len(unique_ids) == 1:
        return start(project, unique_ids[0], restart=restart, reason=reason)
    if restart and not is_text(reason):
        raise ChimeraError("--restart requires --reason explaining why the baseline changed")
    tasks = [project.task(tid) for tid in unique_ids]
    snap = working_files(project)
    from . import planning
    for task in tasks:
        planning.checked(project, task.id, starting=snap)
    # Pre-validate every task before mutating any file so batch start is atomic.
    base_errors, _ = project.issues()
    missing = set(project.policy.always) - project.policy.checks.keys()
    base_errors.extend(f"undefined required check {name}" for name in sorted(missing))
    all_errors = list(base_errors)
    for task in tasks:
        path = state_dir(project) / task.id / "start.json"
        if task.status in FINISHED:
            all_errors.append(f"{task.id} is {task.status}. Create a task for new work.")
            continue
        if path.exists() and not restart:
            continue
        t_errors = readiness(
            project, project, task, project.policy, local=True, check_stale_deps=True, files=snap
        ) + placeholder_issues(project, task)
        all_errors.extend(f"{task.id}: {msg}" for msg in t_errors)
    if all_errors:
        raise ChimeraError("cannot start wave:\n" + "\n".join(all_errors))
    new = sum(not (state_dir(project) / t.id / "start.json").exists() for t in tasks)
    inventory = _shared_inventory(project, snap, tasks) if new > 1 else None
    rc = 0
    for tid in unique_ids:
        rc = max(rc, start(project, tid, restart=restart, reason=reason, files=snap, inventory=inventory))
        tpath = project.task(tid).path
        snap[tpath] = _hash_path(project.root, tpath)
    return rc


def observe(project, task_id, criterion, result, note, *, by=None, tested_revision=None):
    task = project.task(task_id)
    folder = state_dir(project) / task.id
    if not ID_RE.fullmatch(criterion):
        raise ChimeraError("invalid criterion ID")
    if not (folder / "start.json").is_file():
        raise ChimeraError(f"start {task.id} before recording observations")
    if (folder / "plan.json").exists():
        from . import planning
        planning.checked(project, task.id)
    from . import parallel_run
    run = parallel_run.load_run(project.root)
    if run and run.get("status") != "landed" and task.id in (run.get("tasks") or {}):
        raise ChimeraError(
            f"{task.id} is staged in unlanded run {run['run_id']}; "
            "run `python3 .chimera/chimera.py land` before verifying and observing so the tested revision matches the working tree"
        )
    matched = [
        c
        for c in (task.meta.get("acceptance") or [])
        if isinstance(c, dict) and c.get("id") == criterion and c.get("method") == "manual"
    ]
    if not matched:
        raise ChimeraError(f"{criterion} is not a manual criterion of {task.id}")
    if not is_text(note):
        raise ChimeraError("describe the actual observation")
    observer = by.strip() if is_text(by) else (os.environ.get("CHIMERA_PRINCIPAL") or _git_user(project.root) or "unspecified")

    def _criterion_roles(c):
        raw = c.get("role")
        items = raw if isinstance(raw, list) else [raw]
        return {str(r).strip().lower() for r in items if r is not None and str(r).strip()}

    # 1.3.7: independent verification is the default. Only an explicit human sign-off role
    # (product-owner, the contract role, or a configured acceptance human_role) opts out;
    # empty, unknown, or builder-ish roles still require a Verifier.
    policy = project.policy
    human_roles = {"product-owner", str(policy.contract_role).strip().lower()}
    for rules in (policy.acceptance or {}).values():
        if isinstance(rules, dict) and is_text(rules.get("human_role")):
            human_roles.add(rules["human_role"].strip().lower())
    obs_tokens = set(re.findall(r"[a-z0-9]+", observer.casefold()))
    forbidden_roles = {"lead", "builder", "engineer", "author", "self"}
    requires_verifier = any(
        "verifier" in _criterion_roles(c) or not (_criterion_roles(c) & human_roles) for c in matched
    )
    if not requires_verifier:
        # Human sign-off: the building agent must not record it under its own or a model/harness name.
        agent_names = {"codex", "claude", "gpt", "gemini", "opus", "sonnet", "haiku", "fable",
                       "antigravity", "agent", "assistant", "ai", "llm", "unspecified"}
        if obs_tokens & (forbidden_roles | agent_names):
            raise ChimeraError(
                f"{criterion} is a human sign-off ({', '.join(sorted(set().union(*map(_criterion_roles, matched))))}); "
                f"record it with `--by <person's name>` only after that person actually judged it. "
                f"Agents and builders cannot sign off for the user — ask the user, or use role: verifier and a fresh Verifier."
            )
    if requires_verifier:
        if tested_revision is None:
            raise ChimeraError(
                f"{criterion} requires an independent Verifier (role: verifier, the default for manual criteria); pass --revision <rev> "
                f"from `brief {task.id} --role verifier` or `status {task.id}`"
            )
        if not is_text(by):
            raise ChimeraError(
                f"{criterion} requires an independent Verifier (role: verifier, the default for manual criteria); pass explicit "
                f"`--by verifier --revision <rev>` (or a verifier/reviewer attribution). "
                f"For a criterion the user signs off personally, set `role: product-owner` on it."
            )
        marker_path = folder / "verifier-brief.json"
        if not marker_path.is_file():
            raise ChimeraError(
                f"{criterion} needs an independent Verifier: run `brief {task.id} --role verifier`, hand its output "
                f"to a fresh Verifier subagent, and let that Verifier record the result with the command in the brief."
            )
        verifier_principals = {
            name.casefold()
            for name, info in (project.policy.principals or {}).items()
            if isinstance(info, dict) and "verifier" in {str(r).lower() for r in (info.get("roles") or [])}
        }
        has_verifier_tag = bool(obs_tokens & {"verifier", "reviewer"})
        is_verifier_principal = observer.casefold() in verifier_principals
        if (obs_tokens & forbidden_roles) or not (has_verifier_tag or is_verifier_principal):
            raise ChimeraError(
                f"{criterion} requires an independent Verifier (role: verifier, the default for manual criteria); Lead/builders must not self-certify. "
                f"Run `brief {task.id} --role verifier`, spawn a fresh Verifier subagent, and record with "
                f"`--by verifier --revision <rev>` (or `--by \"Name (verifier)\"` / a configured verifier principal)."
            )
        marker_rev = str(load(marker_path).get("revision") or "")
        if tested_revision is not None and not marker_rev.lower().startswith(tested_revision.strip().lower()):
            raise ChimeraError(
                f"{criterion}: the Verifier brief was generated at rev {marker_rev[:12]}, not {tested_revision}. "
                f"Run `brief {task.id} --role verifier` again for the files being tested and re-run the trial."
            )
    at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    files = working_files(project)
    current_rev = revision(project, files, task)
    if tested_revision is not None:
        wanted = tested_revision.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{7,64}", wanted):
            raise ChimeraError("--revision must be a 7-64 character hexadecimal prefix from brief/status")
        if not current_rev.lower().startswith(wanted):
            marker = folder / "verifier-brief.json"
            base = load(marker) if marker.is_file() else (load(folder / "start.json") if (folder / "start.json").is_file() else {})
            moved = [p for p in _changed_paths(base.get("files") or {}, files) if not p.startswith(".chimera/local/")]
            shown = ", ".join(moved[:8]) + (f" (+{len(moved) - 8} more)" if len(moved) > 8 else "")
            since = "the Verifier brief" if marker.is_file() else "start"
            raise ChimeraError(
                f"files or requirements changed since tested revision {tested_revision} "
                f"(current: {current_rev[:12]}); re-test the current revision before recording observation. "
                + (f"Changed since {since}: {shown}." if moved else
                   f"No file changed since {since}; the task or its records changed — compare `status {task.id}`.")
            )
    save(
        folder / "observations" / f"{criterion}.json",
        {
            "result": result,
            "note": note,
            "by": observer,
            "at": at,
            "revision": current_rev,
            "evidence": evidence_hashes(project, files, matched),
        },
    )
    if task.status == "accepted":
        set_field(project.root / task.path, "status", "active")
    print(f"Recorded {result} for {task.id}/{criterion} (by {observer}, rev {current_rev[:12]}, at {at}).")
    tell_user(f"{task.id}/{criterion} recorded {result.upper()} by {observer} at rev {current_rev[:12]} — {_short(note, 160)}")
    return 0


def test_paths(policy, names):
    return {p for p in names if matches(p, policy.acceptance_tests) or "tests" in Path(p).parts
            or Path(p).stem.startswith("test_") or Path(p).stem.endswith(("_test", ".test", ".spec"))}


def save_test_baseline(project, files=None):
    if project.policy.code_requires_command_check:
        names = test_paths(project.policy, files if files is not None else project.source.files(["."]))
        save(state_dir(project).parent / "test-inputs.json",
             {p: files[p] if files is not None else _hash_path(project.root, p) for p in names if not _is_pruned(p)})


def direct_changes(project, files):
    if not project.source.git:
        return set(files), False
    try:
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=project.root, capture_output=True)
    except OSError:
        return set(files), False
    if head.returncode:
        return set(files), False
    revision = head.stdout.decode("ascii").strip()
    tracked = git(project.root, "diff", "--relative", "--no-renames", "--name-only", "-z", revision, "--", ".")
    new = getattr(files, "untracked", None)
    if new is None:
        new = git(project.root, "ls-files", "--others", "--exclude-standard", "-z", "--", ".").split("\0")
    return {p for p in set(tracked.split("\0")).union(new) if p and not _is_pruned(p)}, revision


def manual_result(project, task, c, version, files):
    path = state_dir(project) / task.id / "observations" / f"{c['id']}.json"
    if not path.exists():
        return "unverified", "observation required: " + c["expect"]
    observed = load(path)
    if observed.get("revision") != version:
        return "unverified", "files or requirements changed after the observation"
    if "evidence" in observed and observed["evidence"] != evidence_hashes(project, files, [c]):
        return "unverified", "evidence files changed after the observation"
    if observed["result"] == "fail":
        return "failed", observed["note"]
    for pattern, found in builtin.select(project.root, c.get("evidence", [])).items():
        if not found or not any(not (project.root / f).is_symlink() and (project.root / f).stat().st_size for f in found):
            return "unverified", f"missing evidence: {pattern}"
    who = observed.get("by", "unspecified")
    when = observed.get("at")
    stamp = f" (by {who}" + (f" at {when})" if when else ")")
    return "observed", f"{observed['note']}{stamp}"


def pending_tasks(project):
    pending = []
    for path in sorted(state_dir(project).glob("*/start.json")):
        task_id = path.parent.name
        task = project.records.get(task_id)
        if task is None or task.type != "task" or task.status in {"cancelled", "delivered"}:
            continue
        report = path.with_name("finish.json")
        if not report.exists() or load(report)["result"] != "verified" or task.status == "active":
            pending.append(task_id)
    return pending


def _changes_since_start(project, task, files, saved):
    return _finish_changed(project, _changed_paths(saved["files"], files), task, files)


def _verification_project(project, task, saved):
    # Preserve the frozen definitions and run additional checks against the same working files.
    verifying = copy.copy(project)
    verifying.policy = copy.copy(project.policy)
    verifying.policy.checks = {**project.policy.checks, **saved["checks"]}
    verifying.policy.always = list(dict.fromkeys(saved["always"] + project.policy.always))
    verifying.records = dict(project.records)
    for record_id, raw in saved["records"].items():
        verifying.records[record_id] = parse(record_id, raw)
    original = {c["id"]: c for c in saved["contract"]["acceptance"]}
    current = task.meta.get("acceptance") or []
    extra = [c for c in current if isinstance(c, dict) and c.get("id") not in original]
    active = copy.copy(task)
    active.meta = {**task.meta, "acceptance": [*original.values(), *extra]}
    verifying.records[task.id] = active
    return verifying


def direct_policy(project, changed):
    if not project.source.git or "chimera.yml" not in changed:
        return project.policy, []
    raw = GitRef(project.root, "HEAD").read("chimera.yml")
    if raw is None:
        return project.policy, []
    old = Policy(load_yaml(raw, "committed chimera.yml"))
    policy = copy.copy(project.policy)
    policy.checks = dict(policy.checks)
    policy.always = list(dict.fromkeys(old.always + policy.always))
    policy.component_paths = old.component_paths + policy.component_paths
    errors = []
    if old.guard() != project.policy.guard() or requirements(old) != requirements(project.policy):
        errors.append("verification policy changed relative to HEAD. Restore it or review the policy change separately.")
    for name in old.always:
        if name not in project.policy.always or policy.checks.get(name) != old.checks.get(name):
            errors.append(f"original project check changed or removed: {name}")
        policy.checks[name] = old.checks.get(name)
    return policy, errors


def observation_signature(folder):
    return digest({p.name: load(p) for p in sorted((folder / "observations").glob("*.json"))})


def coverage(root, spec):
    """Return (exact_files, patterns) covered by a passing check."""
    if "builtin" in spec:
        selected = builtin.select(root, spec["files"])
        return {f for found in selected.values() for f in found}, []
    if "covers" in spec:
        return set(), list(spec["covers"])
    return set(), []


def _failure_history(previous, results, version, errors, task):
    """Count distinct failing revisions per check and across checks. Read old receipts too."""
    previous = previous if isinstance(previous, dict) else {}
    checks = previous.get("checks")
    checks = checks if isinstance(checks, dict) else {}
    old = previous.get("failure_streaks")
    overall = previous.get("any_failure_streak") if isinstance(old, dict) else None
    old = old if isinstance(old, dict) else {}

    def valid(item):
        return isinstance(item, dict) and isinstance(item.get("count"), int) and item["count"] > 0

    def advance(item, was_failing):
        if not valid(item):
            item = {"count": int(was_failing), "last_revision": previous.get("revision") if was_failing else None}
        return {"count": item["count"] + (item.get("last_revision") != version), "last_revision": version}

    failed_before = {key.removeprefix("always/") for key, r in checks.items()
                     if isinstance(r, dict) and r.get("state") == "failing"}
    # A skipped or inconclusive check preserves its history. Only a pass clears it.
    history = {k: v for k, v in old.items() if valid(v)}
    failing = set()
    for name, result in results.items():
        if isinstance(result, dict) and "attempts" in result:
            key = name.removeprefix("always/")
            if result.get("state") == "failing":
                failing.add(key)
            elif result.get("state") == "passing":
                history.pop(key, None)
    if not failing:
        return history, overall if errors and valid(overall) else None, ""
    for key in failing:
        history[key] = advance(old.get(key), key in failed_before)
    overall = advance(overall, bool(failed_before))
    top = min(failing, key=lambda key: (-history[key]["count"], key))
    streak = history[top]["count"]
    message = f"{top} failed on {streak} consecutive revisions"
    if streak < 3 and overall["count"] >= 3:
        message = f"checks failed across {overall['count']} consecutive revisions ({', '.join(sorted(failing))})"
    elif streak == 2:
        return history, overall, f"Hint: {message}. Stop guessing and read diagnose/root-cause."
    elif streak < 3:
        return history, overall, ""
    action = ("record ruled-out hypotheses, test the premise directly or escalate for an independent review"
              if task is not None else "open a recorded task (`new task`)")
    return history, overall, f"Hint: {message}. For a common cause, {action}. Use diagnose/root-cause."


def _failure_summary(result_dict):
    attempts = result_dict.get("attempts") or []
    if not attempts:
        return ""
    last = attempts[-1]
    lines = [ln.strip() for ln in (last.get("tail") or "").splitlines() if ln.strip()]
    detail = lines[-1] if lines else (last.get("note") or "")
    return f" ({detail[:160]})" if detail else ""


@dataclass
class _Prepared:
    assessment: _Assessment
    verifying: object
    policy: Policy
    changed: set
    problems: list
    gaps: list
    notes: list
    late_scripts: list


def _prepare(project, task, files, *, issues=None, pending=()):
    """Check the contract and documents before starting any project command."""
    from . import documentation, review
    assessment = _assess(project, files, task, issues=issues, pending=pending)
    errors, warnings = assessment.errors, assessment.warnings
    gaps, notes, late_scripts = [], [], []
    if task:
        from . import parallel_run
        run = parallel_run.load_run(project.root)
        if run and run.get("status") != "landed" and task.id in (run.get("tasks") or {}):
            raise ChimeraError(
                f"{task.id} is staged in unlanded run {run['run_id']}; "
                "run `python3 .chimera/chimera.py land` before running finish"
            )
        saved = assessment.saved
        if saved is None:
            raise ChimeraError(f"missing start for {task.id}. Use start before task work.")
        changed, out_of_owns, sibling_exempt = assessment.changes
        verifying = _verification_project(project, task, saved)
        saved_files = saved["files"]
        gaps.extend(documentation.path_changes(project, saved_files, files, changed))
        if new := documentation.new_unmapped(project, saved_files, files, changed):
            notes.append("new files without a component path: " + ", ".join(new[:5]))
        policy = verifying.policy
        restarts = saved.get("restarts", [])
        own_pats = _task_scope_patterns(task)
        checker_base = saved.get("checker_files")
        if checker_base is None:
            checker_base = _checker_files(project, saved_files)
        tampered = [
            p for p in _changed_paths(checker_base, _checker_files(project, files))
            if not (own_pats and matches_owns(p, own_pats))
        ]
        if tampered:
            siblings = _sibling_exemption_state(project, task)
            tampered = [p for p in tampered if not _sibling_exempts(p, files, siblings)]
        if tampered:
            gaps.append(
                "Chimera's checker or skill files changed during this task: " + ", ".join(tampered[:5])
                + (f" (+{len(tampered) - 5} more)" if len(tampered) > 5 else "")
                + f" — restore them, change them in a task that owns them, or after a deliberate `init --upgrade` "
                f"run `start --restart {task.id} --reason \"upgraded Chimera\"`"
            )
        late_scripts = _late_check_scripts(project, task, saved_files, files, policy)
        if assessment.plan:
            changed_tests = test_paths(policy, set(changed)).intersection(saved_files)
            late_scripts = sorted(set(late_scripts) | changed_tests)
        if late_scripts:
            notes.append("check script(s) written or changed after start: " + ", ".join(late_scripts))
        for entry in restarts:
            diff_text = "; ".join(entry.get("changes", [])) or "no contract or check changes"
            notes.append(f"restarted at {entry['at']}: {entry['reason']} ({diff_text})")
        if task.status == "cancelled":
            errors.append(f"{task.id} is cancelled")
        problems = assessment.start_problems
        if problems and saved.get("plan"):
            notes.append(f"Restore the locked inputs or amend {task.id} with the approved correction.")
        elif problems:
            notes.append(
                f"To revise requirements or checks, cancel {task.id} and open a new task, "
                f"or run: start --restart {task.id} --reason \"...\""
            )
        if out_of_owns:
            owns_list = ", ".join(_task_scope_patterns(task))
            shown_oos = ", ".join(out_of_owns[:5]) + (
                f" (+{len(out_of_owns) - 5} more)" if len(out_of_owns) > 5 else ""
            )
            gaps.append(
                f"changed outside owns ({owns_list}): {shown_oos} — "
                f"revert, assign to a sibling task, or "
                + ("amend the plan with new task IDs" if saved.get("plan") else f"widen owns via start --restart {task.id}")
            )
        has_diff = True
    else:
        pending = pending_tasks(project)
        if pending:
            notes.append(
                f"pending task(s) not checked by direct finish: {', '.join(pending)} "
                "(run finish TASK-ID to finish a task)"
            )
        verifying = project
        changed, head = direct_changes(project, files)
        has_diff = bool(head)
        policy, problems = direct_policy(project, changed)
        if has_diff:
            notes.append("Compared working tree with HEAD " + head[:12])

    missing_paths = documentation.unmapped(project, set(changed).intersection(files), policy.component_paths)
    if missing_paths:
        errors.append("add active component paths for: " + ", ".join(missing_paths[:5]))
    document_proof = None
    if task and saved.get("plan"):
        from . import planning
        plan = assessment.plan
        if "documents" in plan:
            members = [project.task(i) for i in plan["tasks"]]
            descriptions = documentation.snapshot(project, members)
            if plan["documents"] or descriptions:
                affected = set()
                for member in members:
                    affected.update(_changed_paths(plan["before"][member.id], planning.scope(project, member, files)))
                documentation.boundaries(members, plan["routes"], plan["documents"], descriptions, affected)
            document_proof, missing = assessment.documents
            edits = document_proof.get("changes", [])
            if edits:
                notes.append("Check business changes against the plan:\n" + "\n".join(edits[:3]))
                if len(edits) > 3:
                    notes.append(f"{len(edits) - 3} more changed records in finish.json")
            if missing:
                gaps.append(f"update editable descriptions or run reconcile {task.id} with reasons for: "
                            + ", ".join(missing) + ". Reconcile unchanged frozen sources; amend changed requirements.")
        allowed = set(plan.get("explicit_routes", plan["routes"]))
        allowed.update(plan.get("task_risks", {}).get(task.id, []))
        extra = review.risks(project, changed) - allowed
        if extra:
            errors.append("new risk outside plan: " + ", ".join(sorted(extra)) + ". Replan before continuing.")
    elif task is None and project.policy.data.get("planning"):
        tests = set()
        risks = review.risks(project, changed)
        if project.policy.code_requires_command_check:
            tests = test_paths(project.policy, changed)
            baseline_file = state_dir(project).parent / "test-inputs.json"
            if has_diff:
                edited_tests = bool(tests)
            else:
                baseline_tests = load(baseline_file) if baseline_file.exists() else {}
                edited_tests = baseline_tests != {p: files[p] for p in tests}
            if edited_tests:
                errors.append("changed tests need a recorded plan for implementation work")
        if risks or project.policy.independent_review == "on":
            errors.append("recorded plan required: " + ", ".join(sorted(risks or {"independent review"})))

    if changed:
        by_path = {r.path: r.type for r in project.records.values()}
        governing_hits = []
        for p in sorted(changed):
            if matches(p, project.policy.artifacts_exclude) or p == "chimera.yml":
                continue  # chimera.yml weakening is enforced by compare_start/direct_policy
            kind = by_path.get(p)
            roles = project.policy.classify(p, [kind] if kind else [])
            if roles or (kind and kind != "task"):
                governing_hits.append(p + (f" ({kind})" if kind else ""))
        if governing_hits:
            if has_diff:
                for hit in governing_hits:
                    notes.append(f"governing file changed: {hit}")
            else:
                notes.append(f"{len(governing_hits)} governing file(s) present (no Git commit baseline for diff)")

    if task:
        if document_proof is None:
            for msg in assessment.drift:
                gaps.append(f"drift: {msg}")
        for rec, matched in assessment.rules:
            gaps.append(
                f"rule: {', '.join(matched[:3])} matches {rec.id} ({rec.type}; not in start baseline — "
                f"review it and add {rec.id} to reconciled:)"
            )
    else:
        if project.policy.data.get("planning"):
            for record in project.records.values():
                if (record.type in {"component", "process", "feature", "capability"}
                        and project.is_current(record)
                        and any(matches(p, record.links("paths")) for p in changed)):
                    if (record.type == "component" and has_diff and not risks and not tests
                            and not governing_hits and "chimera.yml" not in changed
                            and all(p in files and not subprocess.run(
                                ["git", "cat-file", "-e", "HEAD:./" + p], cwd=project.root,
                                capture_output=True).returncode for p in changed)):
                        notes.append(f"Check documentation {record.id}. Plan if behavior or description changes.")
                    else:
                        gaps.append(f"affected documentation {record.id} needs a recorded plan")
        elif has_diff:
            for msg in find_drift(project, changed):
                warnings.append(f"drift: {msg}")
        for rec in sorted(project.records.values(), key=lambda r: r.id):
            if rec.type in {"policy", "decision"} and project.is_current(rec) and "global" in rec.links("scope"):
                notes.append(f"global {rec.type} in effect: {rec.id} — {rec.summary}")
        for rec, matched in find_rule_drift(project, changed):
            if rec.meta.get("critical") is True:
                extra_note = (
                    " (no Git commit baseline to isolate changes; open a task with start/finish to verify it)"
                    if not has_diff
                    else "; open a task to verify it"
                )
                gaps.append(f"critical rule {rec.id} applies to {', '.join(matched[:3])}{extra_note}")
            else:
                notes.append(f"{rec.type} applies to {', '.join(matched[:3])}: {rec.id} — {rec.summary}")

    return _Prepared(assessment, verifying, policy, changed, list(problems), gaps, notes, late_scripts)


def _exemptions(project, evidence):
    return (["chimera.yml", ".gitignore", ".gitattributes"] + list(project.record_globs)
            + project.policy.artifacts_exclude + project.policy.acceptance_tests
            + ([] if project.policy.code_requires_command_check else list(evidence)))


def _blockers(project, task, files, prepared, integration=None):
    a = prepared.assessment
    yield from a.errors
    yield from prepared.problems
    yield from prepared.gaps
    for name in project.policy.environment.get("files") or []:
        if not (project.root / name).is_file():
            yield "required environment file missing: " + name
    if not task or a.errors:
        return
    # Eliminate impossible coverage from declarations. Exact matches and actual
    # passes still have to be established after running the checks.
    policy = prepared.policy
    names = set(policy.always)
    if integration:
        names.add(integration)
    patterns, evidence = [], []
    for c in prepared.verifying.task(task.id).meta["acceptance"]:
        if c["method"] == "manual":
            state, detail = manual_result(project, task, c, a.version, files)
            if state != "observed":
                yield f"{c['id']}: {detail}"
            if not policy.code_requires_command_check:
                patterns.extend(c.get("covers") or [])
                evidence.extend(c.get("evidence") or [])
        else:
            names.add(c["check"])
    for name in sorted(names):
        spec = policy.checks.get(name)
        if spec is None:
            yield f"undefined required project check: {name}"
        else:
            patterns.extend(spec.get("files" if "builtin" in spec else "covers", []))
    patterns.extend(_exemptions(project, evidence))
    for path in sorted(prepared.changed):
        if not matches(path, patterns):
            yield f"no project check covers {path}"


def _schedule(project, selected, runs, integration, probes):
    """Combine independent task checks after preflight. Keep ordered or mixed phases serial."""
    from . import planning, verify

    policy = project.policy
    if not runs.plan or len(selected) < 2 or policy.check_workers == 1 or "bug" in runs.plan["routes"]:
        return
    if runs.outputs or any(not verify.Item(n, policy.checks[n]).parallel for n in policy.always):
        return
    ids = {tid for tid, _ in selected}
    items = []
    for tid, verifying in selected:
        task = verifying.task(tid)
        if ids.intersection(planning.ancestors(project, task)):
            return
        for c in task.meta["acceptance"]:
            name = c.get("check")
            if (c["method"] != "automated" or c.get("sensitivity") or name == integration
                    or name not in policy.checks or verifying.policy.checks.get(name) != policy.checks[name]):
                return
            goals = verify._task_goals(task, name) if "improve" in c else ()
            item = verify.Item(name, policy.checks[name], goals=goals)
            # A parallel-safe command can still read live task status. Moving
            # it ahead of a sibling's status write also requires stable inputs.
            if not item.parallel or not runs.can_advance(item):
                return
            items.append(item)
    if len({item.check for item in items}) < 2:
        return
    durations = {}
    for tid, verifying in selected:
        report = state_dir(project) / tid / "finish.json"
        if report.is_file():
            durations.update(_durations(load(report)))
        task = verifying.task(tid)
        runs.before[tid] = environment(policy, project.root, task, integration=integration, probes=probes)
        if any(not runs.before[tid].get("tool:" + c["check"]) for c in task.meta["acceptance"]):
            runs.before.clear()
            return
    runs.schedule(items, durations)


def _late_trials(project, task, prepared, files, results, previous, runs, runtime, observations, integration):
    """Restore the defect or the original tests. Return the proof, whether it was replayed, and any gaps."""
    from . import regression
    assessment, saved = prepared.assessment, prepared.assessment.saved
    folder = state_dir(project) / task.id
    restored, replayed = {}, False
    try:
        if saved.get("regression"):
            member = prepared.verifying.task(task.id)
            if runs is not None and runs.commands:
                binding = digest([saved, assessment.fingerprint, runs.tree, runtime, observations, integration])
                restored = regression.replay(prepared.verifying, member, folder, saved, prepared.changed, previous,
                                             results, binding)
                replayed = bool(restored)
            if not replayed:
                restored = regression.verify(prepared.verifying, member, folder, saved, files, prepared.changed)
        if prepared.late_scripts and assessment.plan and "refactor" in assessment.plan["routes"]:
            regression.original_tests(project, task, folder, saved["files"], files, prepared.late_scripts,
                                      assessment.plan)
    except ChimeraError as exc:
        return restored or {}, replayed, [str(exc)]
    return restored, replayed, []


def _before_integration(project, prepared, runs, files, integration, probes):
    """Measure every task's own proof once, before the joint check. finish() still judges and publishes it.

    A dependent task runs here only after its prerequisites passed. Their records still say active,
    because no task may be accepted before the joint check.
    """
    from . import planning
    policy, blocked, trials, executed = project.policy, set(), {}, runs.executed
    always = [name for name in policy.always if name != integration]
    # finish() rewrites these reports, so a check that alters one must be caught here.
    reports = {path: path.read_bytes() if path.is_file() else None
               for path in (state_dir(project) / tid / "finish.json" for tid in prepared)}
    for tid, item in prepared.items():
        task, folder = project.task(tid), state_dir(project) / tid
        if blocked.intersection(planning.ancestors(project, task)):
            blocked.add(tid)
            continue
        trials[tid] = None  # The command ran even if its own result prevents later trials.
        if tid not in runs.before:
            runs.before[tid] = environment(policy, project.root, task, integration=integration, probes=probes)
        runtime, observations = runs.before[tid], observation_signature(folder)
        runs.runtime = runtime if runs.commands else {}
        previous = load(folder / "finish.json") if (folder / "finish.json").is_file() else None
        options = dict(durations=_durations(previous), prior=(
            _previous_passes(previous, runs, item.policy)
            if _same_run(previous, item.assessment, runtime, observations, integration) else None))
        own = verify_task(item.verifying, tid, shared_cache=runs, **options)
        shared = run_required(project.root, policy, always, runs, **options)
        states = {r["state"] for r in own.results.values()} | {r.state for r in shared.values()}
        empty = any("builtin" in policy.checks[c["check"]] and not coverage(project.root, policy.checks[c["check"]])[0]
                    for c in task.meta["acceptance"] if c["method"] == "automated")
        if own.problems or empty or not states <= {"passing", "sensitive"}:
            blocked.add(tid)
            continue
        trials[tid] = _late_trials(project, task, item, files, own.results, previous, runs, runtime,
                                   observations, integration)
        if trials[tid][2]:
            blocked.add(tid)
    for path, before in reports.items():
        if (path.read_bytes() if path.is_file() else None) != before:
            raise ChimeraError(f"{path.parent.name}/finish.json changed during verification. Run finish again.")
    board_reads.invalidate()
    drift = [p for p in _changed_paths(files, working_files(project)) if not matches(p, policy.artifacts_exclude)]
    runs.defer_integration = bool(runs.defer_integration or blocked or drift or runs.changed_outputs())
    # Each finish consumes these launches in task order, exactly like the parallel schedule.
    runs.pending.update({key: (result, runs.used.pop(key, None)) for key, result in runs.items()})
    runs.clear()
    runs.executed = executed
    return trials


def _next_gate(project, plan, files, *, preview=False):
    """A current rejection or pending review needs a decision, not another check.

    Only suppress redundant work. Never issue an approval, publish a receipt or
    skip acceptance after a result decision. A stale report takes the normal path.
    """
    from . import planning, review

    if not plan:
        return
    if not all(project.task(i).status in {"accepted", "delivered"} for i in plan["tasks"]):
        return
    if not preview and not plan["review"]:
        return
    snapshot = digest(review.task_status_files(project, plan, files, executing=True))
    for tid in plan["tasks"]:
        proof = state_dir(project) / tid / "finish.json"
        if not proof.exists() or load(proof).get("review_snapshot") != snapshot:
            return  # New governing inputs can change review without touching task scope.
    reports = {}
    try:
        gap = review.pending(project, plan, "result", files=files, probes={}, reports=reports)
    except ChimeraError:
        return
    if not preview and any(r.get("unstable") for r in reports.values()):
        return  # A recovery trial must remain a fresh measurement.
    if gap:
        activity.mark(gap[0])
        return gap[1]
    if preview:
        activity.mark("stopped")
        if planning.has_receipt(project, plan):
            return "No preview. Completed request. Stop verification. Use finish for a required refresh."
        return "No preview. Complete acceptance with finish " + " ".join(plan["tasks"])


@reuse.serialized
def preview(project, task_ids, *, reassess=None):
    """Run focused checks without creating or changing any acceptance evidence."""
    from . import planning

    ids = list(planning.finish_order(project, task_ids))
    plan = planning.checked(project, ids[0], together=ids[1:])
    if not plan:
        raise ChimeraError("check needs planned local tasks. Use finish for a direct edit.")
    if step := planning.recovery_step(project, plan):
        raise ChimeraError(step)
    integration = plan["integration"] if set(ids) == set(plan["tasks"]) else None
    files, issues = working_files(project), project.issues()
    activity.mark(revision=digest(files))
    if step := _next_gate(project, plan, files, preview=True):
        print(step)
        return 1
    selected, problems = [], []
    for tid in ids:
        task = project.task(tid)
        item = _prepare(project, task, files, issues=issues)
        # Work in progress may still need descriptions and manual observations.
        # Changed requirements, check definitions and new risks still stop the run.
        if errors := item.assessment.errors + item.problems:
            raise ChimeraError(tid + ": " + "\n".join(errors))
        selected.append((tid, item.verifying))

    cache = reuse.Runs(project, plan, files, "check", reassess=is_text(reassess))
    probes, snapshots = {}, {}
    print("PROVISIONAL · selected checks only. Run finish for acceptance.")
    _schedule(project, selected, cache, integration, probes)
    for tid, verifying in selected:
        cache.runtime = cache.before.get(tid) or (
            environment(project.policy, project.root, verifying.task(tid),
                        integration=integration, probes=probes) if cache.commands else {})
        snapshots[tid] = cache.runtime
        result = verify_task(verifying, tid, shared_cache=cache)
        for key, check in result.results.items():
            suffix = " (reused)" if check.get("execution", {}).get("reason") == "unchanged" else ""
            print(f"{tid} · {key}: {check['state']}{suffix}")
        for c in verifying.task(tid).meta["acceptance"]:
            if c["method"] == "manual":
                print(f"{tid}/{c['id']}: manual observation outside preview")
        problems.extend(f"{tid}: {msg}" for msg in result.problems)
        for note in result.notes:
            print(f"{tid}: {note}")
    if integration and problems:
        print(f"integration · {integration}: deferred until task checks pass")
    elif integration:
        result = run_required(project.root, project.policy, [integration], cache)[integration]
        print(f"integration · {integration}: {result.state}")
        if result.state != "passing":
            problems.append(f"integration check {integration} did not pass")
    if not cache:
        problems.append("no automated checks selected")
    stable = True
    if cache.commands and cache.executed:
        after = {}
        for tid, verifying in selected:
            current = environment(project.policy, project.root, verifying.task(tid),
                                  integration=integration, probes=after)
            if reason := environment_difference(snapshots[tid], current):
                stable = False
                problems.append(reason)
    if drift := cache.changed_outputs():
        stable = False
        problems.append("build outputs changed: " + ", ".join(drift))
    if working_files(project) != files or cache.directory_drift(project, files):
        stable = False
        problems.append("working files changed during preview. Recheck on stable inputs.")
    cache.publish(stable)
    for message in problems:
        print("PROBLEM " + message)
    return int(bool(problems))


def _repeat_reasons(previous, results, recovering=False):
    """Explain actual launches only. History cannot select or authorize checks."""
    groups = {}
    for key, result in results.items():
        name = result.get("check")
        reason = result.get("execution", {}).get("reason")
        if (not name or key not in previous.get("checks", {}) or not result.get("attempts")
                or not reason or reason in {"unchanged", "shared"}):
            continue
        if recovering and reason not in ("reuse_disabled", "not_declared", "negative_control"):
            reason = "interrupted verification"
        else:
            reason = {"reuse_disabled": "requires a fresh run", "not_declared": "reuse not declared",
                      "negative_control": "defect trial", "builtin": "built-in check",
                      "first_run": "no matching result"}.get(reason, reason.replace("_", " "))
        groups.setdefault(reason, set()).add(name)
    if groups:
        detail = " · ".join(f"{r}: {', '.join(sorted(g))}" for r, g in groups.items())
        print("Rechecked · " + _short(detail, 190))


def _durations(previous):
    """Prior timing can guide scheduling independently of evidence reuse."""
    result = {}
    checks = (previous or {}).get("checks", {})
    if not isinstance(checks, dict) or any(not isinstance(c, dict) for c in checks.values()):
        raise ChimeraError("invalid check history in finish.json")
    for name, check in checks.items():
        attempts = check.get("attempts") if isinstance(check, dict) else None
        if isinstance(attempts, list) and attempts:
            seconds = [a.get("seconds") for a in attempts if isinstance(a, dict)]
            if len(seconds) == len(attempts) and all(type(t) in (float, int) and t >= 0 for t in seconds):
                result[name.removeprefix("always/")] = sum(seconds)
    return result


def _same_run(previous, assessment, runtime, observations, integration):
    return (previous and previous.get("finish_fingerprint") == assessment.fingerprint
            and previous.get("environment") == runtime and previous.get("observations") == observations
            and previous.get("integration") == integration)


def _previous_passes(previous, runs, policy):
    """Display actual measurements only. Scheduling and acceptance use their own rules."""
    if (not previous or previous.get("result") != "verified" or previous.get("unstable")
            or previous.get("execution_inputs") != (runs.tree if runs is not None and runs.commands else None)
            or previous.get("external_inputs", {}) != (runs.external if runs is not None else {})
            or previous.get("outputs")):
        return {}
    times = {}
    for key, check in previous.get("checks", {}).items():
        name = key.removeprefix("always/")
        if not isinstance(check, dict) or check.get("check") != name or check.get("state") != "passing":
            continue
        # Declared variables on nonreusable commands are not fingerprinted.
        if policy.checks.get(name, {}).get("env") and "variables:" + name not in previous["environment"]:
            continue
        execution, attempts = check.get("execution"), check.get("attempts")
        if (not isinstance(execution, dict)
                or execution.get("reason") not in ("reuse_disabled", "not_declared", "first_run")
                or not isinstance(attempts, list) or len(attempts) != 1 or not isinstance(attempts[0], dict)):
            continue
        attempt = attempts[0]
        seconds = attempt.get("seconds")
        if (attempt.get("kind") == "pass" and attempt.get("code") == 0
                and type(seconds) in (float, int) and 0 < seconds <= sys.float_info.max):
            times[name] = seconds
    return times


def _unstable(previous, results, assessment, runtime, observations, integration):
    if not _same_run(previous, assessment, runtime, observations, integration):
        return []
    old = previous.get("checks", {})
    return sorted({key for key, result in results.items()
                   if result.get("attempts") and result["state"] == "passing"
                   and (old.get(key, {}).get("state") in {"failing", "flaky", "invalid"}
                        or key in previous.get("unstable", []))})


def finish(project, task_id=None, *, files=None, shared_cache=None, integration=None, probes=None, prepared=None,
           unchanged=None, interim=False, trial=None):
    task = project.task(task_id) if task_id else None
    folder = state_dir(project) / (task_id or "_direct")
    prev_report = load(folder / "finish.json") if (folder / "finish.json").is_file() else None
    files = files if files is not None else working_files(project)
    if prepared is None:
        prepared = _prepare(project, task, files)
        if project.policy.data.get("planning") and (blockers := list(_blockers(project, task, files, prepared, integration))):
            return _blocked(project, {task_id: blockers})
    assessment = prepared.assessment
    if shared_cache is None:
        activity.mark(revision=assessment.fingerprint)
    verifying, policy, changed = prepared.verifying, prepared.policy, prepared.changed
    gaps, notes, late_scripts = prepared.gaps, prepared.notes, prepared.late_scripts
    saved = assessment.saved
    restarts = saved.get("restarts", []) if saved else []
    sibling_exempt = assessment.changes[2] if assessment.changes else {}
    document_proof = assessment.documents[0] if assessment.documents else None
    version = assessment.version
    before_checked, before_links = assessment.checked, assessment.links
    observations = observation_signature(folder)
    runs = shared_cache if isinstance(shared_cache, reuse.Runs) else None
    runtime = (runs.before.get(task_id) if runs is not None else None) or environment(
        project.policy, project.root, task, integration=integration, probes={} if probes is None else probes)
    errors, warnings = assessment.errors, assessment.warnings
    hints, results, task_check_results = [], {}, {}
    covered_files, covered_patterns, observed_evidence = set(), [], []
    manual_cover_ignored = False
    failed_covered_files, failed_covered_patterns = set(), []
    any_evidence = False
    durations = _durations(prev_report)
    prior = (_previous_passes(prev_report, runs, policy)
             if _same_run(prev_report, assessment, runtime, observations, integration) else None)
    shared_cache = {} if shared_cache is None else shared_cache
    if runs is not None:
        runs.runtime = runtime if runs.commands else {}
        started = runs.executed

    if not errors and task:
        verification = verify_task(verifying, task.id, shared_cache=shared_cache, durations=durations, prior=prior)
        task_check_results = verification.results
        results.update(verification.results)
        errors.extend(verification.problems)
        notes.extend(verification.notes)
        for c in verifying.task(task.id).meta["acceptance"]:
            if c["method"] == "manual":
                state, detail = manual_result(project, task, c, version, files)
                results[c["id"]] = {"state": state, "detail": detail}
                if state == "observed":
                    any_evidence = True
                    observed_evidence.extend(c.get("evidence") or [])
                    if c.get("covers"):
                        if policy.code_requires_command_check:
                            manual_cover_ignored = True
                        else:
                            covered_patterns.extend(c["covers"])
                elif state == "failed":
                    errors.append(f"{c['id']}: {detail}")
                else:
                    gaps.append(f"{c['id']}: {detail}")
            else:
                name = c["check"]
                r = verification.results[name]
                results[c["id"]] = {"state": r["state"], "detail": name}
                if r["state"] == "passing":
                    spec = policy.checks[name]
                    exact, patterns = coverage(project.root, spec)
                    if "builtin" in spec:
                        if exact:
                            any_evidence = True
                            covered_files.update(exact)
                        else:
                            gaps.append(f"{c['id']}: check matched no files")
                    else:
                        any_evidence = True
                        covered_patterns.extend(patterns)
                elif not r.get("waiver") and name in policy.checks:
                    exact, patterns = coverage(project.root, policy.checks[name])
                    failed_covered_files.update(exact)
                    failed_covered_patterns.extend(patterns)
                if r.get("waiver"):
                    gaps.append(f"{c['id']}: waived check has no passing result")
    errors.extend(prepared.problems)

    required = policy.always
    if integration and runs is not None and (runs.defer_integration or errors or gaps):
        runs.defer_integration = True
        from .verify import cache_key
        key = cache_key(project.root, integration, policy.checks[integration])
        if integration in required:
            gaps.append(f"integration {integration} is also required project-wide. Every task must pass first")
        elif key in runs or key in runs.pending:
            gaps.append(f"integration {integration} ran only as a task's own proof. Every task check must pass first")
        else:
            gaps.append(f"integration {integration} deferred until task checks pass")
    elif integration and integration not in required:
        required = [*required, integration]
    # A single combined command may share checks across many tasks. Keep
    # every result in each receipt, but only print a shared success once.
    from .verify import cache_key
    repeated = {name for name in required if name in policy.checks
                and cache_key(project.root, name, policy.checks[name]) in shared_cache}
    checks = run_required(project.root, policy, required, shared_cache, durations=durations, prior=prior)
    for name in dict.fromkeys(required):
        spec = policy.checks.get(name)
        if spec is None:
            errors.append(f"undefined required project check: {name}")
            continue
        if name in task_check_results:
            r_dict = task_check_results[name]
        else:
            r_obj = checks[name]
            if r_obj.state in {"flaky", "invalid"}:
                waiver, expired = policy.waiver(name, task_id, project.today)
                if waiver and not expired:
                    r_obj.waiver = waiver
            r_dict = r_obj.as_dict()
        results[f"always/{name}"] = r_dict
        if r_dict["state"] == "passing":
            exact, patterns = coverage(project.root, spec)
            if "builtin" in spec:
                if exact:
                    any_evidence = True
                    covered_files.update(exact)
                elif name == integration:
                    gaps.append(f"integration check {name} matched no files")
            else:
                any_evidence = True
                covered_patterns.extend(patterns)
        elif r_dict.get("waiver"):
            w = r_dict["waiver"]
            notes.append(
                f"always/{name}: {r_dict['state']} check accepted under waiver until "
                f"{w['expires']} ({w['reason']}, approved by {w['approved_by']})"
            )
            gaps.append(f"always/{name}: waived check has no passing result")
        else:
            exact, patterns = coverage(project.root, spec)
            failed_covered_files.update(exact)
            failed_covered_patterns.extend(patterns)
            errors.append(f"project check {name}: {r_dict['state']}{_failure_summary(r_dict)}")

    if not any_evidence:
        has_manual = bool(
            task
            and any(
                isinstance(c, dict) and c.get("method") == "manual"
                for c in (task.meta.get("acceptance") or [])
            )
        )
        if not policy.checks and not policy.always and not has_manual:
            gaps.append("no checks configured in chimera.yml; add your project test or file check under checks and always")
        else:
            gaps.append("no applicable passing check or observation")
    else:
        exemptions = _exemptions(project, observed_evidence)
        uncovered = []
        all_covered_files = covered_files | failed_covered_files
        all_covered_patterns = exemptions + covered_patterns + failed_covered_patterns
        for p in sorted(changed):
            if p not in all_covered_files and not matches(p, all_covered_patterns):
                uncovered.append(p)
                gaps.append(f"no project check covers {p}")
        if uncovered and policy.code_requires_command_check:
            hints.append(
                "This project requires a command check for code (coverage.code_requires_command_check)"
                + ("; manual observations' covers: do not count" if manual_cover_ignored else "")
                + ". Put test scripts under configured acceptance_tests paths or cover them with a passing command. "
                "Manual evidence files belong under evidence/ (excluded); other non-code assets can go in artifacts.exclude."
            )
        if uncovered:
            hints.append(
                "Set covers: to the files the command actually tests, including integration. "
                "Use patterns only when every match is tested. Exclude only genuine generated artifacts."
            )

    env_files = set((project.policy.environment or {}).get("files") or [])
    if env_files and (set(changed) & env_files):
        hints.append("Hint: dependency lockfile changed; review security/supply-chain.")
    failure_streaks, any_failure_streak, hint = _failure_history(prev_report, results, version, errors, task)
    if hint:
        hints.append(hint)

    restored, replayed = {}, False
    compare_original = task and late_scripts and assessment.plan and "refactor" in assessment.plan["routes"]
    if trial and trial[2]:
        gaps[:0] = trial[2]  # The reason the joint check was deferred comes first.
    elif task and (saved.get("regression") or compare_original) and not errors and not gaps:
        restored, replayed, failed = trial or _late_trials(
            project, task, prepared, files, results, prev_report, runs, runtime, observations, integration)
        gaps.extend(failed)
    measured = (runs is None or runs.executed != started or compare_original
                or bool(saved and saved.get("regression") and not replayed))
    after_runtime = environment(project.policy, project.root, task, integration=integration,
                                probes={} if measured else probes)
    # No subprocess or measurement can have intervened on a pure receipt hit.
    # A final, independent scan below still protects the whole request.
    if runs is not None:
        runs.rescanned = bool(measured or policy.environment.get("commands"))
    if measured or policy.environment.get("commands"):
        board_reads.recheck_inventories()
        after_files = working_files(project)
    else:
        after_files = files
    after_checked, after_links = _checked_inputs(project, after_files, task)
    protected_during = set(covered_files) | set(before_checked) | set(after_checked)
    changed_during = sorted(
        {
            p
            for p in after_files.keys() | files.keys()
            if after_files.get(p) != files.get(p)
            and (p in protected_during or not matches(p, project.policy.artifacts_exclude))
        }
        | {
            p
            for p in before_checked.keys() | after_checked.keys()
            if before_checked.get(p) != after_checked.get(p)
        }
    )
    links_changed = before_links != after_links
    drift = environment_difference(runtime, after_runtime)
    if drift:
        gaps.append(drift + ". Check the required environment and run finish again.")
    if runs is not None:
        if outputs := runs.changed_outputs():
            gaps.append("build outputs changed during verification: " + ", ".join(outputs))
            drift = True
        if (runs.commands and after_files != files) or runs.directory_drift(project, after_files, measured=measured):
            gaps.append("reusable check inputs changed during verification")
            drift = True
    stable = not drift and not changed_during and not links_changed and observations == observation_signature(folder)
    if changed_during:
        shown = ", ".join(changed_during[:5]) + (
            f" and {len(changed_during) - 5} more" if len(changed_during) > 5 else ""
        )
        gaps.append(f"working files changed during verification (add generated files to .gitignore or artifacts.exclude): {shown}")
    elif links_changed:
        gaps.append("link targets changed during verification. Run finish again.")
    elif not stable and not drift:
        gaps.append("observations changed during verification. Run finish again.")

    verdict = "failed" if errors else "unverified" if gaps else "verified"
    report = {
        "result": verdict,
        "task": task_id,
        "revision": version,
        "finish_fingerprint": assessment.fingerprint,
        "environment": runtime,
        "observations": observations,
        "restarts": restarts,
        "checks": results,
        "errors": errors,
        "unverified": gaps,
        "notes": notes + hints,
        "warnings": warnings,
    }
    unstable = _unstable(prev_report, results, assessment, runtime, observations, integration)
    recovered = set()
    if runs is not None and runs.interrupted:
        recovered = {
            key for key, result in results.items()
            if result.get("check") in runs.interrupted and result.get("state") == "passing"
        }
        unstable = sorted(set(unstable) | recovered)
    # A previous approval of an unstable result cannot cover a later failure of the same check.
    if runs is not None and runs.plan and runs.plan.get("review"):
        failures = (prev_report or {}).get("failed_refreshes", 0)
        if recovered or (prev_report and verdict == "failed"):
            failures += 1
        if failures:
            report["failed_refreshes"] = failures
    if stable and unstable:
        report["unstable"] = unstable
        note = ", ".join(unstable) + " passed after failing or returning an inconclusive result."
        notes.append(note)
        report["notes"].append(note)
    joint = f"always/{integration}"
    if (joint not in results and _same_run(prev_report, assessment, runtime, observations, integration)
            and (joint in prev_report.get("unstable", [])
                 or prev_report["checks"].get(joint, {}).get("state") in {"failing", "flaky", "invalid"})):
        # A deferred joint check has no new result. Its earlier failure on these inputs still counts.
        report["unstable"] = sorted({*report.get("unstable", ()), joint})
    if late_scripts:
        report["test_edits"] = late_scripts
    if document_proof and document_proof["descriptions"]:
        report["documentation"] = document_proof
    if restored:
        report["restored"] = restored
        if runs is not None and runs.commands:
            binding = digest([saved, assessment.fingerprint, runs.tree, runtime, observations, integration])
            report["restoration_seal"] = digest([binding, restored])
        report["restoration_reason"] = "unchanged" if replayed else "isolated_controls"
    if integration:
        report["integration"] = integration
    if failure_streaks:
        report["failure_streaks"] = failure_streaks
    if runs is not None:
        if runs.plan:
            report["review_snapshot"] = runs.review_snapshot
            # Another task may have started while this one was being built. Retain
            # just its changed record hash so a later copy needs no status search.
            if saved and task_id == min(runs.plan["tasks"]):
                others = {r.path: runs.files[r.path] for r in project.records.values()
                          if r.type == "task" and r.id not in runs.plan["tasks"] and r.path in runs.files
                          and runs.files[r.path] != saved["files"].get(r.path)}
                if others:
                    report["concurrent_records"] = others
            if task_id in runs.plan.get("artifacts", {}) and verdict == "verified":
                from .delivery import identity
                report["artifact_sha256"] = identity(project, runs.plan, task_id, files)
        if runs.commands:
            report["execution_inputs"] = runs.tree
        if runs.outputs:
            report["outputs"] = runs.outputs
        if runs.external:
            report["external_inputs"] = runs.external
        if task and saved:
            path = folder / "start.json"
            _check_evidence(path, runs.evidence[path])
        runs.publish(stable and files == after_files, report.get("unstable", ()))
    if any_failure_streak:
        report["any_failure_streak"] = any_failure_streak
    if verdict == "verified" and task is not None:
        owns = _task_scope_patterns(task)
        if owns:
            scope_pats = owns + _task_extra_patterns(task)
            report["verified_files"] = {p: h for p, h in files.items() if matches_owns(p, scope_pats)}
            if sibling_exempt:
                report["sibling_exempt"] = dict(sibling_exempt)
    if runs is not None:
        runs.evidence[folder / "finish.json"] = digest(report)
    # Crash-safe ordering: downgrade accepted -> active BEFORE writing finish.json (so a failed
    # task never stays marked accepted), and write finish.json BEFORE upgrading to accepted (so a
    # task is never marked accepted without saved proof).
    if stable and task and task.status not in {"delivered", "cancelled"}:
        status = "accepted" if verdict == "verified" else "active"
        if task.status == "accepted" and status != "accepted":
            set_field(project.root / task.path, "status", status)
            save(folder / "finish.json", report)
        else:
            save(folder / "finish.json", report)
            if status != task.status:
                path = project.root / task.path
                set_field(path, "status", status)
                persisted = parse(task.path, path.read_text(encoding="utf-8"))
                if persisted.meta != {**task.meta, "status": status} or persisted.body != task.body:
                    raise ChimeraError(f"{task.id}: task transition was not saved correctly. Verify again.")
    else:
        save(folder / "finish.json", report)
    if prev_report:
        _repeat_reasons(prev_report, results, getattr(runs, "recovering", False))
    evidence = (folder / "finish.json").relative_to(project.root)
    # Compact only the display, after checking obligations and saving evidence.
    member_passed = verdict == "verified" and task is not None and bool(saved.get("plan"))
    if (member_passed and (interim or integration or runs is not None and runs.commands)
            and not (warnings or hints or restarts or late_scripts or observed_evidence)
            and all(r.get("state") == "passing" for r in results.values())
            and all(note.startswith("governing file changed: ") for note in notes)):
        if interim and not notes:
            print(f"{task_id} installed checks passed · {evidence}")
            return 0
        if prev_report and _display_evidence(report) == _display_evidence(prev_report):
            if unchanged is not None and not notes:
                unchanged.append(task_id)
                return 0
            extra = f", {len(notes)} governing changes" if notes else ""
            label = f"{task_id} passed" if integration else f"TASK VERIFIED · {task_id}"
            print(f"{label} · result unchanged{extra} · {evidence}")
            return 0
        if integration and not notes:
            criteria = [f"{c['id']}={c['check']}" for c in verifying.task(task_id).meta["acceptance"]]
            shared = [f"always/{key}: passing" for key in dict.fromkeys(required) if key not in repeated]
            print(f"{task_id} passed · {', '.join(criteria + shared)} · {evidence}")
            return 0
    if not task and not changed and verdict == "verified":
        print(f"PROJECT CHECKS PASSED · no changes assessed. Earlier commits were not compared. Evidence: {evidence}")
        for msg in notes + warnings + hints:
            print("  " + msg)
        return 0
    if member_passed:
        print(f"{task_id} passed" if integration else f"TASK VERIFIED · {task_id}")
    else:
        print(f"{verdict.upper()} · {task_id or 'project checks'}")
    if not task and verdict == "verified" and results and all(
            r["state"] == "passing" and not r.get("detail") for r in results.values()):
        # Show the evidence once, including every check, even for long lists.
        tell_user(", ".join(f"{name}: passing" for name in results) + " · gaps: none reported by Chimera.")
        for message in notes + warnings + hints:
            print("  " + message)
        print(f"  Evidence: {evidence}" + (" (keep private receipt)" if not task else ""))
        return 0
    printed = set()
    for name, r in results.items():
        if name.startswith("always/") and name[7:] in repeated and r.get("state") == "passing":
            continue
        detail = r.get("detail", "")
        if not detail and r.get("state") in {"failing", "invalid"}:
            detail = _failure_summary(r).strip()
        line = f"{name}: {r['state']} {detail}".rstrip()
        print(f"  {line}")
        if detail:
            printed.add(f"{name}: {detail}")
    for message in notes + warnings + errors + gaps + hints:
        if message not in printed:
            print("  " + message)
            printed.add(message)
    print(f"  Evidence: {evidence}" + (" (keep private receipt)" if not task else ""))
    # A passing member can still leave the request pending. finish_many reports the verdict.
    manual_only = _manual_only(results)
    if verdict != "verified" or not task or not saved.get("plan") or restarts or late_scripts or manual_only:
        tell_user(_finish_summary(verdict, task_id, results, errors, gaps, restarts=restarts,
                                  late_scripts=late_scripts if task else [], restored=restored, policy=policy))
    return 0 if verdict == "verified" else 1


def _display_evidence(report):
    """Compare repeat successes without changing saved timings or review inputs."""
    evidence = copy.deepcopy(report)
    evidence.pop("restoration_reason", None)
    evidence.pop("restoration_seal", None)
    for section in ("checks", "restored"):
        for result in evidence.get(section, {}).values():
            for check in [result, *result.get("additional", [])]:
                check.pop("execution", None)
                for attempt in check.get("attempts", []):
                    attempt.pop("seconds", None)
    return evidence


def _manual_only(results):
    return bool(results) and all(r.get("state") == "observed" for r in results.values())


def _finish_summary(verdict, task_id, results, errors, gaps, *, restarts=(), late_scripts=(), restored=None, policy=None):
    evidence = []
    for name, r in results.items():
        evidence.append(f"{name} {r.get('state', '')}")
    parts = [f"{task_id or 'project checks'} {verdict.upper()}"]
    parts.append("evidence: " + (", ".join(evidence[:6]) + (" …" if len(evidence) > 6 else "") if evidence else "none"))
    if restarts:
        parts.append(f"restarted {len(restarts)}× ("
                     + "; ".join(_short(f"{r.get('reason')}: {', '.join(r.get('changes') or []) or 'no contract change'}", 110)
                                 for r in restarts[-2:]) + ")")
    if late_scripts:
        checks = sorted({item["check"] for row in (restored or {}).values()
                         for item in [row, *row.get("additional", [])]})
        used = {str(arg).replace("\\", "/").removeprefix("./")
                for k in checks for arg in policy.checks[k]["command"]}
        proven = [p for p in late_scripts if p in used]
        unseen = [p for p in late_scripts if p not in used]
        if proven:
            parts.append(f"edited tests: {', '.join(proven)}. Restored originals detected by {', '.join(checks)} "
                         f"(files tested: {len(restored)}). This covers only those checks")
        if unseen:
            parts.append("test script(s) written during the task (Chimera didn't see them fail without the change): "
                         + ", ".join(unseen))
    if _manual_only(results):
        parts.append("manual observations only, no automated check ran")
    problems = [*errors, *gaps]
    if problems:
        parts.append(f"gaps ({len(problems)}): " + "; ".join(_short(p, 90) for p in problems[:3]) + (" …" if len(problems) > 3 else ""))
    else:
        parts.append("gaps: none reported by Chimera")
    text = " — ".join(parts)
    return text if text.endswith(("…", ".")) else text + "."


def _blocked(project, failures, unassessed=()):
    activity.mark("preflight_blocked")
    # No new test evidence. Keep earlier results and failure streaks as history.
    print("UNVERIFIED · preflight blocked. Checks skipped for the following work.")
    for tid, messages in failures.items():
        if tid and tid not in unassessed:
            task = project.task(tid)
            if task.status == "accepted":
                set_field(project.root / task.path, "status", "active")
        for message in dict.fromkeys(messages):
            print(f"  {tid or 'project'}: {message}")
    first = next(iter(failures))
    tell_user(f"Checks skipped for {first or 'project'}. " + _short(failures[first][0]))
    return 1


def _guard_status_inputs(project, ready, integration, failures):
    """Hold only checks that could change as these records become accepted."""
    from .fingerprint import operands, request_checks
    from .records import replace_field
    active = {project.root / project.task(t).path: t for t in ready
              if project.task(t).status not in FINISHED}
    if not active:
        return
    names = request_checks(project.policy, (project.task(t) for t in ready), integration)
    for name in sorted(names):
        spec = project.policy.checks.get(name, {})
        # Coverage globs do not enumerate a program's inputs. A built-in selects
        # known files, so ask whether accepting these tasks could change its answer.
        paths = {Path(os.path.normpath(project.root / p))
                 for p in (*spec.get("covers", []), *operands(spec.get("command", [])))}
        if "builtin" in spec:
            after = {p.relative_to(project.root).as_posix(): p for p in active}
            after = {n: replace_field(p, p.read_bytes().decode("utf-8"), "status", "accepted")
                     for n, p in after.items() if matches(n, spec["files"])}
            if after and builtin.would_change(project.root, spec, after):
                paths.update(project.root / n for n in after)
        for path in sorted(active.keys() & paths):
            peer = active[path]
            shared = name in project.policy.always or name == integration
            readers = [t for t in ready if name in task_checks(project.task(t))]
            if not shared and readers == [peer] and "builtin" not in spec:
                # The owner may check its own record. As with glob inputs, an
                # opaque command must not depend on the mutable status value.
                continue
            hint = ("Use product evidence independent of task status." if shared or peer in readers else
                    f"Run finish {peer} separately first.")
            failures.setdefault(peer, []).append(f"{name} names a changing task input. {hint}")


@reuse.serialized
def finish_many(project, task_ids, *, stage="finish", grouped=False, reassess=None):
    """Finish one or more tasks against one snapshot, running shared checks once."""
    from . import planning
    from .records import Project
    if not task_ids:
        if planning.pending(project):
            raise ChimeraError("pending plan: use finish TASK-ID ...")
        rc = finish(project, None)
        local = state_dir(project).parent
        if not rc and ((local / "scratch/direct").is_dir() or (local / "retire").is_dir()):
            from .storage import after_success
            after_success(project, [], None)
        return rc
    unique_ids = list(planning.finish_order(project, task_ids))
    plan = planning.checked(project, unique_ids[0], together=unique_ids[1:])
    if stage != "collect" and (step := planning.resume_collection(project, (project.task(t) for t in unique_ids))):
        raise ChimeraError("REQUEST PENDING · " + step)
    if not plan and len(unique_ids) == 1:
        failures = {}
        _guard_status_inputs(project, unique_ids, None, failures)
        if failures:
            return _blocked(project, failures)
        return finish(project, unique_ids[0])
    complete = plan and set(plan["tasks"]) == set(unique_ids)
    integration = plan["integration"] if complete else None
    snap = working_files(project)
    activity.mark(revision=digest(snap))
    if plan and stage == "finish" and not is_text(reassess) and (step := _next_gate(project, plan, snap)):
        print(step)
        return 1
    shared_cache, probes = reuse.Runs(project, plan, snap, stage, reassess=is_text(reassess)), {}
    if complete:
        # Keep launch history comparable across administrative active → accepted changes.
        activity.mark(revision=shared_cache.review_snapshot)
    if shared_cache.external.get("unavailable"):
        print("Unrelated nested work unavailable or dirty. Command reuse disabled.")
    if len(unique_ids) > 1:
        print(f"Checking {len(unique_ids)} tasks together")
    failures, unassessed, selected, ready = {}, set(), [], {}
    issues = project.issues()
    for index, tid in enumerate(unique_ids):
        task = project.task(tid)
        try:
            prepared = _prepare(project, task, snap, issues=issues, pending=unique_ids[:index])
            selected.append((tid, prepared.verifying))
            ready[tid] = prepared
            folder = state_dir(project) / tid
            shared_cache.evidence[folder / "start.json"] = digest(prepared.assessment.saved)
            if plan:
                shared_cache.evidence[folder / "plan.json"] = digest(plan)
            if not index:
                first = prepared
            if messages := list(_blockers(project, task, snap, prepared, integration)):
                failures[tid] = messages
        except ChimeraError as exc:
            failures[tid] = [str(exc)]
            unassessed.add(tid)
    if not failures:
        _guard_status_inputs(project, ready, integration, failures)
    if failures:
        return _blocked(project, failures, unassessed)
    if plan:
        shared_cache.begin(unique_ids)
        if shared_cache.recovering:
            print("Recovering interrupted verification. Running fresh checks without earlier passes.")
    _schedule(project, selected, shared_cache, integration, probes)
    trials = _before_integration(project, ready, shared_cache, snap, integration, probes) if integration else {}
    rc = 0
    current = project
    unchanged = [] if complete and len(unique_ids) > 1 else None
    for tid in unique_ids:
        # An unrelated failure can reopen a passed prerequisite after its dependent
        # already ran. Record that result against its original preflight, without approval.
        if tid in trials and (shared_cache.defer_integration or rc):
            first = ready[tid]
        rc = max(rc, finish(current, tid, files=snap, shared_cache=shared_cache, integration=integration,
                            probes=probes, prepared=first, unchanged=unchanged, interim=grouped and not complete,
                            trial=trials.get(tid)))
        first = None  # The previous task may have written a new status or evidence.
        # A pure replay on an already accepted task writes private evidence only.
        # Keep the original snapshot through that read phase. Always re-read the
        # last member and independently validate the final files and receipts.
        if (not rc and tid != unique_ids[-1] and not shared_cache.rescanned
                and current.task(tid).status == "accepted"):
            continue
        board_reads.invalidate()
        tpath = current.task(tid).path
        snap[tpath] = _hash_path(current.root, tpath)
        current = Project(current.root, today=current.today, previous=current)
    if not rc:
        for tid in unique_ids:
            if current.task(tid).status not in {"accepted", "delivered"}:
                raise ChimeraError(f"{tid}: status is not accepted or delivered. Verify again.")
        board_reads.recheck_inventories()
        # A single fresh task already performed the post-command scan. Reused
        # and combined requests still need an independent final tree comparison.
        final = working_files(current) if len(unique_ids) > 1 or not shared_cache.rescanned else snap
        drift = [p for p in _changed_paths(snap, final) if not matches(p, current.policy.artifacts_exclude)]
        if drift or shared_cache.directory_drift(current, final) or shared_cache.changed_outputs():
            raise ChimeraError("inputs changed during verification. Verify again on stable files.")
        for path, expected in shared_cache.evidence.items():
            result = _check_evidence(path, expected)
            # Later checks can create or update ignored outputs. Compare each
            # original receipt before binding it to the final shared snapshot.
            if (shared_cache.hidden_changed and path.name == "finish.json"
                    and result.get("external_inputs", {}) != shared_cache.external):
                if shared_cache.external:
                    result["external_inputs"] = shared_cache.external
                else:
                    result.pop("external_inputs", None)
                save(path, result)
        if unchanged:
            print("Evidence unchanged in .chimera/local/work/ · " + " ".join(f"{tid}/finish.json" for tid in unchanged))
    if plan:
        shared_cache.end(unique_ids, not rc)
    if plan and not rc:
        if complete:
            from . import review
            try:
                review.require(current, plan, "result", probes=probes)
            except ChimeraError as exc:
                activity.mark("pending")
                print(str(exc))
                return 1
            save_test_baseline(current, snap)
            save(planning.path(current, min(unique_ids)).with_name("request.json"),
                 planning.receipt(current, plan))
            basis = "task evidence only"
            if plan.get("review"):
                reviewers = [load(review.location(current, plan, stage))["by"] for stage in ("plan", "result")]
                basis = "independent plan and result reviews recorded by " + " and ".join(reviewers)
            if shared_cache.commands:
                ran, reused = [], []
                for item in shared_cache.values():
                    if item.execution.get("reason") == "shared":
                        continue
                    (reused if item.execution.get("reason") == "unchanged" else ran).append(item.check)
                label = "Combined checks" if grouped else "Checks"
                print(f"{label} · {shared_cache.executed} run · {len(reused)} reused")
                if ran and reused:
                    for heading, names in (("Ran", ran), ("Reused", reused)):
                        print(f"{heading}: " + _short(", ".join(sorted(names)), 120))
            live = [f"{tid}/{c['id']}" for tid in unique_ids for c in current.task(tid).meta["acceptance"]
                    if c["method"] == "manual" and "live" in c.get("proves", [])]
            extent = "live observations: " + ", ".join(live) if live else "project checks · no live trial recorded"
            activity.mark("verified")
            print("REQUEST VERIFIED · " + " ".join(unique_ids) + " · " + basis + " · " + extent
                  + " · Stop verification. " + ("Check delivery eligibility before sending." if plan.get("destinations")
                                                else "Report or follow authorized delivery."))
            if plan.get("destinations"):
                from .delivery import hint
                hint(current, plan, snap)
            local = state_dir(current).parent
            if (local / "retire").is_dir() or (local / "scratch/tasks").is_dir() or any(
                    (local / "work" / tid / "workspace.json").is_file() for tid in unique_ids):
                from .storage import after_success
                after_success(current, unique_ids, snap)
        elif not grouped:
            print("REQUEST PENDING · when all tasks are built run finish " + " ".join(plan["tasks"]))
    return rc
