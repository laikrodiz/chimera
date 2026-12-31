"""Private storage lifecycle. No scans on startup, no policy over arbitrary project output."""

from __future__ import annotations

import heapq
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
    if not os.path.lexists(marker):
        return False  # Older copies have no registration and cannot be auto-retired.
    entry = workspace(root, base)
    receipt = dict(entry, collected=changes)
    previous = read(marker)
    if previous != receipt:
        require(previous == entry, "worker registration changed during collection")
        work.save(marker, receipt)
    return read(marker) == receipt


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


def safe_copy(project, folder, current, *, removing=False):
    """Retire only a registered copy whose exact edits were collected and verified."""
    require(not os.path.lexists(folder / "collecting.json"), "interrupted collection pending")
    root = folder / "engineer"
    base = read(folder / "wave.json")
    data = dict(read(folder / "workspace.json"))
    changes = data.pop("collected", None)
    if removing:
        # The recorded scratch directory may already have been removed.
        require(data.get("owner") == identity(root) and data.get("wave") == digest(base) and changes,
                "collection changed during removal")
    else:
        require(data == workspace(root, base) and changes, "no matching collection receipt")
    verified = completed(project, folder).get("verified_files", {})
    expected = {**base, **changes}
    tree = Snapshot.read(root, expected)
    if not removing:
        for name, value in expected.items():
            require(tree.files.get(name) == value, f"worker changed since collection: {name!r}")
    require(
        all(
            verified.get(k) == h and (current is None or current.get(k) == h)
            and install.target(project.root, k).is_file()
            and work._hash_path(project.root, k) == h
            for k, h in changes.items()
        ),
        "collected edits differ from verified files",
    )
    parents = {str(parent) + "/" for key in expected for parent in Path(key).parents}
    for name in tree.directories():
        require(name in parents or name == ".chimera/local/" or name.startswith(".chimera/local/scratch/"),
                f"additional worker directory: {name!r}")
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
    pending = ticket(project, root)
    if not os.path.lexists(slot):
        # A person may already have removed the entire slot. Only forget our own valid marker.
        for stale in (pending, pending.with_suffix(".held")):
            if stale.is_file():
                read_ticket(project, stale)
                stale.unlink()
    if slot.is_dir() and pending.is_file():
        retire(project, [root])
    require(not os.path.lexists(pending) and not os.path.lexists(pending.with_suffix(".held")),
            "cleanup pending. Stop live use and inspect the retained files before reuse")
    if args.released is not None:
        data = scratch_owner(slot)
        if "candidate" in data:
            from . import candidate
            if "retiring" not in data and not candidate._kept(project, label).exists():
                candidate.preserve(candidate.open_root(root), None)
            candidate.retire(project, label)
            print(f"Retired {label}")
            return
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
        retire(project, [p / "files" for p in old])
        return
    start = task_start(project, args.task)
    if not slot.exists():
        slot.mkdir(mode=0o700, parents=True)
        root.mkdir(mode=0o700)
        work.save(marker, dict(slot=slot.as_posix(), owner=identity(root), start=start), first=True)
    owner = scratch_owner(slot)
    require("sequence" not in owner, "release already sealed")
    require("candidate" not in owner, "resume this release with --from TASK-ID")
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


def ticket(project, path):
    return install.target(local(project), "retire/" + digest(path.relative_to(project.root).as_posix()) + ".json")


def read_ticket(project, marker):
    require(marker.lstat().st_nlink == 1, "linked retirement record")
    data = dict(read(marker))
    require(data.pop("seal", None) == digest(data), "damaged retirement record")
    rel = Path(data["path"])
    require(not rel.is_absolute() and ".." not in rel.parts, "invalid retirement path")
    path = install.target(local(project), rel.as_posix())
    require(marker.with_suffix(".json") == ticket(project, path), "misplaced retirement record")
    return data


def postpone(marker, *, disputed=False):
    """Rotate a busy copy. Keep disputed operations for inspection without retrying them."""
    try:
        if marker.is_file() and marker.resolve() == marker and marker.lstat().st_nlink == 1:
            held = marker.with_suffix(".held")
            if disputed and not os.path.lexists(held):
                marker.rename(held)
            else:
                os.utime(marker, follow_symlinks=False)
    except OSError:
        pass


def pending(project):
    """Only these outstanding operations are visited. A retained task history can be arbitrarily large."""
    directory = install.target(local(project), "retire")
    if directory.is_dir():
        for marker in heapq.nsmallest(8, directory.glob("*.json"), key=lambda p: p.lstat().st_mtime_ns):
            try:
                path = local(project) / read_ticket(project, marker)["path"]
                try:
                    path.parent.lstat()
                except FileNotFoundError:
                    marker.unlink()
                    continue
                yield path
            except ERRORS as exc:
                postpone(marker, disputed=True)
                print(f"Storage kept: {marker} ({exc})", file=sys.stderr)


def removal(project, path, current, hold):
    """A marker authorizes retrying the same operation, never deleting an arbitrary path."""
    root, slot = local(project), path.parent
    rel = path.relative_to(root).as_posix()
    marker = ticket(project, path)
    require(not os.path.lexists(marker.with_suffix(".held")), "interrupted cleanup needs review")
    prior = read_ticket(project, marker) if marker.exists() else {}
    removing = "members" in prior
    worker = path.name == "engineer" and slot.parent == root / "work" and ID_RE.fullmatch(slot.name)
    release = slot.parent == root / "scratch/releases" and LABEL.fullmatch(slot.name)
    owned = slot == root / "scratch/direct" or (
        slot.parent == root / "scratch/tasks" and ID_RE.fullmatch(slot.name)
    )
    require(worker or (path.name == "files" and (release or owned)), "unregistered storage path")
    require(path.resolve() == path, "redirected storage path")
    registration = slot / ("workspace.json" if worker else "owner.json")
    if not path.exists():
        # A crash can split deletion of files/, its owner marker and the empty slot.
        if removing and not worker and slot.exists():
            require(identity(slot) == prior["slot"], "scratch slot replaced")
            require(set(slot.iterdir()) <= {registration}, "new files in scratch slot")
            if registration.exists():
                require(digest(read(registration)) == prior["receipt"], "scratch owner changed")
                registration.unlink()
            slot.rmdir()
        marker.unlink(missing_ok=True)
        return
    binding = dict(path=rel, slot=identity(slot), owner=identity(path), receipt=digest(read(registration)))
    if prior:
        require(all(prior[k] == v for k, v in binding.items()), "ownership changed during retirement")
    if worker:
        tree = safe_copy(project, slot, current, removing=removing)
    elif release:
        require(slot in expired(project), "release still required")
        tree = Snapshot.read(path) if removing else release_copy(slot)
    else:
        tree = finished_scratch(project, slot).tree
    require(tree.owner == binding["owner"], "directory changed during retirement")
    if "waiting" in prior:
        require(prior["waiting"] == tree.fingerprint, "contents changed while in use")
    if removing:
        require(tree.members() <= set(prior["members"]), "changed or extra files after interruption")
    if hold:
        if prior:
            postpone(marker)
        else:
            data = dict(binding, waiting=tree.fingerprint)
            work.save(marker, dict(data, seal=digest(data)), first=True)
        print(f"Storage kept: .chimera/local/{rel} ({hold}, automatic retry)", file=sys.stderr)
        return
    if not removing:
        data = dict(binding, members=sorted(tree.members()))
        work.save(marker, dict(data, seal=digest(data)), first=not prior)
    require(digest(read(registration)) == binding["receipt"], "registration changed before removal")
    discard(tree)
    marker.unlink()
    if prior:
        print(f"Storage cleared: .chimera/local/{rel}", file=sys.stderr)


def retire(project, paths, *, current=None, retry=False):
    """One live-use inspection per batch. Storage failures never change a verdict."""
    try:
        if retry:
            paths = list(dict.fromkeys([*paths, *pending(project)]))
        paths = [p for p in paths if not os.path.lexists(ticket(project, p).with_suffix(".held"))]
        if not paths:
            return
        guards = {p: p if p.exists() else p.parent for p in paths}
    except ERRORS as exc:
        print(f"Storage kept: {exc}", file=sys.stderr)
        return
    try:
        busy = protected(project, list(guards.values()))
    except ERRORS as exc:
        busy = dict.fromkeys(guards.values(), f"inspection unavailable: {exc}")
    for path in paths:
        try:
            label = path.relative_to(project.root).as_posix()
            reason = busy.get(guards[path])
            require(not reason or reason == "in use" or reason.startswith("inspection unavailable"), reason)
            if reason and not path.exists():
                postpone(ticket(project, path))
                print(f"Storage kept: {label} ({reason}, automatic retry)", file=sys.stderr)
                continue
            removal(project, path, current, reason)
        except ERRORS as exc:
            print(f"Storage kept: {label} ({exc})", file=sys.stderr)
            try:
                marker = ticket(project, path)
                if marker.is_file():
                    # Preserve disputes across repeated finishes. Never recertify new files as disposable.
                    postpone(marker, disputed=not isinstance(exc, OSError))
            except ERRORS:
                pass
    try:
        install.target(local(project), "retire").rmdir()  # No directory to scan on the normal path.
    except ERRORS:
        pass


def after_success(project, ids, current):
    try:
        paths = []
        for tid in ids or [None]:
            slot = scratch_slot(project, tid)
            if slot.exists():
                try:
                    data = scratch_owner(slot)
                    require(data.get("start") == task_start(project, tid), "retained earlier diagnostics")
                    if not data.get("finished"):
                        work.save(slot / "owner.json", dict(data, finished=True))
                    paths.append(slot / "files")
                except ERRORS as exc:
                    print(f"Storage kept: {slot} ({exc})", file=sys.stderr)
            if tid:
                folder = local(project) / "work" / tid
                worker = folder / "engineer"
                if worker.exists() and (folder / "workspace.json").exists():
                    paths.append(worker)
        retire(project, paths, current=current, retry=True)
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
        result = dict(
            path=self.tree.path.relative_to(project.root).as_posix(),
            action=self.action,
            recovery=self.recovery() if self.action == "archive" else None,
            bytes=self.tree.size(self.tree.files),
            recovery_bytes=self.tree.size(self.save),
            files=len(self.tree.files),
            saved=len(self.save),
            deleted=len(self.deleted),
        )
        if self.action == "archive" and self.tree.path.name == "files":
            result["warning"] = "Previously held scratch. Inspect it before approval. The recovery ZIP keeps every file."
        return result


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
    if deleted and not archived:
        # A stopped automatic deletion had a complete worker snapshot. Missing files
        # in that copy must never be reported as a worker's deletion request.
        marker = ticket(project, path)
        for saved in (marker, marker.with_suffix(".held")):
            if saved.is_file():
                state = read_ticket(project, saved)
                if "members" in state and tree.owner == state["owner"]:
                    deleted = []
                    break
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
            item = inspect()
            if item.action == "remove":
                marker = ticket(project, path)
                if os.path.lexists(marker) or os.path.lexists(marker.with_suffix(".held")):
                    # A formerly busy slot can contain new work. It gets full recovery on explicit approval.
                    require("CHIMERA-RECOVERY.json" not in item.tree.entries, "reserved recovery name")
                    item.action, item.save = "archive", item.tree.files
            items.append(item)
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
        try:
            record = ticket(project, item.tree.path)
            for saved in (record, record.with_suffix(".held")):
                if saved.is_file() and read_ticket(project, saved)["owner"] == item.tree.owner:
                    saved.unlink()
        except ERRORS as exc:
            print(f"Retirement record kept: {exc}", file=sys.stderr)
    return dict(result="Cleaned", paths=[s["path"] for s in summaries], recovery=backups)


def run(project, args):
    require(project.policy.workflow == "local", "storage management requires the local workflow")
    require(
        not any(p.name == "local" and p.parent.name == ".chimera" for p in (project.root, *project.root.parents)),
        "manage storage in the main project, not inside a worker or a scratch directory",
    )
    try:
        if args.command == "scratch":
            scratch(project, args)
        else:
            print(json.dumps(clean(project, args.reply), indent=2))
    except ERRORS as exc:
        raise ChimeraError(f"{'cleanup' if args.command == 'clean' else 'scratch'} stopped: {exc}") from exc
    return 0
