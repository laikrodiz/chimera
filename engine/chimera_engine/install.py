"""Install only framework-owned files. One rollback journal covers a whole change."""
import copy
import json
import os
import re
import stat
import tempfile
from pathlib import Path

from . import VERSION, profiles
from .records import ChimeraError, Project, digest, is_text

MANIFEST = ".chimera/install.json"
STUB = ".claude/skills/chimera/SKILL.md"
PENDING = ".chimera/local/upgrade.pending.zip"
SKILL = ".agents/skills/chimera"
INIT = ".chimera/chimera_engine/__init__.py"


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", value):
        raise ChimeraError("expected a stable major.minor.patch version")
    return tuple(map(int, value.split(".")))


def installed(root):
    path = root / INIT
    if not path.is_file():
        return None
    match = re.search(r'(?m)^VERSION = "([^"]+)"', path.read_text(encoding="utf-8"))
    if not match:
        raise ChimeraError("unrecognized installed Chimera version")
    return match[1]


def target(root, name):
    path = root / name
    if not name or Path(name).is_absolute() or ".." in Path(name).parts or path.resolve() != path:
        raise ChimeraError(f"refusing installation path outside project root or redirected: {name}")
    return path


def contents(path):
    return path.read_bytes() if path.exists() else None


def original(path):
    data = contents(path)
    return (path.stat().st_mode & 0o777 if data is not None else None), data


def write(path, data, mode=None):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        handle.write(data)
    try:
        tmp.chmod(mode or (path.stat().st_mode & 0o777 if path.exists() else 0o644))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def remove_empty(paths):
    """Remove only directories created by this operation, from the leaves up."""
    for path in sorted(paths, key=lambda x: len(x.parts), reverse=True):
        if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
            path.rmdir()


def recover(root):
    from zipfile import ZipFile
    journal = target(root, PENDING)
    if not journal.is_file():
        raise ChimeraError("no interrupted upgrade to recover")
    with ZipFile(journal) as z:
        changes = {}
        index = json.loads(z.read("index"))
        created = {target(root, n) for n in json.loads(z.read("created"))} if "created" in z.namelist() else set()
        if created and not created <= {p for n in (*index, PENDING) for p in (root/n).parents if root in p.parents}:
            raise ChimeraError("unexpected recovery directory")
        for name, (mode, after) in index.items():
            path = target(root, name)
            before = z.read("old/" + name) if mode is not None else None
            current = contents(path)
            if current == before:
                continue
            if digest(current) != after:
                raise ChimeraError(f"modified since interruption: {name}. Preserve local changes before recovery")
            changes[path] = before, mode
    for path, (data, mode) in changes.items():
        write(path, data, mode)
    journal.unlink()
    remove_empty(created)


def replace(root, changes, validate, *, expected=None, created=()):
    """Publish a complete recovery copy before replacing any file. Keep the last backup."""
    from zipfile import ZipFile, ZIP_DEFLATED
    journal = target(root, PENDING)
    if journal.exists():
        raise ChimeraError("unfinished upgrade. Use init --recover from a complete installation")
    journal.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=journal.parent) as tmp:
        stage = Path(tmp) / "before.zip"
        # A migration may include private, untracked records. The journal inherits this mode.
        stage.touch(mode=0o600)
        index = {}
        with ZipFile(stage, "w", compression=ZIP_DEFLATED) as z:
            for name, data in changes.items():
                path = target(root, name)
                mode, previous = original(path)
                if expected is not None and (mode, digest(previous)) != expected[name]:
                    raise ChimeraError(f"changed since preview: {name}")
                if previous is not None:
                    z.writestr("old/" + name, previous)
                index[name] = mode, digest(data)
            z.writestr("index", json.dumps(index))
            if created:
                z.writestr("created", json.dumps(sorted(p.relative_to(root).as_posix() for p in created)))
        os.link(stage, journal)  # exclusive even with a concurrent installer
    try:
        for name, data in changes.items():
            path = target(root, name)
            if expected is not None:
                mode, previous = original(path)
                if (mode, digest(previous)) != expected[name]:
                    raise ChimeraError(f"changed during installation: {name}")
            write(path, data)
        validate()
        os.replace(journal, journal.with_name("upgrade.previous.zip"))
    except BaseException:
        recover(root)
        raise


def tree(folder, prefix):
    return {prefix + "/" + p.relative_to(folder).as_posix(): p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_file() and p.suffix != ".pyc"
            and "__pycache__" not in p.parts and p.name != ".DS_Store"}


def bundle(sources, skill):
    engine, cli, src = sources
    if not src or not cli:
        raise ChimeraError("run from a complete Chimera package")
    files = tree(engine, ".chimera/chimera_engine")
    files[".chimera/chimera.py"] = cli.read_bytes()
    text = (src / "SKILL.md").read_text(encoding="utf-8")
    text = re.sub(r"\nIf the current project does not have \x60\.chimera/chimera\.py\x60 yet[^\n]*\n", "\n", text, count=1)
    files[skill + "/SKILL.md"] = text.encode()
    for sub in ("references", "assets"):
        files.update(tree(src / sub, skill + "/" + sub))
    if STUB not in files:
        files[STUB] = profiles.claude_skill_stub(skill).encode()
    return files


def manifest(files):
    return {"version": VERSION, "files": {k: digest(v) for k, v in files.items()}}


def metadata(path):
    try:
        meta = json.loads(path.read_bytes())
        version(meta["version"])
        if not isinstance(meta["files"], dict) or not meta["files"] or any(
                not k or not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v)
                for k, v in meta["files"].items()):
            raise ValueError()
        return meta
    except (ValueError, KeyError, TypeError, ChimeraError) as exc:
        raise ChimeraError(f"invalid installation manifest: {path}") from exc


def faults(root):
    path = target(root, MANIFEST)
    if not path.exists():
        if installed(root) == VERSION:
            yield f"missing {MANIFEST}. Run init --upgrade from the installed skill"
        return
    meta = metadata(path)
    if meta["version"] != installed(root):
        yield "mixed installation versions"
    for name, expected in meta["files"].items():
        if name == STUB and ((root/name).is_symlink() or not (root/name).exists()):
            continue  # doctor reports missing or redirected bridges separately
        data = contents(target(root, name))
        if digest(data) != expected:
            if data and name.endswith(".md"):
                stock = json.loads(Path(__file__).with_name("legacy.json").read_bytes())
                if digest(data) not in stock.get(name, []):
                    yield f"customized file: {name}. Upgrade needs review"
                    continue
            yield f"missing or modified bundled file: {name}"


def verified_upgrade(root, before, current):
    """Match the prior checker to both sides of the last managed upgrade."""
    from zipfile import BadZipFile, ZipFile

    def stamp(raw):
        return raw.partition(":")[2]

    try:
        journal = target(root, PENDING).with_name("upgrade.previous.zip")
        if journal.is_symlink() or installed(root) != VERSION or any(faults(root)):
            return False
        with ZipFile(journal) as z:
            original = z.read("old/" + MANIFEST)
            if (stamp(before[MANIFEST]) != digest(original)
                    or version(json.loads(original)["version"]) >= version(VERSION)):
                return False
            changes = json.loads(z.read("index"))
            for name in set(before) | set(current):
                if before.get(name) == current.get(name):
                    continue
                mode, expected = changes[name]
                if stamp(current[name]) != expected:
                    return False
                if mode is None:
                    if name in before:
                        return False
                elif (before[name] != current[name].partition(":")[0] + ":" + digest(z.read("old/" + name))):
                    return False
        return True
    except (OSError, KeyError, ValueError, TypeError, BadZipFile, ChimeraError):
        return False


def busy(root):
    from . import planning, parallel_run
    project = Project(root)
    if any(t.status in {"active", "verified"} for t in project.records.values() if t.type == "task"):
        return True
    run = parallel_run.load_run(root)
    return bool(run and run.get("status") != "landed") or planning.pending(project)


def _readable_history(project, waiting, files):
    """Distinguish inaccessible evidence from files that really disappeared.

    Ordinary status reads can skip inaccessible directories. Before replacing
    the checker, check the shared records and any gaps in the saved file list.
    """
    from . import local_work as work

    def entries(folder):
        try:
            return list(folder.iterdir())
        except FileNotFoundError:
            return []

    def record(path):
        try:
            data = work.load(path)
            return data if isinstance(data, dict) else {}
        except (FileNotFoundError, ValueError, ChimeraError) as exc:
            if isinstance(exc.__cause__, OSError) and not isinstance(exc.__cause__, FileNotFoundError):
                raise exc.__cause__  # Shared start inventories wrap read errors.
            return {}  # Missing or damaged history is judged by the ordinary checks.

    def readable(path):
        with path.open("rb"):
            pass

    state = work.state_dir(project)
    members = {task.id for task in waiting}
    for task in waiting:
        tasks = record(state / task.id / "plan.json").get("tasks")
        if isinstance(tasks, dict):
            members.update(tasks)

    missing = set()
    for folder in entries(state):
        task = project.records.get(folder.name)
        if not task or task.type != "task" or task.status == "cancelled":
            continue
        # A reviewed file may rely on another task to explain a later edit.
        for path in entries(folder):
            if task.id not in members:
                if path.name in {"start.json", "finish.json"}:
                    readable(path)
            elif path.name in {"start.json", "finish.json"}:
                data = record(path)
                for key in ("files", "verified_files", "outputs"):
                    if isinstance(data.get(key), dict):
                        missing.update(data[key].keys() - files.keys())
            elif path.name in {"plan.json", "request.json", "review-plan.json", "review-result.json"}:
                readable(path)
            elif path.name in {"observations", "rejected"}:
                for evidence in entries(path):
                    if evidence.suffix == ".json":
                        readable(evidence)
    for path in entries(state.parent / "baselines"):
        if path.suffix == ".json":
            readable(path)

    # Git and os.walk can silently omit an inaccessible product directory.
    # Inspect only gaps in the saved inventory, never follow a redirected path.
    checked = set()
    for name in missing:
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        path = project.root / rel
        try:
            if path.resolve() != path:
                continue
            for parent in reversed(path.parents):
                if parent in checked or not parent.is_relative_to(project.root):
                    continue
                with os.scandir(parent):
                    pass
                checked.add(parent)
            if stat.S_ISREG(path.stat().st_mode):
                readable(path)
        except (FileNotFoundError, NotADirectoryError):
            continue


def stranded(root, changes):
    """Accepted tasks that can be delivered or recorded now, but not after these changes.

    Use the rules of `status TASK-ID --delivery` on the current and the resulting file inventory.
    Never launch a configured command. Approvals that are already stale cannot be lost.
    """
    from . import delivery, local_work as work, planning
    project = Project(root)
    if project.policy.workflow != "local":
        return []

    def denied(exc):
        if not isinstance(exc, FileNotFoundError):
            raise ChimeraError("upgrade postponed: cannot read the task records. Restore access and retry.") from exc

    from .records import PRUNE_DIRS
    for name in set(project.policy.knowledge_dirs) | {"tasks"}:
        for folder, dirs, names in os.walk(root / name, onerror=denied):
            dirs[:] = [d for d in dirs if d not in PRUNE_DIRS]
            for filename in names:
                if filename.endswith(".md"):
                    try:
                        (Path(folder) / filename).lstat()
                    except OSError as exc:
                        denied(exc)

    def usable(task, files):
        try:
            plan = planning.checked(project, task.id)
            if plan and task.id in plan.get("artifacts", {}):
                last = work.load(work.state_dir(project) / task.id / "finish.json")
                files = delivery._approved_files(project, task, plan, files, last)
            statuses = {}
            for tid in plan["tasks"] if plan else [task.id]:
                last, fresh = work.finish_status(project, project.task(tid), files=files, issues=issues)
                # The installer may use another interpreter. That alone does not make an approval stale.
                statuses[tid] = last, fresh or bool(last and last.get("environment_issue"))
            if any(not fresh or last.get("result") != "verified" for last, fresh in statuses.values()):
                return False
            planning.require_complete(project, plan, files, statuses)
            return True
        except (ChimeraError, FileNotFoundError, ValueError, KeyError, TypeError, AttributeError) as exc:
            if isinstance(exc.__cause__, FileNotFoundError):
                return False
            if isinstance(exc.__cause__, OSError):
                raise exc.__cause__  # Shared start inventories wrap read errors.
            return False

    def unreadable(task):
        return ChimeraError(f"upgrade postponed: cannot read delivery evidence for {task.id}. "
                            "Restore access, then retry the preview.")

    waiting = []
    for task in project.records.values():
        if (task.type != "task" or task.status != "accepted" or not isinstance(task.meta.get("delivery"), dict)
                or not is_text(task.meta["delivery"].get("ref"))):
            continue
        try:
            # is_file() can hide access errors on the private directory.
            (work.state_dir(project) / task.id / "finish.json").stat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise unreadable(task) from exc
        waiting.append(task)
    if not waiting:
        return []
    issues, before = project.issues(), work.working_files(project)
    try:
        _readable_history(project, waiting, before)
    except OSError as exc:
        raise unreadable(waiting[0]) from exc
    after = copy.copy(before)  # Keep the inventory's Git details.
    for name, body in changes.items():
        mode = before[name].partition(":")[0] if name in before else "100644"
        after[name] = mode + ":" + digest(body)
    blocked = []
    for task in waiting:
        try:
            if usable(task, before) and not usable(task, after):
                blocked.append(task.id)
        except OSError as exc:
            raise unreadable(task) from exc
    return sorted(blocked)


def install(root, sources, skill, *, upgrade=False, preview=False):
    skill = profiles.normalize_skills_root(skill)
    external = not (root / skill).resolve().is_relative_to(root)
    if not external:
        skill = (root / skill).relative_to(root).as_posix()
    if upgrade or not external:
        target(root, skill)
    if upgrade and (root / ".chimera/chimera_engine").resolve() == sources[0].resolve():
        problems = list(faults(root))
        if problems:
            raise ChimeraError("; ".join(problems) + ". Use a clean external package")
        return []
    current = installed(root)
    if current and version(current) > version(VERSION):
        raise ChimeraError(f"refusing downgrade from {current} to {VERSION}")
    files = bundle(sources, skill)
    if not upgrade:
        # A project may supply an external skill or its own partial template directory.
        keep = [skill + "/"] if external or (root / skill / "SKILL.md").exists() else [
            skill + "/" + sub + "/" for sub in ("assets", "references") if (root / skill / sub).exists()]
        files = {k: v for k, v in files.items() if not k.startswith(tuple(keep))}
    meta = manifest(files)
    files[MANIFEST] = (json.dumps(meta, sort_keys=True, indent=2) + "\n").encode()
    previous = contents(target(root, MANIFEST))
    known = metadata(root / MANIFEST)["files"] if previous else {}
    legacy = json.loads(Path(__file__).with_name("legacy.json").read_bytes()) if not previous else {}
    changes = {}
    for name, body in files.items():
        old = contents(target(root, name))
        if old == body:
            continue
        if not upgrade and old is not None:
            continue
        if name != MANIFEST and old is not None:
            key = name.replace(".chimera/chimera_engine/", "engine/chimera_engine/").replace(
                ".chimera/chimera.py", "tools/chimera.py")
            if name.startswith(skill + "/"):
                key = SKILL + name[len(skill):]
            stamp = digest(old)
            if (stamp != known.get(name) and stamp not in legacy.get(key, [])
                    and not (name == INIT and old.strip() == f'VERSION = "{current}"'.encode())):
                raise ChimeraError(f"modified bundled file: {name}. Preserve custom edits before upgrading")
        changes[name] = body
    if upgrade:
        for name, text in [("AGENTS.md", profiles.agents_md(skill)), ("CLAUDE.md", profiles.claude_md())]:
            if not target(root, name).exists():
                changes[name] = text.encode()
        ignore = target(root, ".gitignore")
        raw = contents(ignore) or b""
        lines = raw.decode("utf-8-sig").splitlines()
        extra = [s for s in (".chimera/local/", "__pycache__/", ".claude/settings.local.json") if s not in lines]
        if extra:
            separator = b"\n" if raw and not raw.endswith(b"\n") else b""
            changes[".gitignore"] = raw + separator + ("\n".join(extra) + "\n").encode()
    if changes and upgrade and (waiting := stranded(root, changes)):
        # Also stop the preview. Earlier updaters run it before replacing anything.
        # They forward only the last 500 characters of this message.
        shown = ", ".join(waiting[:3]) + (f" (+{len(waiting) - 3} more)" if len(waiting) > 3 else "")
        raise ChimeraError(
            f"upgrade postponed: approved delivery not recorded for {shown}. Upgrading would invalidate the approval. "
            f"Run status {waiting[0]} --delivery. If already sent, do not resend. Record the handoff with "
            f"move {waiting[0]} delivered (add --receipt FILE for a planned file), then upgrade. "
            "If the owner withdrew the delivery, reconcile the task with them before retrying.")
    if not changes or preview:
        return list(changes)
    if not upgrade:
        for name, body in changes.items():
            path = target(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
    else:
        if busy(root):
            raise ChimeraError("upgrade postponed: active work or pending plan/review")

        def validate():
            problems = list(faults(root))
            problems.extend(Project(root).issues()[0])
            if problems:
                raise ChimeraError("; ".join(problems))
        replace(root, changes, validate)
    return list(changes)
