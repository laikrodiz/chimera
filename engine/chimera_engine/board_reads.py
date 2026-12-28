"""Short-lived file selections. Only a read-only status board can also share parsed JSON."""
from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from .records import ChimeraError, WorkTree, matches

# A file changed this recently could change again without new metadata on a coarse clock.
SETTLED_NS = 2_000_000_000
_active = ContextVar("board_reads", default=None)


def visible(root):
    """Files a check may select, listed afresh."""
    tree = WorkTree(root)
    every = tree.files(["."]) if tree.git else tree.files([""])
    return [f for f in every if not f.startswith(".chimera/")]


def _state(path):
    try:
        s = path.stat()
    except OSError:
        return None
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


class BoardReads:
    def __init__(self, root, *, names_only=False):
        self.root = Path(root).resolve()
        self._json = None if names_only else {}
        self._files = None
        self._selected = {}
        # Immutable, content-addressed baselines are shared within a stable phase.
        # Ordinary evidence remains uncached for writers.
        self.inventories = {}

    def load(self, path, parse):
        """Return the parsed file. Callers share the value and must not change it."""
        if self._json is None:
            return parse(path)
        now, state = time.time_ns(), _state(path)
        known = self._json.get(path)
        if state is not None and known is not None and known[0] == state:
            return known[1]
        self._json.pop(path, None)
        value = parse(path)
        if state is not None and now - max(state[3:]) > SETTLED_NS and _state(path) == state:
            self._json[path] = state, value
        return value

    def select(self, patterns):
        if self._files is None:
            self._files = visible(self.root)
        for p in patterns:
            if p not in self._selected:
                self._selected[p] = sorted(f for f in self._files if matches(f, [p]))
        return {p: list(self._selected[p]) for p in patterns}

    def snapshot(self, names):
        """A working-tree scan already listed the same paths used by built-ins."""
        if self._json is None:
            self._files = [p for p in names if not p.startswith(".chimera/")]
            self._selected.clear()

    def valid_for_review(self):
        # A read-only board buffers the entire rendering and rechecks once
        # before showing it. A writer must recheck here, before its decision.
        return self._json is not None or self.unchanged()

    def unchanged(self):
        """False when the reused listing no longer describes the project."""
        try:
            return self._files is None or visible(self.root) == self._files
        except (ChimeraError, OSError, ValueError):
            return False


def active(root=None):
    """The current board's reads, only for its own root when one is given."""
    reads = _active.get()
    return reads if reads is None or root is None or Path(root).resolve() == reads.root else None


def recheck_inventories():
    reads = _active.get()
    if reads:
        reads.inventories.clear()


def invalidate():
    """A fresh snapshot or a command ends the current read phase."""
    reads = _active.get()
    if reads is not None and reads._json is None:
        reads._files = None
        reads._selected.clear()


@contextmanager
def reuse_reads(reads):
    token = _active.set(reads)
    try:
        yield
    finally:
        _active.reset(token)
