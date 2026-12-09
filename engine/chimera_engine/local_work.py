"""Verification of local working files. The saved start is a baseline, never an identity."""
from __future__ import annotations

import copy
import datetime as dt
import errno
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from . import builtin
from .context import closure
from .fingerprint import task_checks
from .gate import readiness
from .policy import Policy
from .records import (
    FINISHED,
    ID_RE,
    PRUNE_DIRS,
    GitRef,
    ChimeraError,
    digest,
    find_drift,
    git,
    is_text,
    load_yaml,
    matches,
    parse,
    set_field,
)
from .verify import run_check, verify_task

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


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _git_user(root):
    try:
        proc = subprocess.run(["git", "config", "user.name"], cwd=root, capture_output=True, text=True)
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except OSError:
        return ""


def _is_pruned(path_str):
    parts = Path(path_str).parts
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


def working_files(project):
    files = {}
    for name in project.source.files(["."]):
        if _is_pruned(name):
            continue
        files[name] = _hash_path(project.root, name)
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
    if task is not None:
        names.update(task_checks(task))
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
    return matched, links


def revision(project, files, task=None):
    # Exclude knowledge dirs and artifacts.exclude so unrelated docs or component updates
    # do not invalidate manual observations, while still hashing governing intent,
    # dependencies, declared evidence files, and explicit manual covers files.
    knowledge = [d.rstrip("/") + "/**" for d in project.policy.knowledge_dirs]
    excluded = knowledge + project.policy.artifacts_exclude
    deliverables = {p: v for p, v in files.items() if not matches(p, excluded)}
    if task is None:
        return digest([None, deliverables])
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
    manual = [
        item
        for item in (task.meta.get("acceptance") or [])
        if isinstance(item, dict) and item.get("method") == "manual"
    ]
    evidence = evidence_hashes(project, files, manual)
    manual_covered = _manual_covered_hashes(project, files, manual)
    return digest([task.contract(), deliverables, governing, deps, evidence, manual_covered])


def finish_fingerprint(project, files, task=None):
    """Complete input fingerprint for finish/delivery freshness, including readiness, drift, and checked inputs."""
    base_rev = revision(project, files, task)
    checked, link_states = _checked_inputs(project, files, task)
    issues_errors, _ = project.issues()
    policy_state = {
        "checks": project.policy.checks,
        "always": project.policy.always,
        "waivers": project.policy.waivers,
    }
    if task is None:
        return digest([base_rev, checked, link_states, issues_errors, policy_state])
    start_path = state_dir(project) / task.id / "start.json"
    ready_errors = readiness(project, project, task, project.policy, local=True)
    if start_path.is_file():
        saved = load(start_path)
        previous = saved.get("files", {})
        changed = {p for p in files.keys() | previous.keys() if files.get(p) != previous.get(p)}
        start_problems = [] if (issues_errors or ready_errors) else compare_start(saved, baseline(project, task, files))
    else:
        changed = set()
        start_problems = ["missing start"]
    reconciled = sorted(task.links("reconciled"))
    drift = find_drift(project, changed, reconciled)
    return digest([
        base_rev,
        checked,
        link_states,
        issues_errors,
        ready_errors,
        start_problems,
        policy_state,
        reconciled,
        drift,
    ])


def finish_status(project, task):
    path = state_dir(project) / task.id / "finish.json"
    if not path.exists():
        return None, False
    last = load(path)
    files = working_files(project)
    expected = finish_fingerprint(project, files, task)
    recorded = last.get("finish_fingerprint", last.get("revision"))
    fresh = recorded == expected and last.get("observations") == observation_signature(path.parent)
    return last, fresh


def baseline(project, task, files):
    policy = project.policy
    required = closure(project, task.id)
    checks = set(task_checks(task)).union(policy.always)
    return {
        "contract": task.contract(),
        "records": {i: project.get(i).raw for i in required.full},
        "checks": {i: policy.checks.get(i) for i in sorted(checks)},
        "always": policy.always,
        "tests": {p: h for p, h in files.items() if matches(p, policy.acceptance_tests)},
        "files": files,
    }


def _ensure_active_status(project, task):
    """Repair task status to active when start.json exists from an interrupted start."""
    if task.status not in (FINISHED | {"active", "verified"}):
        set_field(project.root / task.path, "status", "active")
        return True
    return False


def start(project, task_id, *, restart=False, reason=None):
    task = project.task(task_id)
    path = state_dir(project) / task.id / "start.json"
    if path.exists() and not restart:
        if _ensure_active_status(project, task):
            print(f"Start already saved for {task.id}; repaired task status to active. The original requirements still apply.")
        else:
            print(f"Start already saved for {task.id}. The original requirements still apply.")
        return 0
    if restart and not is_text(reason):
        raise ChimeraError("--restart requires --reason explaining why the baseline changed")
    if task.status in FINISHED:
        raise ChimeraError(f"{task.id} is {task.status}. Create a task for new work.")
    errors, _ = project.issues()
    errors += readiness(project, project, task, project.policy, local=True)
    missing = set(project.policy.always) - project.policy.checks.keys()
    errors.extend(f"undefined required check {name}" for name in sorted(missing))
    if errors:
        raise ChimeraError("cannot start: " + "\n".join(errors))
    saved = baseline(project, task, working_files(project))
    if restart and path.exists():
        old = load(path)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        save(path.parent / "restarts" / f"{stamp}.json", old, first=False)
        changes = compare_start(old, saved)
        # Preserve the original file snapshot from the first start so earlier deliverable
        # changes still require coverage and drift reconciliation after a restart.
        saved["files"] = old["files"]
        saved["restarts"] = [
            *old.get("restarts", []),
            {"at": stamp, "reason": reason.strip(), "changes": changes},
        ]
        save(path, saved, first=False)
        set_field(project.root / task.path, "status", "active")
        print(f"Restarted {task.id}. Archived previous requirements and recorded reason.")
        return 0
    try:
        save(path, saved, first=True)
    except FileExistsError:
        _ensure_active_status(project, task)
        print(f"Start already saved for {task.id}.")
        return 0
    set_field(project.root / task.path, "status", "active")
    print(f"Started {task.id}. Saved the local requirements.")
    return 0


def compare_start(saved, now):
    problems = []
    before, after = saved["contract"], now["contract"]
    for field in before:
        if field in {"mode", "acceptance"}:
            continue
        if before[field] != after[field]:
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
    for key, label in (("checks", "check definition"), ("tests", "acceptance test")):
        for name, value in saved[key].items():
            if now[key].get(name) != value:
                problems.append(f"{label} changed or removed since start: {name}")
    for name in sorted(set(saved["always"]) - set(now["always"])):
        problems.append(f"required project check removed: {name}")
    return problems


def observe(project, task_id, criterion, result, note, *, by=None):
    task = project.task(task_id)
    folder = state_dir(project) / task.id
    if not ID_RE.fullmatch(criterion):
        raise ChimeraError("invalid criterion ID")
    if not (folder / "start.json").is_file():
        raise ChimeraError(f"start {task.id} before recording observations")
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
    at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    files = working_files(project)
    save(
        folder / "observations" / f"{criterion}.json",
        {
            "result": result,
            "note": note,
            "by": observer,
            "at": at,
            "revision": revision(project, files, task),
            "evidence": evidence_hashes(project, files, matched),
        },
    )
    if task.status == "accepted":
        set_field(project.root / task.path, "status", "active")
    print(f"Recorded {result} for {task.id}/{criterion} (by {observer} at {at}).")
    return 0


def direct_changes(project, files):
    if not project.source.git:
        return set(files), False
    try:
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=project.root, capture_output=True)
    except OSError:
        return set(files), False
    if head.returncode:
        return set(files), False
    tracked = git(project.root, "diff", "--relative", "--no-renames", "--name-only", "-z", "HEAD", "--", ".")
    new = git(project.root, "ls-files", "--others", "--exclude-standard", "-z", "--", ".")
    return {p for p in (tracked + new).split("\0") if p and not _is_pruned(p)}, True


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


def saved_requirements(project, task, files):
    path = state_dir(project) / task.id / "start.json"
    if not path.exists():
        raise ChimeraError(f"missing start for {task.id}. Use start before task work.")
    saved = load(path)
    previous = saved["files"]
    changed = {p for p in files.keys() | previous.keys() if files.get(p) != previous.get(p)}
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
    return saved, verifying, changed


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
    errors = []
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


def _failure_summary(result_dict):
    attempts = result_dict.get("attempts") or []
    if not attempts:
        return ""
    last = attempts[-1]
    tail = (last.get("tail") or "").strip().splitlines()
    detail = tail[0] if tail else (last.get("note") or "")
    return f" ({detail[:160]})" if detail else ""


def finish(project, task_id=None):
    task = project.task(task_id) if task_id else None
    folder = state_dir(project) / (task_id or "_direct")
    files = working_files(project)
    version = revision(project, files, task)
    finish_fp = finish_fingerprint(project, files, task)
    before_checked, before_links = _checked_inputs(project, files, task)
    observations = observation_signature(folder)
    errors, warnings = project.issues()
    gaps, notes, hints, results = [], [], [], {}
    covered_files, covered_patterns, observed_evidence = set(), [], []
    any_evidence = False
    restarts = []
    has_diff = False
    task_check_results = {}

    if task:
        saved, verifying, changed = saved_requirements(project, task, files)
        policy = verifying.policy
        restarts = saved.get("restarts", [])
        for entry in restarts:
            diff_text = "; ".join(entry.get("changes", [])) or "no contract or check changes"
            notes.append(f"restarted at {entry['at']}: {entry['reason']} ({diff_text})")
        if task.status == "cancelled":
            errors.append(f"{task.id} is cancelled")
        errors += readiness(project, project, task, project.policy, local=True)
        problems = [] if errors else compare_start(saved, baseline(project, task, files))
        if problems:
            notes.append(
                f"To revise requirements or checks, cancel {task.id} and open a new task, "
                f"or run: start --restart {task.id} --reason \"...\""
            )
        has_diff = True
    else:
        pending = pending_tasks(project)
        if pending:
            notes.append(
                f"pending task(s) not checked by direct finish: {', '.join(pending)} "
                "(run finish TASK-ID to finish a task)"
            )
        changed, has_diff = direct_changes(project, files)
        policy, problems = direct_policy(project, changed)

    if changed:
        by_path = {r.path: r.type for r in project.records.values()}
        governing_hits = []
        for p in sorted(changed):
            if matches(p, project.policy.artifacts_exclude):
                continue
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

    if not errors and task:
        verification = verify_task(verifying, task.id)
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
                if r.get("waiver"):
                    gaps.append(f"{c['id']}: waived check has no passing result")
    errors.extend(problems)

    for name in policy.always:
        spec = policy.checks.get(name)
        if spec is None:
            errors.append(f"undefined required project check: {name}")
            continue
        if name in task_check_results:
            r_dict = task_check_results[name]
        else:
            r_obj = run_check(project.root, name, spec)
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
        knowledge = [d.rstrip("/") + "/**" for d in project.policy.knowledge_dirs]
        controls = ["chimera.yml", ".gitignore", ".gitattributes"]
        exemptions = (
            controls
            + knowledge
            + project.policy.artifacts_exclude
            + project.policy.acceptance_tests
            + observed_evidence
        )
        uncovered = []
        for p in sorted(changed):
            if p not in covered_files and not matches(p, exemptions + covered_patterns):
                uncovered.append(p)
                gaps.append(f"no project check covers {p}")
        if uncovered:
            hints.append(
                "To cover files with a command check, set covers: (for example, covers: [\"src/**\"] or "
                "covers: [\"*\"] for a project-wide suite), or exclude generated files in artifacts.exclude."
            )

    if task:
        for msg in find_drift(project, changed, task.links("reconciled")):
            gaps.append(f"drift: {msg}")
    elif has_diff:
        for msg in find_drift(project, changed):
            warnings.append(f"drift: {msg}")

    after_files = working_files(project)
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
    stable = not changed_during and not links_changed and observations == observation_signature(folder)
    if changed_during:
        shown = ", ".join(changed_during[:5]) + (
            f" and {len(changed_during) - 5} more" if len(changed_during) > 5 else ""
        )
        gaps.append(f"working files changed during verification (add generated files to .gitignore or artifacts.exclude): {shown}")
    elif links_changed:
        gaps.append("link targets changed during verification. Run finish again.")
    elif not stable:
        gaps.append("observations changed during verification. Run finish again.")

    verdict = "failed" if errors else "unverified" if gaps else "verified"
    report = {
        "result": verdict,
        "task": task_id,
        "revision": version,
        "finish_fingerprint": finish_fp,
        "observations": observations,
        "restarts": restarts,
        "checks": results,
        "errors": errors,
        "unverified": gaps,
        "notes": notes + hints,
        "warnings": warnings,
    }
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
                set_field(project.root / task.path, "status", status)
    else:
        save(folder / "finish.json", report)
    print(f"{verdict.upper()} · {task_id or 'project checks'}")
    printed = set()
    for name, r in results.items():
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
    print(f"  Evidence: {(folder / 'finish.json').relative_to(project.root)}")
    return 0 if verdict == "verified" else 1
