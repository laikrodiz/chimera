"""One coordinator collects isolated Engineer edits as each task becomes ready."""

import copy
import functools
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import local_work as work, planning
from .context import render
from .parallel_run import integrate_nongit_atomic
from .records import ChimeraError, Project, WorkTree, matches_owns, ownership_conflict, parse, replace_field
from .verify import check_staged, verify_task


@functools.lru_cache(maxsize=1)
def _mac_clonefile():
    import ctypes

    return getattr(ctypes.CDLL(None), "clonefile", None)


def _clone(src, target):
    """Try a private copy-on-write file. Never link an editable copy back to its source."""
    if sys.platform == "darwin":
        clonefile = _mac_clonefile()
        return clonefile is not None and clonefile(os.fsencode(src), os.fsencode(target), 0) == 0
    if sys.platform.startswith("linux"):
        import fcntl

        if hasattr(fcntl, "FICLONE"):
            with src.open("rb") as source, target.open("xb") as dest:
                try:
                    fcntl.ioctl(dest, fcntl.FICLONE, source.fileno())
                except OSError:
                    target.unlink()
                    return False
            shutil.copystat(src, target)
            return True
    return False


def copy_inputs(root, files, dest):
    for name in files:
        src, target = root / name, dest / name
        if src.is_symlink() or src.resolve() != src or target.resolve() != target:
            raise ChimeraError(f"cannot isolate a linked file: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or not _clone(src, target):
            shutil.copy2(src, target)


def worker_files(root):
    # The isolated directory is inside the coordinator's ignored local state.
    source = WorkTree(root)
    source.git = False
    return work.working_files(Project(root, source=source))


def active(project, tid):
    t = project.task(tid)
    if project.policy.workflow != "local" or t.status != "active" or not planning.checked(project, tid):
        raise ChimeraError(f"start a planned local task before dispatching {tid}")
    if not (work.state_dir(project) / tid / "start.json").is_file():
        raise ChimeraError(f"missing start for {tid}")
    return t


def prepare(project, ids):
    """Check all requested starts and full brief budgets before starting any Engineer."""
    if project.policy.workflow != "local":
        raise ChimeraError("wave --prepare requires local workflow")
    if len(set(ids)) != len(ids):
        raise ChimeraError("duplicate task")
    if not planning.checked(project, ids[0], together=ids[1:]):
        raise ChimeraError("plan before preparing Engineers")
    held = [r for r in project.records.values() if r.type == "task" and r.status in {"active", "verified"}]
    preview = copy.copy(project)
    preview.records = dict(project.records)
    for tid in ids:
        task = project.task(tid)
        folder = work.state_dir(project) / tid
        if task.status not in {"proposed", "ready"} or (folder / "start.json").exists():
            raise ChimeraError(f"{tid} is {task.status} or already started. Inspect active work before using plain wave.")
        if problem := ownership_conflict(task, held):
            raise ChimeraError(f"overlapping active tasks: {tid} {problem}")
        if any(p.exists() or p.is_symlink() for p in (folder / "engineer", folder / "wave.json")):
            raise ChimeraError(f"preserved prior work at {folder}")
        preview.records[tid] = parse(task.path, replace_field(task.path, task.raw, "status", "active"))
    for tid in ids:
        context, code = render(preview, tid)
        if code:
            raise ChimeraError(context.rstrip())
    # start_many rechecks readiness, stale dependencies and required plan approval.
    work.start_many(project, ids)
    return Project(project.root, today=project.today)


def wave(project, ids):
    tasks = [active(project, tid) for tid in ids]
    if len(set(ids)) != len(ids):
        raise ChimeraError("duplicate task")
    held = [r for r in project.records.values() if r.type == "task" and r.status in {"active", "verified"}]
    for task in tasks:
        if problem := ownership_conflict(task, held):
            raise ChimeraError(f"overlapping active tasks: {task.id} {problem}")
    files = work.working_files(project)
    roots = {}
    for task in tasks:
        folder = work.state_dir(project) / task.id
        root = folder / "engineer"
        receipt = folder / "wave.json"
        if not receipt.exists():
            if root.exists():
                raise ChimeraError(f"preserved prior work at {root}")
            # Keep interrupted copies out of the worker path. Never clean up an Engineer's edits.
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                staged = Path(temp).resolve() / "copy"
                copy_inputs(project.root, files, staged)
                if worker_files(staged) != files:
                    raise ChimeraError(f"cannot reproduce project in {root}. Use the existing Git workflow.")
                (staged / ".chimera/local/scratch").mkdir(mode=0o700, parents=True)
                staged.rename(root)
            work.save(receipt, files, first=True)
            from .storage import workspace
            work.save(folder / "workspace.json", workspace(root, files), first=True)
        if not root.is_dir() or root.resolve() != root:
            raise ChimeraError(f"missing or redirected Engineer copy for {task.id}")
        roots[task.id] = dict(name=f"Engineer {task.id}", root=str(root), owns=task.links("owns"))
    if work.working_files(project) != files:
        raise ChimeraError("inputs changed during preparation. Inspect preserved worker copies before dispatch.")
    return roots


def collect(project, tid):
    task = active(project, tid)
    folder = work.state_dir(project) / tid
    root = folder / "engineer"
    if root.resolve() != root or not root.is_dir():
        raise ChimeraError("missing or unsafe worker directory")
    base = work.load(folder / "wave.json")
    tree = worker_files(root)
    current = work.working_files(project)
    changed = work._changed_paths(base, tree)
    owns = task.links("owns")
    if not changed:
        raise ChimeraError("no worker changes")
    for name in changed:
        if (
            not matches_owns(name, owns)
            or name == "chimera.yml"
            or name.startswith(".chimera/")
            or name not in tree
            or (root / name).is_symlink()
        ):
            raise ChimeraError(f"cannot collect {name}. Use Git integration for deletions or linked files.")
    if any(matches_owns(name, owns) for name in work._changed_paths(base, current)):
        raise ChimeraError("destination changed since dispatch. Worker files preserved.")
    with tempfile.TemporaryDirectory() as temp:
        dest, patch = Path(temp).resolve() / "combined", Path(temp).resolve() / "changes"
        copy_inputs(project.root, current, dest)
        copy_inputs(root, changed, patch)
        copy_inputs(patch, changed, dest)
        # Share only inside this staged tree. The installed files receive fresh checks below.
        cache = {}
        result = verify_task(project, tid, run_root=dest, shared_cache=cache)
        if result.problems:
            raise ChimeraError("worker checks failed: " + ", ".join(result.problems))
        check_staged(dest, project.policy, cache)
        if work.working_files(project) != current or worker_files(root) != tree:
            raise ChimeraError("inputs changed during integration")
        rc = integrate_nongit_atomic(project, task, owns, patch)
        if rc:
            return rc
    # A collection receipt proves what entered the main copy. It does not approve retirement.
    from .storage import collected
    collected(root, base, {n: tree[n] for n in changed})
    return work.finish_many(Project(project.root, today=project.today), [tid], stage="collect")
