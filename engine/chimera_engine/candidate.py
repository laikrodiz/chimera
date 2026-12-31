"""An exact copy of one accepted request, so a release can be verified while the project keeps moving.

Only files are fixed. This is not a sandbox: checks can still reach services, tools and absolute paths.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

from . import install, local_work as work, planning, reuse, review, rolling, storage
from .fingerprint import _executable
from .records import ChimeraError, Project, WorkTree, digest, matches_owns
from .retire import Snapshot, identity, in_use, require

RECEIPT = {"ref", "sha256", "version", "access", "behavior"}
STATUS = re.compile(rb"(?m)^status: [a-z]+(?=\r?$)")
STATES = (b"accepted", b"active", b"proposed", b"ready", b"verified", b"delivered", b"cancelled")
TOOL_CACHES = ("node_modules/.cache/", "node_modules/.vite/")
CACHES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".DS_Store"}
STATE = {".chimera/local/test-inputs.json", ".chimera/local/announced.json"}
NODE = {"node", "npm", "npx", "pnpm", "yarn"}


# Registration

def _registration(root):
    """The sealed owner record, or None for a folder that was never prepared here."""
    root = Path(root).resolve()
    if root.name != "files" or root.parts[-6:-2] != (".chimera", "local", "scratch", "releases"):
        return None
    if not root.parent.exists():
        return None
    data = storage.scratch_owner(root.parent)  # A lost marker must not turn a copy into an ordinary project.
    return data if "candidate" in data or not {"slot", "owner", "start"} <= data.keys() else None


def registered(root):
    """Git in the parent ignores this folder and would report no files. A damaged copy stays recognized."""
    try:
        return _registration(root) is not None
    except storage.ERRORS:
        return True


def open_root(root, today=None):
    try:
        data = _registration(root)
    except storage.ERRORS as exc:
        raise ChimeraError(f"damaged release copy {root}: {exc}") from exc
    if data is None:
        return None
    require("retiring" not in data, "this release copy is being removed. Prepare a new release")
    return _project(root, today)


def _project(root, today=None):
    source = WorkTree(root)
    source.git = False
    return Project(root, today=today, source=source)


def _parent(project):
    return Project(project.root.parents[5], today=project.today)


# Exact inputs

def _accepted(project, tid):
    """Current authority for a finished request. It never depends on unrelated project files."""
    plan = planning.checked(project, tid)
    require(plan, f"{tid} needs a planned, accepted request")
    require(not reuse.incomplete(project, plan).exists(), f"{tid}: interrupted verification")
    for stage in ("plan", "result") if plan.get("review") else ():
        path = review.location(project, plan, stage)
        require((work.state_dir(project) / tid / "start.json").is_file() and path.is_file()
                and storage.read(path).get("approved") is True, f"{tid}: {stage} approval is missing or withdrawn")
    if plan.get("review"):
        review.require(project, plan, "plan")
    reports = {}
    for key in plan["tasks"]:
        folder = work.state_dir(project) / key
        reports[key] = storage.completed(project, folder)
        require(reports[key].get("observations") == work.observation_signature(folder),
                f"{key}: observations changed after acceptance")
    snapshots = {r.get("review_snapshot") for r in reports.values()}
    require(len(snapshots) == 1 and None not in snapshots, f"{tid}: no exact record of the accepted files")
    return plan, reports, digest([*snapshots, planning.receipt(project, plan)])


def _inventory(project, plan, reports, source):
    """Find the accepted file list. The saved digest proves it, so a wrong guess cannot pass."""
    accepted = next(iter(reports.values()))["review_snapshot"]

    def normal(owner):
        return review.task_status_files(owner, plan, work.working_files(owner), executing=True)

    current = normal(project)
    choices = [current]
    for tid in plan["tasks"]:
        files = dict(storage.read(work.state_dir(project) / tid / "start.json")["files"])
        for key, report in reports.items():
            task = project.task(key)
            owned = work._task_scope_patterns(task) + work._task_extra_patterns(task)
            files = {p: h for p, h in files.items() if not matches_owns(p, owned)}
            files.update(report.get("verified_files", {}))
        for key in plan["tasks"]:
            files[project.task(key).path] = current[project.task(key).path]
        # On 2.24 retain only changed neighbouring task records. On earlier
        # versions an exact retained tree may be necessary if records changed.
        files.update(reports[min(plan["tasks"])].get("concurrent_records", {}))
        choices.append(files)
    if source:
        other = Project(source, today=project.today) if (source / ".git").exists() else _project(source, project.today)
        if all(key in other.records for key in plan["tasks"]):
            choices.append(normal(other))
    for files in choices:
        if digest(files) == accepted:
            return files
    raise ChimeraError("the accepted file list cannot be proved. Use --source with an exact archive of that version")


def _bytes(root, name, expected):
    """Exact content from HEAD, or a record whose status alone moved on. The hash decides."""
    mode, _, value = expected.partition(":")
    found = []
    if (root / name).is_file():
        found.append((root / name).read_bytes())
    try:
        shown = subprocess.run(["git", "show", f"HEAD:./{name}"], cwd=root, capture_output=True)
        if not shown.returncode:
            found.append(shown.stdout)
    except OSError:
        pass
    for raw in found:
        for content in (raw, *(STATUS.sub(b"status: " + s, raw, count=1) for s in STATES)):
            if work.hashlib.sha256(content).hexdigest() == value:
                return content, int(mode, 8) & 0o7777


def _materialize(roots, files, dest):
    direct, missing = {root: {} for root in roots}, []
    for name, expected in files.items():
        for root in roots:
            path = root / name
            if (path.is_symlink() or path.is_file()) and work._hash_path(root, name) == expected:
                direct[root][name] = expected
                break
        else:
            exact = None if expected.startswith("link:") else next(
                (b for root in roots if (b := _bytes(root, name, expected))), None)
            if exact is None:
                missing.append(name)
                continue
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(exact[0])
            path.chmod(exact[1])
    require(not missing, "original content no longer available: " + ", ".join(missing[:5])
            + (f" and {len(missing) - 5} more" if len(missing) > 5 else "")
            + ". Use --source with an exact archive of the accepted version")
    for root, names in direct.items():
        rolling.copy_inputs(root, names, dest)
    require(rolling.worker_files(dest) == files, "the copy does not reproduce the accepted files")


def _isolate(project, plan, reports, files, dest):
    """Stop when a required check used, or would load, project content outside the copy."""
    # Recomputing the recorded inputs inside the copy exposes ignored files and nested repositories.
    seen = reuse.extra_inputs(_project(dest, project.today), plan, files)
    require(all(r.get("external_inputs", {}) == seen for r in reports.values()),
            "the accepted checks used ignored files or nested repositories that a copy cannot prove")
    tasks = [project.task(t) for t in plan["tasks"]]
    names = set(planning.request_checks(project.policy, tasks, plan["integration"])) | set(project.policy.always)
    node = False
    for name in names:
        command = project.policy.checks.get(name, {}).get("command")
        if command:
            exe = _executable(project.root, command)
            require(not exe.is_relative_to(project.root) or exe.relative_to(project.root).as_posix() in files,
                    f"{name}: {command[0]} exists only in the project folder, so the copy cannot run it")
            node |= exe.name in NODE
    rolling.isolated_checks(project, dest, names)
    require(not node or not (project.root / "node_modules").exists() or (dest / "node_modules").is_dir(),
            "node_modules cannot be copied, so checks would load live project packages")


def _require_origin(project):
    # A copy consults one authority. A second level would miss changes in the original.
    require(not registered(project.root), "prepare the release from the original project")


def prepare(project, name, tid, source=None):
    _require_origin(project)
    require(isinstance(name, str) and storage.LABEL.fullmatch(name), "use a short release name without directories")
    slot = install.target(storage.local(project), "scratch/releases/" + name)
    require(not os.path.lexists(_kept(project, name)), f"release {name} was already archived. Use a new name")
    source = Path(source).resolve() if source else None
    require(source is None or source.is_dir(), "--source must be a folder")
    with reuse.claim_lock(project, [tid]) as project:
        plan, reports, binding = _accepted(project, tid)
        if os.path.lexists(slot):
            copy = open_root(slot / "files", project.today)
            require(copy, f"release folder {name} is already in use")
            require(_registration(copy.root)["candidate"]["binding"] == binding,
                    f"release {name} holds another version. Use a new name")
            guard(copy, "verify")
            return copy.root
        _clear(project)
        for other in storage.slots(project, "releases"):
            if registered(other / "files"):
                previous = storage.scratch_owner(other).get("candidate", {})
                require(previous.get("binding") != binding,
                        f"approved version already open in {other.name}. Resume that name or close it first")
        files = _inventory(project, plan, reports, source)
        for key in plan["tasks"]:
            waiting = work.unverified_sibling_exemptions(project, project.task(key), files=files)
            require(not waiting, "the accepted version contains another task's unfinished work: "
                    + ", ".join(waiting[:5]))
        slot.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=slot.parent.parent) as tmp:
            staged = Path(tmp).resolve() / "slot"
            root = staged / "files"
            root.mkdir(mode=0o700, parents=True)
            _materialize([project.root, *([source] if source else [])], files, root)
            _isolate(project, plan, reports, files, root)
            links = {p: os.readlink(root / p) for p in _members(root)[1]}
            work.save(staged / "owner.json", dict(
                slot=slot.as_posix(), owner=identity(root), start=None,
                candidate=dict(task=tid, binding=binding, files=files, links=links,
                               modules=_modules(root))), first=True)
            require(_accepted(project, tid)[2] == binding, "approval changed while the copy was made")
            staged.rename(slot)
    return slot / "files"


# Guard

def _authority(project):
    """Rules in force and every existing setting. An unrelated new check may still join the parent."""
    policy = dict(project.policy.data)
    checks = policy.pop("checks", None) or {}
    rules = {r.id: r.raw for r in project.records.values()
             if r.type in {"rule", "policy", "decision"} and project.effective(r)}
    return policy, rules, checks


def _unexpected(project, files):
    """Everything approved must be intact. Only new task records may join it."""
    now = work.working_files(project)
    records = {r.path for r in project.records.values() if r.type == "task"}
    return sorted(p for p in now.keys() | files.keys()
                  if now.get(p) != files.get(p) and (p in files or p not in records))


def _issues(project, saved):
    issues = []
    try:
        if changed := _unexpected(project, saved["files"]):
            issues.append("release copy changed: " + ", ".join(changed[:5]))
        if _modules(project.root) != saved["modules"]:
            issues.append("node_modules changed after this copy was made")
    except storage.ERRORS as exc:
        issues.append(f"release copy cannot be read: {exc}")
    try:
        parent = _parent(project)
        _require_origin(parent)
        if _accepted(parent, saved["task"])[2] != saved["binding"]:
            issues.append(f"{saved['task']} was verified or reviewed again after this copy was made")
        (policy, rules, checks), (now, current, added) = _authority(project), _authority(parent)
        issues.extend(f"{name} changed after this copy was made" for name, same in (
            ("chimera.yml", policy == now and all(added.get(k) == v for k, v in checks.items())),
            ("a governing record", rules == current)) if not same)
        engine = [p for p in saved["files"] if p.startswith(".chimera/")]
        if any(not (parent.root / p).is_file() or work._hash_path(parent.root, p) != saved["files"][p] for p in engine):
            issues.append("the project's Chimera changed after this copy was made")
    except storage.ERRORS as exc:
        issues.append(f"source approval no longer holds: {exc}")
    return issues


def guard(project, phase):
    """Recheck the copy and its authority. After an effect, report problems without hiding the effect."""
    require(phase in {"verify", "before", "after"}, "unknown guard phase")
    try:
        data = _registration(project.root)
        issues = _issues(project, data["candidate"]) if data else []
    except storage.ERRORS as exc:
        issues = [f"damaged release copy: {exc}"]
    if issues and phase != "after":
        raise ChimeraError("release stopped: " + "; ".join(issues))
    return issues


# Evidence and cleanup

def _kept(parent, name):
    return install.target(storage.local(parent), "deliveries/" + name)


def _evidence(root, files):
    """Verification records of the copy, plus the task records created for this release."""
    state = root / ".chimera/local"
    found = {p.relative_to(state).as_posix(): p for folder in ("work", "amendments", "baselines")
             for p in (state / folder).rglob("*.json") if "engineer" not in p.relative_to(state).parts}
    project = _project(root)
    found.update({"records/" + r.path: root / r.path for r in project.records.values()
                  if r.type == "task" and r.path not in files})
    return found


def _hashes(paths):
    return {k: work.hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()}


def _modules(root):
    """One digest for copied dependencies and their links. Tool caches may change."""
    base = root / "node_modules"
    return digest({name: work._hash_path(base, name) for p in base.rglob("*") if p.is_symlink() or p.is_file()
                   if not ("node_modules/" + (name := p.relative_to(base).as_posix())).startswith(TOOL_CACHES)})


def _members(root):
    """Every file and link, without following or changing anything."""
    files, links = [], []
    for folder, dirs, names in os.walk(root):
        for name in (*dirs, *names):
            path = Path(folder) / name
            info = path.lstat()
            rel = path.relative_to(root).as_posix()
            if stat.S_ISLNK(info.st_mode):
                links.append(rel)
            elif not stat.S_ISDIR(info.st_mode):
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"linked or special file kept: {rel}")
                files.append(rel)
    return files, links


def _unknown(project, saved, names):
    """Git and the project ignore some files. A person may still need them, so name each one."""
    evidence = _evidence(project.root, saved["files"])
    known = saved["files"].keys() | {k.removeprefix("records/") for k in evidence}
    known |= {".chimera/local/" + k for k in evidence}
    known |= {p for spec in project.policy.checks.values() for p in spec.get("outputs", [])}
    modules = _modules(project.root) == saved["modules"]
    return sorted(p for p in names if p not in known and not CACHES & set(Path(p).parts)
                  and not p.startswith(TOOL_CACHES) and not (modules and p.startswith("node_modules/"))
                  and p not in STATE)


def _abandoned(project, saved):
    """Only cancelled work that never recorded a live effect may be archived without a receipt."""
    for record in project.records.values():
        if record.type == "task" and record.path not in saved["files"]:
            require(record.status == "cancelled", f"{record.id} is {record.status}. Record its receipt or cancel it")
            folder = work.state_dir(project) / record.id
            require(not any((folder / n).exists() for n in ("delivery.json", "delivery-observed.json")),
                    f"{record.id} may already be sent. Reconcile it with a receipt")


def preserve(project, receipt):
    """Save the evidence in the parent. Use receipt=None only for a release that was cancelled."""
    data = _registration(project.root)
    require(data, "not a prepared release copy")
    slot, saved = project.root.parent, data["candidate"]
    if receipt is None:
        _abandoned(project, saved)
    else:
        require(isinstance(receipt, dict) and set(receipt) == RECEIPT, "a delivery receipt has exactly: "
                + ", ".join(sorted(RECEIPT)))
    target = _kept(_parent(project), slot.name)
    paths = _evidence(project.root, saved["files"])
    record = dict(release=slot.name, task=saved["task"], binding=saved["binding"], owner=data["owner"],
                  receipt=receipt, evidence=_hashes(paths))
    if target.exists():
        require(storage.read(target / "delivery.json") == record, f"different evidence already saved for {slot.name}")
        return target
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp).resolve() / "delivery"
        for name, path in paths.items():
            copy = staged / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(path.read_bytes())
        require(_hashes({k: staged / k for k in paths}) == record["evidence"], "evidence changed while saving")
        work.save(staged / "delivery.json", record)
        staged.rename(target)
    return target


def retire(parent, name):
    """Remove only a preserved, idle and otherwise unchanged copy. Any doubt keeps every file."""
    require(storage.LABEL.fullmatch(name), "use a short release name without directories")
    slot = install.target(storage.local(parent), "scratch/releases/" + name)
    root, marker = slot / "files", slot / "owner.json"
    if not slot.exists():
        return
    if not root.exists():  # A crash can split removal of files/, its marker and the empty slot.
        require("retiring" in storage.read(marker) if marker.exists() else not any(slot.iterdir()),
                "release files are missing")
        marker.unlink(missing_ok=True)
        slot.rmdir()
        return
    data = _registration(root)
    require(data and "candidate" in data, "not a prepared release copy")
    kept, saved = _kept(parent, name), data["candidate"]
    require((kept / "delivery.json").is_file(), "preserve the delivery evidence first")
    record = storage.read(kept / "delivery.json")
    require(record["owner"] == data["owner"], "saved evidence belongs to another copy")
    require(not in_use([root]), "release copy is in use")
    if "retiring" in data:
        tree = Snapshot.read(root)
        require(tree.members() <= set(data["retiring"]), "changed or extra files after interruption")
        return storage.discard(tree)
    require(_hashes(_evidence(root, saved["files"])) == record["evidence"]
            == _hashes({k: kept / k for k in record["evidence"]}), "evidence changed after it was saved")
    # An interrupted earlier attempt may already have removed some recorded links, and nothing else.
    names, present = _members(root)
    gone = saved["links"].keys() - set(present)
    copy = _project(root)
    changed = _unexpected(copy, {p: h for p, h in saved["files"].items() if p not in gone})
    changed += _unknown(copy, saved, names) + [p for p in present if saved["links"].get(p) != os.readlink(root / p)]
    require(not changed, "unexpected files kept: " + ", ".join(changed[:5]))
    try:
        for link in present:
            (root / link).unlink()
        tree = Snapshot.read(root)
        require(sorted(tree.files) == sorted(names), "files appeared during cleanup")
        work.save(marker, dict(data, retiring=sorted(tree.members())))
    except BaseException:
        for link in present:
            if not os.path.lexists(root / link):
                (root / link).symlink_to(saved["links"][link])
        raise
    storage.discard(tree)


def _clear(project):
    """A finished copy cannot remove itself while its own command runs. The next release does."""
    for slot in storage.slots(project, "releases"):
        if _kept(project, slot.name).exists():
            try:
                retire(project, slot.name)
            except storage.ERRORS as exc:
                print(f"Storage kept: {slot.name} ({exc})", file=storage.sys.stderr)
