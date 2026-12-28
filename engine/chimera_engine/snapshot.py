"""Opt-in local checks on a private set of visible files. Trusted commands only."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

from .fingerprint import operands
from .records import ChimeraError, WorkTree, is_text


def _inside(path, roots):
    return any(path == p or path.startswith(p + "/") for p in roots)


def validate(spec):
    roots = spec["snapshot"]
    if spec.get("reusable") is not True or "command" not in spec or "outputs" in spec:
        raise ChimeraError("snapshot requires a reusable command without outputs")
    if (not isinstance(roots, list) or not roots
            or any(not is_text(p) or p.strip() != p or re.search(r"[\\*?\[\]:\x00-\x1f]", p)
                   or set(p.lower().split("/")) & {"", ".", "..", ".git"}
                   or (".chimera" in p.lower().split("/") and p != ".chimera/chimera.py") for p in roots)):
        raise ChimeraError("snapshot needs exact, project-relative file or directory paths")
    for i, p in enumerate(roots):
        if _inside(p, roots[:i] + roots[i + 1:]):
            raise ChimeraError(f"overlapping snapshot inputs: {p}")
    for pattern in spec.get("covers", []):
        if not _inside(pattern, roots) or ".." in pattern.split("/") or "\\" in pattern:
            raise ChimeraError(f"coverage outside snapshot: {pattern}")
    command = spec["command"]
    args = list(operands(command))
    if os.path.dirname(command[0]) and not os.path.isabs(command[0]):
        args.append(command[0])
    for arg in args:
        if ("/" in arg or "\\" in arg or arg in (".", "..")) and (
                "\\" in arg or ".." in arg.split("/") or not _inside(arg.removeprefix("./"), roots)):
            raise ChimeraError("command path outside snapshot")


def select(root, spec, files):
    """The same membership test controls both receipt lookup and physical copying."""
    validate(spec)
    selected = {}

    def add(path):
        name = path.relative_to(root).as_posix()
        if (name not in files or files[name].startswith("link:") or path.is_symlink()
                or not path.is_file() or "\\" in name):
            raise ChimeraError(f"missing, ignored or linked snapshot input: {name}")
        selected[name] = files[name]

    def failed(error):
        raise error

    for name in spec["snapshot"]:
        path = root / name
        if path.resolve() != path or path.is_symlink():
            raise ChimeraError(f"linked snapshot input: {name}")
        if not path.is_dir():
            add(path)
            continue
        before = len(selected)
        for folder, dirs, names in os.walk(path, onerror=failed):
            for d in dirs:
                if d.lower() in (".git", ".chimera") or (Path(folder) / d).is_symlink():
                    raise ChimeraError(f"nested or linked snapshot directory under {name}")
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for filename in names:
                if filename != ".DS_Store":
                    add(Path(folder) / filename)
        if len(selected) == before:
            raise ChimeraError(f"empty snapshot input: {name}")
    if any(n not in selected and _inside(n, spec["snapshot"]) for n in files):
        raise ChimeraError("snapshot membership changed")
    for arg in operands(spec["command"]):
        if len(arg) < 240 and (root / arg).is_file() and arg.removeprefix("./") not in selected:
            raise ChimeraError("command file outside snapshot")
    return selected


@contextmanager
def private_copy(root, spec, files):
    from . import local_work, rolling

    root = Path(root).resolve()
    if files is None:  # Staging and restoration have their own working trees.
        files = local_work.working_files(SimpleNamespace(root=root, source=WorkTree(root)))
    selected = select(root, spec, files)
    with tempfile.TemporaryDirectory(prefix="chimera-check-") as directory:
        dest = Path(directory).resolve()
        rolling.copy_inputs(root, selected, dest)
        if any(local_work._hash_path(dest, name) != value for name, value in selected.items()):
            raise ChimeraError("snapshot input changed during copying")
        yield dest
