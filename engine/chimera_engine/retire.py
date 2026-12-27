"""Filesystem safeguards for retiring a bounded, known directory. Never follow links or remove a tree blindly."""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from .records import ChimeraError, digest


def require(condition, reason):
    if not condition:
        raise ChimeraError(reason)


def identity(path):
    s = path.lstat()
    require(stat.S_ISDIR(s.st_mode) and path.resolve() == path and not path.is_mount(), "redirected directory")
    return [s.st_dev, s.st_ino]


def in_use(paths):
    """One local process inventory per batch. If unavailable, keep every copy."""
    if not paths:
        return set()
    require(os.name == "posix" and hasattr(os, "fwalk"), "cannot check live files on this platform")
    opened = set()
    commands, cwd = {}, {}
    if sys.platform == "darwin":
        result = subprocess.run(
            ["/usr/sbin/lsof", "-nP", "-F0pfn", "-a", "-u", str(os.getuid())], capture_output=True, timeout=5
        )
        require(not result.returncode and b"n/" in result.stdout, "cannot inspect open files")
        pid = fd = None
        for field in result.stdout.split(b"\0"):
            field = field.lstrip(b"\n")
            if field.startswith(b"p"):
                pid = field[1:]
            elif field.startswith(b"f"):
                fd = field[1:]
            elif field.startswith(b"n/"):
                opened.add(field[1:])
                if fd == b"cwd":
                    cwd[pid] = field[1:]
        for line in subprocess.check_output(["/bin/ps", "-axww", "-o", "pid=,command="], timeout=5).splitlines():
            fields = line.split(None, 1)
            if len(fields) == 2:
                commands[fields[0]] = fields[1]
    elif sys.platform.startswith("linux") and Path("/proc/self/fd").is_dir():
        for pid in Path("/proc").iterdir():
            if not pid.name.isdigit():
                continue
            try:
                if pid.stat().st_uid != os.getuid():
                    continue
                commands[pid] = (pid / "cmdline").read_bytes()
                cwd[pid] = os.fsencode(os.readlink(pid / "cwd"))
                opened.add(cwd[pid])
                for link in (pid / "fd").iterdir():
                    try:
                        opened.add(os.fsencode(os.readlink(link)))
                    except FileNotFoundError:
                        pass
            except (FileNotFoundError, ProcessLookupError):
                continue
    else:
        raise ChimeraError("cannot inspect open files on this platform")

    # Idle servers often close files between requests. Inspect absolute and relative arguments.
    # Process data never leaves this call.
    def active(target):
        if target in opened or any(name.startswith(target + b"/") for name in opened):
            return True
        return any(
            target in cmd
            or (pid in cwd and target.startswith(cwd[pid] + b"/") and target[len(cwd[pid]) + 1 :] in cmd)
            for pid, cmd in commands.items()
        )

    return {p for p in paths if active(os.fsencode(p))}


def check_metadata(root):
    if sys.platform == "darwin":
        # macOS Python lacks listxattr. The OS assigns provenance to ordinary copies automatically.
        info = subprocess.run(["/usr/bin/xattr", "-rs", root], capture_output=True, timeout=15)
        require(
            not info.returncode
            and not info.stderr
            and all(line.endswith(b": com.apple.provenance") for line in info.stdout.splitlines()),
            "extended file metadata needs review",
        )


def stamp(s):
    return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def file_hash(stream, mode):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(chunk)
    return f"{mode:o}:{h.hexdigest()}"


def fail(exc):
    raise exc


def inventory(root, *, hashes=None, expected=None):
    """Include ignored files. A manifest of Git-visible inputs alone cannot justify deletion."""
    require(hasattr(os, "fwalk"), "safe removal unavailable on this platform")
    device, _ = identity(root)
    entries = {}
    for folder, dirs, names, fd in os.fwalk(root, onerror=fail, follow_symlinks=False):
        prefix = Path(folder).relative_to(root)
        for name in (*dirs, *names):
            key = (prefix / name).as_posix()
            require(
                name not in {".keep", ".git", ".hg", ".svn"}
                and "\\" not in key
                and not any(ord(c) < 32 for c in key),
                f"pinned, nested repository or unsafe name: {key!r}",
            )
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(info.st_dev == device, "mounted content")
            if hashes is not None and sys.platform != "darwin" and hasattr(os, "listxattr"):
                require(not os.listxattr(root / key, follow_symlinks=False), "extended file metadata needs review")
            entries[key] = stamp(info)
            if stat.S_ISDIR(info.st_mode):
                require(not os.path.ismount(root / key), "mounted directory")
                continue
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "linked or special file")
            if expected is not None and not key.startswith(".chimera/local/scratch/"):
                require(key in expected, f"extra worker files: {key!r}")
            if hashes is not None:
                with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), "rb") as src:
                    hashes[key] = file_hash(src, info.st_mode)
                    require(stamp(os.fstat(src.fileno())) == entries[key], "file changed during inspection")
    return entries


@dataclass
class Snapshot:
    path: Path
    owner: list
    entries: dict
    files: dict

    @classmethod
    def read(cls, path, expected=None):
        owner = identity(path)
        files = {}
        entries = inventory(path, hashes=files, expected=expected)
        check_metadata(path)
        require(identity(path) == owner, "directory changed during inspection")
        return cls(path, owner, entries, files)

    @property
    def fingerprint(self):
        return digest([self.owner, self.entries, self.files])

    def size(self, keys):
        return sum(self.entries[k][3] for k in keys)

    def directories(self):
        return {k + "/": v[2] for k, v in self.entries.items() if stat.S_ISDIR(v[2])}

    def members(self):
        """Only directory timestamps and sizes can change as children are unlinked."""
        return {digest([k, v[:3] if stat.S_ISDIR(v[2]) else v, self.files.get(k)])
                for k, v in self.entries.items()}

    def remove(self):
        """Recheck the whole snapshot, then unlink only matching entries by descriptor."""
        root = self.path
        require(identity(root) == self.owner and inventory(root) == self.entries, "changed since inspection")
        for folder, dirs, names, fd in os.fwalk(root, topdown=False, onerror=fail, follow_symlinks=False):
            prefix = Path(folder).relative_to(root)
            directory = self.owner if str(prefix) == "." else self.entries.get(prefix.as_posix(), ())[:2]
            current = os.fstat(fd)
            require((current.st_dev, current.st_ino) == tuple(directory), "directory replaced")
            for name in (*names, *dirs):
                prior = self.entries.get((prefix / name).as_posix())
                now = stamp(os.stat(name, dir_fd=fd, follow_symlinks=False))
                require(prior and prior[:3] == now[:3], "entry replaced")
                if stat.S_ISDIR(now[2]):
                    os.rmdir(name, dir_fd=fd)
                else:
                    require(prior == now, "late file edit")
                    os.unlink(name, dir_fd=fd)
        require(identity(root) == self.owner, "directory replaced")
        root.rmdir()


def verify_archive(path, hashes, directories, manifest):
    with ZipFile(path) as archive:
        require(
            sorted(archive.namelist()) == sorted([*hashes, *directories, "CHIMERA-RECOVERY.json"]),
            "incomplete recovery archive",
        )
        for name, mode in directories.items():
            require(archive.getinfo(name).external_attr >> 16 == mode, "recovery directory mode mismatch")
        require(archive.read("CHIMERA-RECOVERY.json") == manifest, "recovery metadata mismatch")
        for name, value in hashes.items():
            with archive.open(name) as stream:
                actual = file_hash(stream, archive.getinfo(name).external_attr >> 16)
                require(actual == value, "recovery archive content mismatch")
