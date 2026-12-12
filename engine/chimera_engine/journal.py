"""Local event history. Only one writer may advance a revision."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .records import ChimeraError, digest, is_text, matches


def require(ok, message):
    if not ok:
        raise ChimeraError(message)


def valid_name(name):
    require(
        is_text(name)
        and name == name.strip()
        and "\\" not in name
        and not Path(name).is_absolute()
        and not any(
            part in {"", ".", "..", ".git", ".chimera"} for part in name.split("/")
        )
        and name not in {"chimera.yml", "AGENTS.md", "CLAUDE.md", ".gitignore"}
        and not name.startswith(".agents/skills/chimera/"),
        f"invalid scope {name!r}",
    )
    return name


def snapshot(project):
    root = project.root
    files = set(project.source.files(["."]))
    files.update(
        [
            "chimera.yml",
            "AGENTS.md",
            "PROJECT.md",
            "CLAUDE.md",
            ".gitignore",
            ".chimera/precision-manifest.json",
        ]
    )
    for name in project.policy.environment.get("files", []):
        files.add(valid_name(name))
    for directory in (
        root / ".chimera/chimera_engine",
        root / project.policy.skills_root,
    ):
        files.update(
            p.relative_to(root).as_posix()
            for p in directory.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )
    files.add(".chimera/chimera.py")
    tree = {}
    for name in sorted(files):
        if name.startswith(".chimera/local/"):
            continue
        p = root / name
        require(p.resolve() == p, f"external or symbolic input {name}")
        if p.is_file():
            tree[name] = [digest(p.read_bytes()), p.stat().st_mode & 0o777]
    return tree


def changes(before, after):
    return sorted(
        n for n in before.keys() | after.keys() if before.get(n) != after.get(n)
    )


class Journal:
    def __init__(self, root, readonly=False):
        home = root / ".chimera/local"
        require(home.resolve() == home, "unsafe state directory")
        if not readonly:
            home.mkdir(parents=True, exist_ok=True)
        path = home / "precision.sqlite"
        require(not path.is_symlink(), "unsafe state file")
        if readonly:
            self.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)
            self.db.execute("BEGIN")
        else:
            self.db = sqlite3.connect(path, timeout=5)
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, kind TEXT, data TEXT, hash TEXT)"
            )
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS objects(hash TEXT PRIMARY KEY, data BLOB)"
            )
            self.db.execute("BEGIN IMMEDIATE")
        self.head = ""
        self.job = None
        self.seq = 0
        for seq, kind, raw, key in self.db.execute("SELECT * FROM events ORDER BY seq"):
            require(key == digest([self.head, seq, kind, raw]), "damaged event history")
            self.seq = seq
            self.head = key
        if self.seq:
            self.job = json.loads(raw)

    def save(self, kind, job):
        self.seq += 1
        raw = json.dumps(job, ensure_ascii=False, sort_keys=True, allow_nan=False)
        self.head = digest([self.head, self.seq, kind, raw])
        self.db.execute(
            "INSERT INTO events VALUES(?,?,?,?)", (self.seq, kind, raw, self.head)
        )
        self.job = job

    def remember(self, root, tree, owns):
        for name, (key, _) in tree.items():
            if matches(name, owns):
                data = (root / name).read_bytes()
                require(digest(data) == key, "input changed while recording baseline")
                self.db.execute(
                    "INSERT OR IGNORE INTO objects VALUES(?,?)", (key, data)
                )

    def restore(self, key):
        row = self.db.execute(
            "SELECT data FROM objects WHERE hash=?", (key,)
        ).fetchone()
        require(row and digest(row[0]) == key, "missing or altered baseline")
        return row[0]


@contextmanager
def locked(root, readonly=False):
    j = Journal(root, readonly)
    try:
        yield j
        j.db.commit()
    finally:
        j.db.close()
