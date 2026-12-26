"""Install only framework-owned files. One rollback journal covers a whole change."""
import json
import os
import re
import tempfile
from pathlib import Path

from . import VERSION, profiles
from .records import ChimeraError, Project, digest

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
