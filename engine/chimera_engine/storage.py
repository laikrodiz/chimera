"""Private storage lifecycle. No scans on startup, no policy over arbitrary project output."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from subprocess import SubprocessError
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from . import VERSION, builtin, consent, install, local_work as work, planning
from .records import ChimeraError, FINISHED, ID_RE, digest, git, matches_owns
from .retire import Snapshot, identity, in_use, require, verify_archive

ERRORS = (OSError, ValueError, ChimeraError, SubprocessError, BadZipFile, KeyError, TypeError, AttributeError)
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


def local(project):
    return install.target(project.root, ".chimera/local")


def read(path):
    require(path.is_file() and path.resolve() == path, "missing or redirected record")
    value = work.load(path)
    require(isinstance(value, dict), "invalid storage record")
    return value


def workspace(root, files):
    return dict(
        schema=1, owner=identity(root), scratch=identity(root / ".chimera/local/scratch"), wave=digest(files)
    )


def collected(root, base, changes):
    marker = root.with_name("workspace.json")
    if marker.is_file():
        try:
            entry = workspace(root, base)
            if read(marker) == entry:
                work.save(marker, dict(entry, collected=changes))
        except ERRORS as exc:
            print(f"Worker kept: {exc}", file=sys.stderr)


def completed(project, folder):
    plan = read(folder / "plan.json")
    require(
        plan.get("tasks") and folder.name in plan["tasks"] and all(ID_RE.fullmatch(t) for t in plan["tasks"]),
        "unknown request",
    )
    receipt = read(folder.parent / min(plan["tasks"]) / "request.json")
    require(receipt == planning.receipt(project, plan), "full verification pending")
    require(
        all(project.task(t).status in {"accepted", "delivered"} for t in plan["tasks"]), "request still active"
    )
    report = read(folder / "finish.json")
    require(report.get("result") == "verified" and report.get("task") == folder.name, "task not verified")
    return report


def safe_copy(project, folder, current):
    """Retire only a registered copy whose exact edits were collected and verified."""
    root = folder / "engineer"
    base = read(folder / "wave.json")
    data = dict(read(folder / "workspace.json"))
    changes = data.pop("collected", None)
    require(data == workspace(root, base) and changes, "no matching collection receipt")
    verified = completed(project, folder).get("verified_files", {})
    expected = {**base, **changes}
    tree = Snapshot.read(root, expected)
    require(all(tree.files.get(k) == v for k, v in expected.items()), "worker changed since collection")
    require(
        all(
            verified.get(k) == current.get(k) == h
            and install.target(project.root, k).is_file()
            and work._hash_path(project.root, k) == h
            for k, h in changes.items()
        ),
        "collected edits differ from verified files",
    )
    parents = {str(parent) + "/" for key in expected for parent in Path(key).parents}
    require(
        all(
            n in parents or n == ".chimera/local/" or n.startswith(".chimera/local/scratch/")
            for n in tree.directories()
        ),
        "additional worker directory",
    )
    return tree


def scratch_owner(slot):
    data = read(slot / "owner.json")
    require(
        data["owner"] == identity(slot / "files") and data["slot"] == slot.as_posix(),
        "unregistered or replaced scratch directory",
    )
    return data


def scratch_slot(project, task):
    part = f"tasks/{task}" if task else "direct"
    return install.target(local(project), f"scratch/{part}")


def task_start(project, tid):
    return digest(read(local(project) / "work" / tid / "start.json")) if tid else None


def slots(project, group):
    parent = install.target(local(project), f"scratch/{group}")
    if not parent.is_dir():
        return []
    return sorted(p for p in parent.iterdir() if p.is_dir() and not p.is_symlink())


def release_order(project, held=None):
    sealed = []
    for slot in slots(project, "releases"):
        try:
            data = scratch_owner(slot)
            require(isinstance(data.get("sequence"), int) and data.get("contents"), "not sealed")
            sealed.append((data["sequence"], slot))
        except ERRORS as exc:
            if held is not None:
                held.append(dict(path=slot.relative_to(project.root).as_posix(), reason=str(exc)))
    return sorted(sealed, reverse=True)


def expired(project, held=None):
    order = release_order(project, held)
    if not order:
        return []
    cutoff = order[min(1, len(order) - 1)][0]
    if held is not None:
        for sequence, slot in order:
            if sequence >= cutoff:
                held.append(dict(path=slot.relative_to(project.root).as_posix(), reason="latest successful build"))
    return [slot for sequence, slot in order if sequence < cutoff]


def discard(tree):
    tree.remove()
    slot = tree.path.parent
    if tree.path.name == "files":
        (slot / "owner.json").unlink()
        slot.rmdir()


def release_copy(slot):
    sealed = scratch_owner(slot)
    tree = Snapshot.read(slot / "files")
    require(sealed.get("contents") == digest([tree.files, tree.directories()]), "release changed after completion")
    return tree


def scratch(project, args):
    label = args.release if args.release is not None else args.released
    if label is not None:
        require(LABEL.fullmatch(label), "use a short release name without directories")
        slot = install.target(local(project), "scratch/releases/" + label)
    else:
        if args.task is not None:
            require(
                ID_RE.fullmatch(args.task) and project.task(args.task).status == "active",
                "scratch needs an active task",
            )
        slot = scratch_slot(project, args.task)
    root = slot / "files"
    marker = slot / "owner.json"
    if args.released is not None:
        data = scratch_owner(slot)
        if "sequence" not in data:
            tree = Snapshot.read(root)
            require(tree.files, "cannot seal an empty release")
            order = release_order(project)
            data.update(
                sequence=order[0][0] + 1 if order else 1, contents=digest([tree.files, tree.directories()])
            )
            work.save(marker, data)
        else:
            release_copy(slot)
        print(f"Sealed {label}")
        old = expired(project)
        retire(project, [(p / "files", lambda p=p: release_copy(p)) for p in old])
        return
    start = task_start(project, args.task)
    if not slot.exists():
        slot.mkdir(mode=0o700, parents=True)
        root.mkdir(mode=0o700)
        work.save(marker, dict(slot=slot.as_posix(), owner=identity(root), start=start), first=True)
    owner = scratch_owner(slot)
    require("sequence" not in owner, "release already sealed")
    require(owner.get("start") == start, "older task scratch remains. Inspect it before reuse")
    if owner.pop("finished", False):
        work.save(marker, owner)
    print(root)


def protected(project, paths):
    """Keep live previews, tracked files, references and evidence even inside disposable areas."""
    if not paths:
        return {}
    reasons = {p: "redirected or missing" for p in paths if p.resolve() != p or not p.is_dir()}
    paths = [p for p in paths if p not in reasons]
    reasons.update({p: "in use" for p in in_use(paths)})
    refs = set()
    if project.source.git:
        refs.update(git(project.root, "ls-files", "--cached", "-z", "--", ".chimera/local").split("\0"))
    patterns = [
        p
        for task in project.records.values()
        if task.type == "task"
        for c in task.meta.get("acceptance", [])
        if isinstance(c, dict)
        for p in c.get("evidence", [])
        if isinstance(p, str)
    ]
    for spec in project.policy.checks.values():
        patterns.extend(p for key in ("files", "covers") for p in spec.get(key, []) if ".chimera" in p)
        if spec.get("builtin") == "links":
            for matches in builtin.select(project.root, spec["files"]).values():
                for name in matches:
                    for target, inside, exists in builtin.link_targets(project.root, name):
                        if inside and exists:
                            dest = (project.root / name).parent / target
                            refs.add(dest.resolve().relative_to(project.root).as_posix())
    policy = json.dumps(project.policy.data, default=str)
    for path in paths:
        prefix = path.relative_to(project.root).as_posix()
        if (
            prefix in policy
            or any(prefix in r.raw for r in project.records.values())
            or any(n == prefix or n.startswith(prefix + "/") for n in refs)
            or (
                patterns
                and any(matches_owns(p.relative_to(project.root).as_posix(), patterns) for p in path.rglob("*"))
            )
        ):
            reasons[path] = "referenced by the project, a check or Git"
    return reasons


def retire(project, entries):
    """Automatic maintenance never changes the verification result."""
    if not entries:
        return
    try:
        busy = protected(project, [p for p, _ in entries])
    except ERRORS as exc:
        print(f"Storage kept: {exc}", file=sys.stderr)
        return
    for path, validate in entries:
        try:
            require(path not in busy, busy.get(path))
            discard(validate())
        except ERRORS as exc:
            print(f"Storage kept: {path} ({exc})", file=sys.stderr)


def after_success(project, ids, current):
    try:
        entries = []
        for tid in ids or [None]:
            slot = scratch_slot(project, tid)
            if slot.exists():
                try:
                    data = scratch_owner(slot)
                    require(data.get("start") == task_start(project, tid), "retained earlier diagnostics")
                    data["finished"] = True
                    work.save(slot / "owner.json", data)
                    entries.append((slot / "files", lambda slot=slot: finished_scratch(project, slot).tree))
                except ERRORS as exc:
                    print(f"Storage kept: {slot} ({exc})", file=sys.stderr)
            if tid:
                folder = local(project) / "work" / tid
                worker = folder / "engineer"
                if worker.exists() and (folder / "workspace.json").exists():
                    entries.append((worker, lambda f=folder: safe_copy(project, f, current)))
        retire(project, entries)
    except ERRORS as exc:
        print(f"Storage kept: {exc}", file=sys.stderr)


@dataclass
class Candidate:
    tree: Snapshot
    action: str
    save: dict
    deleted: list
    binding: str

    def recovery(self):
        return ".chimera/local/recovery/" + self.tree.path.parent.name + "-" + self.tree.fingerprint[:20] + ".zip"

    def summary(self, project):
        return dict(
            path=self.tree.path.relative_to(project.root).as_posix(),
            action=self.action,
            recovery=self.recovery() if self.action == "archive" else None,
            bytes=self.tree.size(self.tree.files),
            recovery_bytes=self.tree.size(self.save),
            files=len(self.tree.files),
            saved=len(self.save),
            deleted=len(self.deleted),
        )


def finished_scratch(project, slot):
    owner = scratch_owner(slot)
    require(owner.get("finished") is True, "unfinished or failed checks")
    if slot != scratch_slot(project, None):
        require(
            ID_RE.fullmatch(slot.name) and task_start(project, slot.name) == owner.get("start"),
            "earlier diagnostics",
        )
        completed(project, local(project) / "work" / slot.name)
    return Candidate(Snapshot.read(slot / "files"), "remove", {}, [], digest(owner))


def archive_copy(project, path, archived):
    folder = path.parent
    tid = folder.name
    require(ID_RE.fullmatch(tid), "unknown task")
    task = project.task(tid)
    require(task.status in FINISHED, "task still active")
    if not archived and task.status != "cancelled":
        completed(project, folder)
    wave = read(folder / "wave.json")
    require(
        wave
        and all(
            isinstance(v, str) and k and "\\" not in k and ".." not in Path(k).parts and not Path(k).is_absolute()
            for k, v in wave.items()
        ),
        "invalid dispatch manifest",
    )
    tree = Snapshot.read(path)
    require("CHIMERA-RECOVERY.json" not in tree.entries, "reserved recovery name")
    # Keep all edits, even ones that were integrated. Omit only unchanged inputs still in the project.
    save = {}
    for key, stamp in tree.files.items():
        dest = project.root / key
        if (
            wave.get(key) != stamp
            or not dest.is_file()
            or dest.resolve() != dest
            or work._hash_path(project.root, key) != stamp
        ):
            save[key] = stamp
    deleted = sorted(wave.keys() - tree.files.keys())
    binding = digest([wave, task.raw, sorted(save), archived])
    return Candidate(tree, "archive", save, deleted, binding)


def recoverable(project, item):
    tree = item.tree
    recovery = install.target(local(project), "recovery")
    recovery.mkdir(mode=0o700, exist_ok=True)
    target = install.target(project.root, item.recovery())
    directories = tree.directories()
    manifest = json.dumps(
        dict(source=str(tree.path.relative_to(project.root)), files=item.save, removed=item.deleted),
        sort_keys=True,
    ).encode()
    if target.exists():
        verify_archive(target, item.save, directories, manifest)
    else:
        with tempfile.TemporaryDirectory(dir=recovery) as tmp:
            stage = Path(tmp) / "recovery.zip"
            stage.touch(mode=0o600)
            with ZipFile(stage, "w", ZIP_DEFLATED, strict_timestamps=False) as archive:
                archive.writestr("CHIMERA-RECOVERY.json", manifest)
                for key in directories:
                    archive.write(tree.path / key, key)
                for key in item.save:
                    archive.write(tree.path / key, key)
            verify_archive(stage, item.save, directories, manifest)
            with stage.open("rb") as stream:
                os.fsync(stream.fileno())
            os.link(stage, target)
    return target


def candidates(project):
    root = local(project)
    sources, held = [], []
    for pattern, archived in [("work/*/engineer", False), ("amendments/*/*/.chimera/local/work/*/engineer", True)]:
        for path in sorted(root.glob(pattern)):
            sources.append((path, lambda path=path, old=archived: archive_copy(project, path, old)))
    for slot in expired(project, held):
        sources.append(
            (slot / "files", lambda slot=slot: Candidate(release_copy(slot), "remove", {}, [], "sealed"))
        )
    direct = scratch_slot(project, None)
    for slot in ([direct] if direct.is_dir() else []) + slots(project, "tasks"):
        sources.append((slot / "files", lambda slot=slot: finished_scratch(project, slot)))
    try:
        busy = protected(project, [p for p, _ in sources])
    except ERRORS as exc:
        busy = {p: str(exc) for p, _ in sources}
    items = []
    for path, inspect in sources:
        rel = path.relative_to(project.root).as_posix()
        try:
            require(path not in busy, busy.get(path))
            require(path.resolve() == path and path.is_dir(), "unsafe directory")
            items.append(inspect())
        except ERRORS as exc:
            held.append(dict(path=rel, reason=str(exc)))
    return items, held


def clean(project, reply):
    pending = consent.pending_path(project.root, "clean")
    if reply:
        approved = consent.take_reply(pending, *reply, "clean")
        if approved is None:
            return dict(result="Cancelled. No changes made.")
    else:
        pending.unlink(missing_ok=True)
    items, held = candidates(project)
    summaries = [i.summary(project) for i in items]
    key = digest([VERSION, str(project.root), summaries, [(i.tree.fingerprint, i.binding) for i in items]])
    if not reply:
        result = dict(
            root=str(project.root),
            candidates=summaries,
            held=held,
            bytes=sum(i["bytes"] for i in summaries),
            recovery_bytes=sum(i["recovery_bytes"] for i in summaries),
        )
        if items:
            result.update(
                id=consent.offer(pending, key, "clean"),
                question="Do you want me to clean up these copies now? Reply Yes or No.",
            )
        return result
    require(items and approved == key, "cleanup preview changed. Preview again")
    backups = [str(recoverable(project, i).relative_to(project.root)) for i in items if i.action == "archive"]
    require(not protected(project, [i.tree.path for i in items]), "copy now in use")
    for item in items:
        discard(item.tree)
    return dict(result="Cleaned", paths=[s["path"] for s in summaries], recovery=backups)


def run(project, args):
    require(project.policy.workflow == "local", "storage management requires the local workflow")
    require(
        not any(p.name == "local" and p.parent.name == ".chimera" for p in (project.root, *project.root.parents)),
        "manage storage in the main project, not inside a worker or a scratch directory",
    )
    if args.command == "scratch":
        scratch(project, args)
    else:
        try:
            print(json.dumps(clean(project, args.reply), indent=2))
        except ERRORS as exc:
            raise ChimeraError(f"cleanup stopped: {exc}") from exc
    return 0
