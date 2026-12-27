"""One coordinator collects isolated Engineer edits as each task becomes ready."""

import copy
import functools
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import install, local_work as work, planning, storage
from .context import render
from .fingerprint import environment, task_checks
from .parallel_run import integrate_nongit_atomic
from .records import ChimeraError, Project, WorkTree, digest, matches_owns, ownership_conflict, parse, replace_field
from .retire import identity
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
    """Preserve only self-contained relative links to members of this exact copy."""
    for name in files:
        src, target = root / name, dest / name
        if src.is_symlink() and src.parent.resolve() == src.parent and target.parent.resolve() == target.parent:
            link = os.readlink(src)
            resolved = Path(os.path.normpath(src.parent / link))
            if (not os.path.isabs(link)
                    and resolved.is_relative_to(root) and resolved.relative_to(root).as_posix() in files
                    and resolved.is_file() and resolved.resolve() == resolved
                    and (target.parent / link).resolve() == dest / resolved.relative_to(root)):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(link)
                continue
        if src.is_symlink() or src.resolve() != src or target.resolve() != target:
            raise ChimeraError(f"cannot isolate a linked file: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or not _clone(src, target):
            shutil.copy2(src, target)


def _private_modules(root, dest):
    """Use only a complete private tree. Dependency-free checks can run without it."""
    modules = root / "node_modules"
    if not modules.is_dir() or modules.resolve() != modules:
        return
    entries = {}
    limit = min(256 * 1024**2, shutil.disk_usage(dest).free // 2)
    for folder, dirs, files in os.walk(modules):
        here = Path(folder)
        if any((here / n).is_symlink() for n in dirs):
            return
        for f in files:
            path = here / f
            limit -= path.lstat().st_size
            if limit < 0 or len(entries) >= 50000 or not path.is_file():
                return
            entries[path.relative_to(modules).as_posix()] = None
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        staged = Path(tmp) / "dependencies"
        staged.mkdir()
        try:
            copy_inputs(modules, entries, staged)
        except ChimeraError:
            return
        staged.rename(dest / "node_modules")


def isolated_python(root, exe):
    """Reject editable pointers into the project before executing a restored copy."""
    env = exe.parent.parent
    if not (env / "pyvenv.cfg").is_file():
        return
    if (env.resolve() != env and env.resolve().is_relative_to(root)) or not exe.is_file():
        raise ChimeraError(f"cannot isolate {exe.name}. Use the environment's Python with -m.")
    for site in env.glob("lib/python*/site-packages"):
        for entry in site.iterdir():
            if entry.suffix == ".pth":
                for line in entry.read_text().splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if line.startswith(("import ", "import\t")):
                        points_back = str(root) in line or "editable" in (entry.name + line).casefold()
                    else:
                        points_back = (site / line).resolve().is_relative_to(root)
                    if points_back:
                        raise ChimeraError(f"{entry.name} may load live code. Use a clean venv.")
            elif (entry.name.startswith("__editable__") or entry.name.endswith(".egg-link")
                  or entry.is_symlink() and entry.resolve().is_relative_to(root)):
                raise ChimeraError(f"{entry.name} may load live code. Use a clean venv.")


def isolated_checks(project, dest, names):
    """Keep the original Python interpreter but always execute tests in the isolated tree."""
    from .fingerprint import _executable

    checks = dict(project.policy.checks)
    node = False
    for name in names:
        spec = checks.get(name, {})
        command = spec.get("command")
        if not command:
            continue
        exe = _executable(project.root, command)
        node |= exe.name in {"node", "npm", "npx", "pnpm", "yarn"}
        if exe.name.startswith("python") or exe.parent.parent.name in {".venv", "venv"}:
            isolated_python(project.root, exe)
            checks[name] = dict(spec, command=[str(exe), *command[1:]])
        for arg in command[1:]:
            if arg.startswith(str(project.root) + os.sep):
                raise ChimeraError(f"{name}: use a relative test path for isolated verification")
    if node:
        _private_modules(project.root, dest)
    return checks


def worker_files(root):
    # The isolated directory is inside the coordinator's ignored local state.
    source = WorkTree(root)
    source.git = False
    return work.working_files(Project(root, source=source))


def active(project, tid):
    t = project.task(tid)
    if project.policy.workflow != "local" or t.status != "active" or not (plan := planning.checked(project, tid)):
        raise ChimeraError(f"start a planned local task before dispatching {tid}")
    if not (work.state_dir(project) / tid / "start.json").is_file():
        raise ChimeraError(f"missing start for {tid}")
    return t, plan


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
    tasks = [active(project, tid)[0] for tid in ids]
    if len(set(ids)) != len(ids):
        raise ChimeraError("duplicate task")
    held = [r for r in project.records.values() if r.type == "task" and r.status in {"active", "verified"}]
    for task in tasks:
        if problem := ownership_conflict(task, held):
            raise ChimeraError(f"overlapping active tasks: {task.id} {problem}")
    if (work.state_dir(project).parent / "retire").is_dir():
        storage.retire(project, [], retry=True)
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
            work.save(folder / "workspace.json", storage.workspace(root, files), first=True)
        if not root.is_dir() or root.resolve() != root:
            raise ChimeraError(f"missing or redirected Engineer copy for {task.id}")
        roots[task.id] = dict(name=f"Engineer {task.id}", root=str(root), owns=task.links("owns"))
    if work.working_files(project) != files:
        raise ChimeraError("inputs changed during preparation. Inspect preserved worker copies before dispatch.")
    return roots


def _same_files(left, right):
    return left == right and getattr(left, "nested", ()) == getattr(right, "nested", ())


def _other_digest(current, changes):
    return digest(dict(
        files={k: v for k, v in current.items() if k not in changes},
        nested=list(getattr(current, "nested", ())),
    ))


def _destination(root, files, changes):
    """An ignored file, aliased destination or redirected parent cannot be overwritten."""
    actual = {}
    for name in changes:
        path = install.target(root, name)
        if os.path.lexists(path):
            if not path.is_file() or path.stat().st_nlink != 1 or name not in files:
                raise ChimeraError(f"unlisted, linked or non-file destination: {name}")
            actual[name] = work._hash_path(root, name)
        else:
            actual[name] = None
        if actual[name] != files.get(name):
            raise ChimeraError(f"destination changed during collection: {name}")
    return actual


def _stage_and_install(project, task, files, tree, changes, intent, record, *, installed=False):
    """The staged checks may authorize only this exact patch on this baseline."""
    root = record.parent / "engineer"
    with tempfile.TemporaryDirectory() as temp:
        dest, patch = Path(temp).resolve() / "combined", Path(temp).resolve() / "changes"
        copy_inputs(project.root, files, dest)
        copy_inputs(root, changes, patch)
        copy_inputs(patch, changes, dest)
        # Share only inside this staged tree. The installed files receive fresh checks below.
        cache = {}
        staged = copy.copy(project)
        staged.policy = copy.copy(project.policy)
        staged.policy.checks = isolated_checks(project, dest, [*task_checks(task), *project.policy.always])
        result = verify_task(staged, task.id, run_root=dest, shared_cache=cache)
        if result.problems:
            raise ChimeraError("worker checks failed: " + ", ".join(result.problems))
        check_staged(dest, staged.policy, cache)
        baseline = changes if installed else intent["before"]
        if (not _same_files(work.working_files(project), files) or worker_files(root) != tree
                or identity(root) != intent["owner"] or _destination(project.root, files, changes) != baseline):
            raise ChimeraError("inputs changed during integration")
        if installed:
            return 0
        try:
            work.save(record, dict(intent, seal=digest(intent)), first=True)
        except FileExistsError as exc:
            raise ChimeraError("collection in progress or interrupted; inspect main and worker files") from exc
        return integrate_nongit_atomic(project, task, task.links("owns"), patch)


def collect_many(project, ids):
    """Share a CLI invocation only. Each installation still has its own before and after checks."""
    if len(ids) == 1:
        return collect(project, ids[0])
    if len(ids) != len(set(ids)) or project.policy.workflow != "local":
        raise ChimeraError("collect requires distinct IDs from one local plan")
    plan = planning.checked(project, ids[0], together=ids[1:])
    if not plan:
        raise ChimeraError("collect requires a local plan")
    tasks = [project.task(i) for i in ids]
    for task in tasks:
        folder = work.state_dir(project) / task.id
        if (task.status != "active" or not (folder / "start.json").is_file()
                or not (folder / "wave.json").is_file() or not (folder / "engineer").is_dir()
                or (folder / "engineer").resolve() != folder / "engineer"):
            raise ChimeraError(f"{task.id} needs an active prepared Engineer")
        if ownership_conflict(task, tasks) or not planning.ancestors(project, task).isdisjoint(ids):
            raise ChimeraError(f"collect {task.id} separately in dependency order")
    for index, tid in enumerate(ids):
        try:
            rc = collect(project, tid, grouped=True)
        except (ChimeraError, OSError, ValueError) as exc:
            raise ChimeraError(f"{tid}: {exc}. After correction, collect {' '.join(ids[index:])}") from exc
        if rc:
            print(f"Stopped at {tid}. Check its evidence before continuing. Unstarted: {' '.join(ids[index+1:]) or 'none'}")
            return rc
        project = Project(project.root, today=project.today)
    if not all(project.task(i).status in {"accepted", "delivered"} for i in plan["tasks"]):
        print("REQUEST PENDING · when all tasks are built run finish " + " ".join(plan["tasks"]))
        return 0
    return work.finish_many(project, list(plan["tasks"]), grouped=True)


def collect(project, tid, *, grouped=False):
    """An in-flight installation must not look like a crash to a second collector."""
    folder = work.state_dir(project) / project.task(tid).id
    wave = folder / "wave.json"
    if not wave.is_file() or wave.resolve() != wave:
        raise ChimeraError("missing or unsafe worker directory or dispatch record")
    with wave.open("rb") as stream:
        if os.name == "posix":
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ChimeraError(f"collection already in progress for {tid}") from exc
        return _collect(project, tid, folder, grouped)


def _collect(project, tid, folder, grouped):
    task, plan = active(project, tid)
    root = folder / "engineer"
    if root.resolve() != root or not root.is_dir():
        raise ChimeraError("missing or unsafe worker directory")
    base = storage.read(folder / "wave.json")
    tree = worker_files(root)
    current = work.working_files(project)
    owned = task.links("owns")
    changed = work._changed_paths(base, tree)
    if not changed:
        raise ChimeraError("no worker changes")
    for name in changed:
        if (not matches_owns(name, owned) or name == "chimera.yml" or name.startswith(".chimera/")
                or name not in tree or (root / name).is_symlink()):
            raise ChimeraError(f"cannot collect {name}. Use Git integration for deletions or linked files.")
    changes = {n: tree[n] for n in changed}
    registration, record = folder / "workspace.json", folder / "collecting.json"
    expected = receipt = None
    if os.path.lexists(registration):
        expected = storage.workspace(root, base)
        receipt = storage.read(registration)
        if receipt not in (expected, dict(expected, collected=changes)):
            raise ChimeraError("worker or registration changed after dispatch. Inspect the preserved files.")
    actual = _destination(project.root, current, changes)
    before = {n: base.get(n) for n in changes}
    if any(n not in changes and matches_owns(n, owned) for n in work._changed_paths(base, current)):
        raise ChimeraError("destination changed since dispatch. Worker files preserved.")

    # Derive the same binding on retry. Only staged work has an intent, only installed work a receipt.
    intent = dict(schema=1, task=tid, plan=digest(plan), start=digest(storage.read(folder / "start.json")),
                  wave=digest(base), owner=identity(root), workspace=digest(expected), changes=changes, before=before)
    installed = receipt is not None and "collected" in receipt
    if os.path.lexists(record):
        try:
            prior = dict(storage.read(record))
        except (ValueError, OSError) as exc:
            raise ChimeraError("damaged collection intent. Inspect the preserved files.") from exc
        if prior.pop("seal", None) != digest(prior):
            raise ChimeraError("damaged collection intent. Inspect the preserved files.")
        other, runtime = prior.pop("other", None), prior.pop("runtime", None)
        if prior != intent or not other or not runtime:
            raise ChimeraError("interrupted collection no longer matches the plan or worker. Inspect both copies.")
        if actual == changes:
            if other != _other_digest(current, changes) or runtime != digest(environment(project.policy, project.root, task)):
                print(f"{tid}: inputs changed. Rechecking the staged copy without reinstalling.")
                _stage_and_install(project, task, current, tree, changes, intent, record, installed=True)
            installed = True
        elif actual == before and not installed:
            # Nothing landed. Re-stage against current inputs, including any unrelated edits.
            record.unlink()
        else:
            raise ChimeraError("partial or ambiguous interrupted collection. Inspect main and worker files.")
    if installed:
        if actual != changes:
            raise ChimeraError("installed files changed after collection. Inspect both copies.")
    else:
        if actual != before:
            raise ChimeraError("destination changed since dispatch. Worker files preserved.")
        intent.update(other=_other_digest(current, changes), runtime=digest(environment(project.policy, project.root, task)))
        rc = _stage_and_install(project, task, current, tree, changes, intent, record)
        if rc:
            return rc

    # A receipt is not an approval. Installed verification still owns the task transition.
    recorded = storage.collected(root, base, changes)
    if expected is not None and not recorded:
        raise ChimeraError("could not save collection receipt. Retry collect after checking the workspace.")
    if recorded:
        record.unlink(missing_ok=True)
    rc = work.finish_many(Project(project.root, today=project.today), [tid], stage="collect", grouped=grouped)
    if not recorded and not rc:
        record.unlink(missing_ok=True)
    return rc
