"""One coordinator collects isolated Engineer edits as each task becomes ready."""

import json
import shutil
import tempfile
from pathlib import Path

from . import local_work as work, planning
from .parallel_run import integrate_nongit_atomic
from .records import ChimeraError, Project, WorkTree, matches_owns, patterns_overlap
from .verify import verify_task, run_check


def copy_inputs(root, files, dest):
    for name in files:
        src, target = root / name, dest / name
        if src.is_symlink() or src.resolve() != src or target.resolve() != target:
            raise ChimeraError(f"cannot isolate a linked file: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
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


def wave(project, ids):
    tasks = [active(project, tid) for tid in ids]
    if len(set(ids)) != len(ids):
        raise ChimeraError("duplicate task")
    for t in tasks:
        for other in project.records.values():
            if other.id != t.id and other.type == "task" and other.status == "active":
                if not other.links("owns") or patterns_overlap(t.links("owns"), other.links("owns")):
                    raise ChimeraError(f"overlapping active tasks: {t.id}, {other.id}")
    files = work.working_files(project)
    roots = {}
    for task in tasks:
        folder = work.state_dir(project) / task.id
        root = folder / "engineer"
        receipt = folder / "wave.json"
        if not receipt.exists():
            if root.exists():
                raise ChimeraError(f"preserved prior work at {root}")
            root.mkdir()
            copy_inputs(project.root, files, root)
            if worker_files(root) != files:
                raise ChimeraError(f"cannot reproduce project in {root}. Use the existing Git workflow.")
            work.save(receipt, files, first=True)
        roots[task.id] = dict(name=f"Engineer {task.id}", root=str(root), owns=task.links("owns"))
    print(json.dumps(roots))
    return 0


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
        result = verify_task(project, tid, run_root=dest)
        if result.problems:
            raise ChimeraError("worker checks failed: " + ", ".join(result.problems))
        for name in project.policy.always:
            if (
                name not in result.results
                and run_check(dest, name, project.policy.checks[name]).state != "passing"
            ):
                raise ChimeraError(f"combined inputs failed {name}")
        if work.working_files(project) != current or worker_files(root) != tree:
            raise ChimeraError("inputs changed during integration")
        rc = integrate_nongit_atomic(project, task, owns, patch)
        if rc:
            return rc
    return work.finish_many(Project(project.root, today=project.today), [tid])
