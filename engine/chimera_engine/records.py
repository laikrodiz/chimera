"""Project records: Markdown files with YAML front matter, read from a working tree or a Git revision."""
from __future__ import annotations

import datetime as dt
import fnmatch
from functools import lru_cache
import hashlib
import json
import os
import re
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

import yaml

RECORD_FOLDERS = {
    "objective": "knowledge/business", "capability": "knowledge/product", "feature": "knowledge/product",
    "rule": "knowledge/rules", "decision": "knowledge/decisions", "component": "knowledge/components",
    "process": "knowledge/processes", "policy": "knowledge/policies", "task": "tasks",
}
TYPES = set(RECORD_FOLDERS)
# Chimera's own runtime inside a project (1.4.0 layout); never a deliverable.
MACHINERY = [".chimera/chimera.py", ".chimera/chimera_engine/**", ".chimera/install.json"]


def record_folder(kind, policy=None):
    """Folder for new records. Since 1.4.0, projects without a top-level `tasks` knowledge dir keep tasks in knowledge/tasks."""
    if kind == "task" and policy is not None and "tasks" not in [d.strip("/") for d in policy.knowledge_dirs]:
        return "knowledge/tasks"
    return RECORD_FOLDERS[kind]
CHAIN = ["proposed", "ready", "active", "verified", "accepted", "delivered"]
TASK_STATES = set(CHAIN) | {"cancelled"}
FINISHED = {"accepted", "delivered", "cancelled"}
STATES = {"decision": {"proposed", "accepted", "rejected"}, "task": TASK_STATES}
DEFAULT_STATES = {"draft", "active", "retired"}
DRAFT_STATES = {"draft", "proposed"}
OUTCOME_STAGES = {"hypothesis", "baseline", "measuring", "evaluated", "retained", "revised", "retired"}
MODES = {"lightweight", "standard", "rigorous"}

# Typed relationships and how retrieval treats them (see context.py).
LINKS = ("constrained_by", "governed_by", "implements", "depends_on", "belongs_to",
         "supports", "related_to", "supersedes", "scope")
LINEAGE = {"decision", "rule", "policy", "feature"}
LINK_TARGETS = {
    "constrained_by": {"rule", "policy"},
    "governed_by": {"decision", "policy"},
    "implements": {"capability", "feature", "component", "process"},
    "depends_on": {"task"},
    "belongs_to": {"objective", "capability", "feature", "process"},
    "supersedes": LINEAGE | {"task"},
}
# Fields that form a task's acceptance contract. Everything else (status, claimed_by,
# progress, reconciled, delivery, skills, the Markdown body) stays editable.
CONTRACT_FIELDS = ("outcome", "mode", "acceptance", "out_of_scope", "owns", "constrained_by",
                   "governed_by", "implements", "depends_on")
PRUNE_DIRS = {".git", ".chimera", ".venv", "venv", "node_modules", "__pycache__",
              ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".playwright-cli"}
ID_RE = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+\Z")
FRONT = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)(.*)\Z", re.S)


class ChimeraError(Exception):
    pass


class _Loader(yaml.SafeLoader):
    pass


def _mapping(loader, node, deep=False):
    out = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if isinstance(key, (list, dict, set)):
            raise ChimeraError("YAML keys must be scalar values")
        if key in out:
            raise ChimeraError(f"duplicate YAML key: {key}")
        out[key] = loader.construct_object(value_node, deep=deep)
    return out


_Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def load_yaml(text, what):
    try:
        return yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as exc:
        raise ChimeraError(f"{what}: invalid YAML: {exc}")


def set_field(path, key, value):
    original = path.read_bytes()
    text = original.decode("utf-8")
    updated = replace_field(path, text, key, value)
    if key != "status":
        path.write_bytes(updated.encode("utf-8"))
        return
    # A YAML alias can give an edit more than one effect. Check the actual
    # mapping before publishing it, independently of the scalar locator.
    from .install import write
    before = parse(path, re.sub(r"\r(?!\n)", "\n", text))
    after = parse(path, re.sub(r"\r(?!\n)", "\n", updated))
    if after.meta != {**before.meta, "status": value} or after.body != before.body:
        raise ChimeraError(f"{path}: status update would change another field or leave an invalid status")
    if path.read_bytes() != original:
        raise ChimeraError(f"{path}: record changed during status update")
    write(path, updated.encode("utf-8"))


def _status_text(path, front, value):
    """Locate only the root status scalar. Quoted prose may look like a field."""
    try:
        doc = yaml.compose(front, Loader=_Loader)
        if isinstance(doc, yaml.MappingNode):
            for field, node in doc.value:
                if field.value != "status":
                    continue
                start, end = node.start_mark.index, node.end_mark.index
                if start < field.end_mark.index or not isinstance(node, yaml.ScalarNode):
                    break
                if front.startswith(("!", "&"), start):
                    # An anchor or explicit tag is outside the value to replace.
                    token = next(t for t in yaml.scan(front[start:end], Loader=_Loader)
                                 if isinstance(t, yaml.ScalarToken))
                    start += token.start_mark.index
                if node.style in ("|", ">"):
                    # Block tokens can include the final newline before the next key.
                    word = node.value.strip()
                    header = re.search(r"[\r\n]", front[start:end])
                    if not header:
                        break
                    start = front.index(word, start + header.end(), end)
                    end = start + len(word)
                elif node.style in ("'", '"'):
                    start, end = start + 1, end - 1
                elif blank := re.compile(r"[ \t]+(?=\r?\n|\Z)").match(front, end):
                    end = blank.end()  # Keep the existing plain status normalization.
                return front[:start] + value + front[end:]
    except (yaml.YAMLError, ValueError, StopIteration) as exc:
        raise ChimeraError(f"{path}: cannot locate status value") from exc
    raise ChimeraError(f"{path}: status must be a direct scalar")


def replace_field(path, text, key, value):
    """Replace one field without normalizing other lines from CRLF to LF."""
    original = text
    text = re.sub(r"\r(?!\n)", "\n", text)
    m = re.match(r"\A(---\r?\n)(.*?)(\r?\n---[ \t]*(?:\r?\n|\Z))", text, re.S)
    if not m:
        raise ChimeraError(f"{path} has no front matter")
    front = m.group(2)
    if key == "status":
        # A bare CR and an LF have the same width. Use the original text at
        # these offsets so a legacy file or progress log survives byte for byte.
        front = original[m.start(2):m.end(2)]
        return original[:m.start(2)] + _status_text(path, front, value) + original[m.end(2):]
    line = yaml.safe_dump({key: value}, default_flow_style=True, sort_keys=False, width=1000).strip()
    if line.startswith("{") and line.endswith("}"):
        line = line[1:-1]
    newline = m.group(1)[3:]
    line = line.replace("\n", newline)
    pattern = re.compile(rf"^{re.escape(key)}:[^\r\n]*(?:\r?\n[ \t]+[^\r\n]*)*", re.M)
    if key == "mode":
        # Promotion must preserve the owner's comments on a simple scalar.
        pattern = re.compile(r"^mode:[ \t]*(?:standard|'standard'|\"standard\")(?=[ \t]*(?:#.*)?\r?$)", re.M)
    front = pattern.sub(lambda _: line, front, count=1) if pattern.search(front) else front + newline + line
    return m.group(1) + front + text[m.end(2):]


def digest(value):
    data = value if isinstance(value, bytes) else json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=1024)
def _recursive(pattern):
    """Keep fnmatch semantics for * and let a **/ component span zero directories."""
    parts = re.split(r"(?<![^/])\*\*/", pattern)
    # fnmatch.translate wraps a complete expression in (?s:...) followed by \Z or \z.
    body = "(?:.*/)?".join(fnmatch.translate(p)[4:-3] for p in parts)
    return re.compile(body, re.DOTALL)


def match(path, pattern):
    if "**/" in pattern:
        return bool(_recursive(pattern).fullmatch(path))
    return fnmatch.fnmatchcase(path, pattern)


def matches(path, patterns):
    return any(match(path, p) for p in patterns)


def normalize_own_pattern(pattern):
    """Normalize an owns: path/glob pattern relative to project root."""
    norm = str(pattern).replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/")
    if norm.endswith("/"):
        norm = norm.rstrip("/") + "/**"
    return norm


def task_owns(task):
    raw = task.meta.get("owns")
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(is_text(p) for p in raw):
        raise ChimeraError(f"{task.id}: owns must be a list of path patterns")
    return [p.strip() for p in raw]


def ownership_conflict(task, held):
    """Missing ownership prevents concurrent work. A task alone can still run directly."""
    owns = task_owns(task)
    for other in held:
        if other.id == task.id:
            continue
        paths = task_owns(other)
        if not owns or not paths:
            missing = task.id if not owns else other.id
            return f"cannot auto-parallelize with {other.id} ({missing} has no owns: declared)"
        if hits := patterns_overlap(owns, paths):
            pair = ", ".join(f"{a} <-> {b}" for a, b in hits[:3])
            return f"overlaps owns with {other.id} ({pair})"


def matches_owns(path, patterns):
    """Match a project-relative path against normalized owns: patterns."""
    norm_path = str(path).replace("\\", "/").strip()
    while norm_path.startswith("./"):
        norm_path = norm_path[2:]
    norm_path = norm_path.lstrip("/")
    norm_pats = [normalize_own_pattern(p) for p in patterns if is_text(p)]
    return matches(norm_path, norm_pats)


def _single_pattern_overlap(a, b):
    """Return True if two normalized fnmatch patterns can match a common path."""
    if not a or not b:
        return False
    if a == b:
        return True
    wild_chars = ("*", "?", "[")
    a_wild = any(ch in a for ch in wild_chars)
    b_wild = any(ch in b for ch in wild_chars)
    if not a_wild and not b_wild:
        return a == b
    if not a_wild:
        return match(a, b)
    if not b_wild:
        return match(b, a)
    if match(a, b) or match(b, a):
        return True
    first_a = min(a.index(ch) for ch in wild_chars if ch in a)
    first_b = min(b.index(ch) for ch in wild_chars if ch in b)
    pa, pb = a[:first_a], b[:first_b]
    if not (pa.startswith(pb) or pb.startswith(pa)):
        return False
    end_chars = ("*", "?", "]")
    last_a = max(a.rindex(ch) for ch in end_chars if ch in a) if any(ch in a for ch in end_chars) else first_a
    last_b = max(b.rindex(ch) for ch in end_chars if ch in b) if any(ch in b for ch in end_chars) else first_b
    sa, sb = a[last_a + 1:], b[last_b + 1:]
    if not (sa.endswith(sb) or sb.endswith(sa)):
        return False
    return True


def patterns_overlap(patterns_a, patterns_b):
    """Return a list of overlapping (pat_a, pat_b) pairs between two owns: lists."""
    hits = []
    norm_a = [normalize_own_pattern(p) for p in patterns_a if is_text(p)]
    norm_b = [normalize_own_pattern(p) for p in patterns_b if is_text(p)]
    for pa in norm_a:
        for pb in norm_b:
            if _single_pattern_overlap(pa, pb):
                hits.append((pa, pb))
    return hits


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def as_date(value):
    if isinstance(value, dt.date):
        return value
    if not isinstance(value, str):
        raise ChimeraError("dates must be quoted YYYY-MM-DD strings")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise ChimeraError(f"invalid date {value!r}")


def git(root, *args):
    proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if proc.returncode:
        raise ChimeraError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def is_git(root):
    # A release copy is a closed inventory inside an ignored folder of a possible Git parent.
    if Path(root).parent.parent.name == "releases":
        from .candidate import registered
        if registered(Path(root)):
            return False
    try:
        return subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root,
                              capture_output=True).returncode == 0
    except OSError:
        return False


def _load_gitignore_rules(root):
    ignore = root / ".gitignore"
    if not ignore.is_file():
        return []
    try:
        lines = ignore.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return []
    rules = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        negated = line.startswith("!")
        if negated:
            line = line[1:]
        dir_only = line.endswith("/")
        if dir_only:
            line = line.rstrip("/")
        anchored = line.startswith("/")
        if anchored:
            line = line.lstrip("/")
        if not line:
            continue
        rules.append((negated, dir_only, anchored, line))
    return rules


def _gitignore_matches(rel_posix, is_dir, rules):
    """Evaluate root .gitignore rules for a relative POSIX path outside Git."""
    if not rules:
        return False
    parts = rel_posix.split("/")
    ignored = False
    for negated, dir_only, anchored, pattern in rules:
        if dir_only and not is_dir:
            hit = False
            for i in range(1, len(parts)):
                prefix = "/".join(parts[:i])
                if "/" in pattern or anchored:
                    if fnmatch.fnmatchcase(prefix, pattern):
                        hit = True
                        break
                elif fnmatch.fnmatchcase(parts[i - 1], pattern):
                    hit = True
                    break
        elif "/" in pattern or anchored:
            hit = fnmatch.fnmatchcase(rel_posix, pattern)
        else:
            hit = fnmatch.fnmatchcase(parts[-1], pattern)
        if hit:
            ignored = not negated
    return ignored


_active_tree = ContextVar("active_tree", default=None)


@contextmanager
def reuse_git_mode(source):
    """Reuse only Git detection for the current root. Always enumerate files afresh."""
    token = _active_tree.set(source)
    try:
        yield
    finally:
        _active_tree.reset(token)


class WorkTree:
    """Files as they are on disk. In Git, ignored files are invisible; untracked drafts are visible."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        active = _active_tree.get()
        self.git = active.git if active is not None and active.root == self.root else is_git(self.root)
        self.label = "working tree"

    def files(self, dirs):
        if self.git:
            out = git(self.root, "ls-files", "-t", "--cached", "--others", "--exclude-standard", "-z", "--", *dirs)
            entries = out.split("\0")
            paths = {entry[2:] for entry in entries if entry}
            files = sorted(n for n in paths if (self.root / n).is_file())
            if dirs == ["."]:
                self.untracked = {entry[2:] for entry in entries if entry.startswith("? ")}
                # Git lists a submodule as one directory, never its individual files.
                self.nested = sorted(n.rstrip("/") for n in paths.difference(files)
                                     if (self.root / n).is_dir() and not (self.root / n).is_symlink())
            return files
        rules = _load_gitignore_rules(self.root)
        has_negation = any(neg for neg, *_ in rules)
        found = []
        for d in dirs:
            base = self.root / d
            if not base.is_dir():
                continue
            for dirpath, dirnames, filenames in os.walk(base):
                kept = []
                here = Path(dirpath).resolve()
                in_machinery = here == (self.root / ".chimera").resolve()
                for name in sorted(dirnames):
                    if in_machinery:
                        if name == "chimera_engine":
                            kept.append(name)
                        continue
                    if name in PRUNE_DIRS and not (name == ".chimera" and here == self.root.resolve()):
                        continue
                    rel_dir = (Path(dirpath) / name).relative_to(self.root).as_posix()
                    if not has_negation and _gitignore_matches(rel_dir, True, rules):
                        continue
                    kept.append(name)
                dirnames[:] = kept
                for filename in filenames:
                    if filename == ".DS_Store" or (in_machinery and filename != "chimera.py"):
                        continue
                    rel = (Path(dirpath) / filename).relative_to(self.root).as_posix()
                    if _gitignore_matches(rel, False, rules):
                        continue
                    found.append(rel)
        return sorted(set(found))

    def read(self, name):
        path = self.root / name
        if path.is_symlink():
            raise ChimeraError(f"symlinks are not supported: {name}")
        return path.read_text(encoding="utf-8") if path.is_file() else None


class GitRef:
    """Files exactly as committed at a revision. Used for the protected base."""

    def __init__(self, root, ref):
        self.root = Path(root).resolve()
        self.ref = ref
        self.label = ref

    def files(self, dirs):
        out = git(self.root, "ls-tree", "-r", "-z", "--name-only", self.ref, "--", *dirs)
        return sorted(n for n in out.split("\0") if n)

    def read(self, name):
        proc = subprocess.run(["git", "show", f"{self.ref}:./{name}"], cwd=self.root, capture_output=True)
        return proc.stdout.decode("utf-8") if proc.returncode == 0 else None


@dataclass
class Record:
    path: str
    meta: dict
    body: str
    raw: str

    @property
    def id(self):
        return self.meta["id"]

    @property
    def type(self):
        return self.meta["type"]

    @property
    def status(self):
        return self.meta.get("status")

    @property
    def is_draft(self):
        return self.status in DRAFT_STATES

    @property
    def summary(self):
        return self.meta.get("summary", "")

    def links(self, name):
        value = self.meta.get(name, [])
        return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []

    def contract(self, *, include_owns=True):
        # Absent optional fields must keep the original contract digest.
        fields = CONTRACT_FIELDS + tuple(k for k in ("supersedes", "chimera_actions", "chimera_resources") if k in self.meta)
        return {k: self.meta.get(k) for k in fields if include_owns or k != "owns"}

    def section(self, title):
        lines = self.body.splitlines()
        for i, line in enumerate(lines):
            m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
            if m and m.group(2).casefold() == title.casefold():
                level, out = len(m.group(1)), [line]
                for nxt in lines[i + 1:]:
                    h = re.match(r"^(#{1,6})\s", nxt)
                    if h and len(h.group(1)) <= level:
                        break
                    out.append(nxt)
                return "\n".join(out).strip()
        return None


def parse(path, raw):
    m = FRONT.match(raw)
    if not m:
        raise ChimeraError("needs YAML front matter between --- lines")
    meta = load_yaml(m.group(1), path)
    if not isinstance(meta, dict):
        raise ChimeraError("front matter must be a mapping")
    if not isinstance(meta.get("id"), str) or not ID_RE.fullmatch(meta["id"]):
        raise ChimeraError("id must look like TASK-001 or FEAT-001")
    if not isinstance(meta.get("type"), str) or meta["type"] not in TYPES:
        raise ChimeraError(f"unknown record type {meta.get('type')!r}")
    if "status" in meta and not isinstance(meta["status"], str):
        raise ChimeraError("status must be a string")
    return Record(path, meta, m.group(2).strip(), raw)


class Project:
    """All records from one source (working tree or Git revision), evaluated under one policy."""

    def __init__(self, root, source=None, policy=None, today=None, *, previous=None):
        from .policy import Policy
        self.root = Path(root).resolve()
        self.source = source or WorkTree(self.root)
        self.policy = policy or Policy.load(self.source)
        # A top-level tasks/ folder holding TASK-*.md records (pre-1.4 habit) is still read, but only those
        # record files: an application's own tasks/ code stays ordinary, covered project code.
        dirs = [d.strip("/") for d in self.policy.knowledge_dirs]
        self.legacy_tasks = "tasks" not in dirs and any((self.root / "tasks").glob("TASK-*.md"))
        self.record_globs = [d + "/**" for d in dirs] + (["tasks/TASK-*.md"] if self.legacy_tasks else [])
        self.today = today or dt.date.today()
        self.records: dict[str, Record] = {}
        self._successors = {}
        self.broken: dict[str, str] = {}
        # A combined finish can change a member's status between tasks. Read every
        # record and rebuild relationships, but parse only new or changed text.
        prior = {r.path: r for r in previous.records.values()} if previous is not None else {}
        scan = list(self.policy.knowledge_dirs) + (["tasks"] if self.legacy_tasks else [])
        for name in self.source.files(scan):
            if not name.endswith(".md") or Path(name).name.upper().startswith("README"):
                continue
            if not matches(name, self.record_globs):
                continue
            try:
                raw = self.source.read(name)
                if raw is None:
                    raise OSError(f"cannot read listed project record: {name}")
                record = prior.get(name)
                if record is None or record.raw != raw:
                    record = parse(name, raw)
            except (ChimeraError, UnicodeError) as exc:
                self.broken[name] = str(exc)
                continue
            if record.id in self.records:
                self.broken[name] = f"duplicate id {record.id} (also in {self.records[record.id].path})"
                continue
            self.records[record.id] = record
            for key in record.links("supersedes"):
                self._successors.setdefault(key, []).append(record)

    # -- lookup -------------------------------------------------------------
    def get(self, identifier):
        if identifier not in self.records:
            raise ChimeraError(f"unknown record {identifier}")
        return self.records[identifier]

    def task(self, identifier):
        record = self.get(identifier)
        if record.type != "task":
            raise ChimeraError(f"{identifier} is not a task")
        return record

    # -- decisions and effectiveness ------------------------------------------
    def effective(self, record):
        if record.type == "task":
            return True
        if record.type == "decision":
            if record.status != "accepted":
                return False
            start = record.meta.get("effective_from", record.meta.get("recorded_at"))
        else:
            if record.status != "active":
                return False
            start = record.meta.get("effective_from")
        try:
            return start is None or as_date(start) <= self.today
        except ChimeraError:
            return False

    def successors(self, identifier, effective_only=True):
        kind = self.get(identifier).type
        return sorted(r.id for r in self._successors.get(identifier, ())
                      if r.type == kind and (not effective_only or self.effective(r)))

    def heads(self, identifier, trail=()):
        if identifier in trail:
            raise ChimeraError(f"{self.get(identifier).type} supersession cycle at {identifier}")
        nexts = self.successors(identifier)
        if not nexts:
            return {identifier} if self.effective(self.get(identifier)) else set()
        out = set()
        for n in nexts:
            out |= self.heads(n, trail + (identifier,))
        return out

    def resolve(self, identifier):
        """Map a reference to the record that currently applies."""
        record = self.get(identifier)
        if record.type not in LINEAGE:
            return identifier
        heads = self.heads(identifier)
        if not heads and record.type != "decision":
            return identifier  # The caller reports the original record's inactive status.
        if len(heads) != 1:
            raise ChimeraError(f"{record.type} {identifier} has {len(heads)} effective successors: "
                            f"{', '.join(sorted(heads)) or 'none'}")
        return next(iter(heads))

    def is_current(self, record):
        if record.type == "task":
            return record.status not in FINISHED
        if record.type in LINEAGE:
            return self.effective(record) and self.heads(record.id) == {record.id}
        return record.status == "active"

    # -- validation -----------------------------------------------------------
    def issues(self):
        """Structural problems. Drafts only warn, so half-written work never blocks anyone else."""
        errors = [f"{path}: {msg}" for path, msg in sorted(self.broken.items())]
        warnings = []
        for r in self.records.values():
            target = warnings if r.is_draft else errors
            target.extend(f"{r.id}: {msg}" for msg in self.record_issues(r))
            if r.type == "task":
                warnings.extend(f"{r.id}: {msg}" for msg in self.task_warnings(r))
            elif r.type in {"rule", "policy", "decision"}:
                warnings.extend(f"{r.id}: {msg}" for msg in self.rule_warnings(r))
        for field in ("depends_on", "supersedes", "belongs_to"):
            errors.extend(self.cycles(field))
        for r in self.records.values():
            if r.type in LINEAGE and not r.is_draft:
                try:
                    if len(self.heads(r.id)) > 1:
                        errors.append(f"{r.id}: conflicting effective successors {sorted(self.heads(r.id))}")
                except ChimeraError as exc:
                    errors.append(str(exc))
        return sorted(set(errors)), sorted(set(warnings))

    def record_issues(self, r):
        m, out = r.meta, []
        for key in ("title", "summary"):
            if not is_text(m.get(key)):
                out.append(f"{key} must be nonempty text")
        if r.status not in STATES.get(r.type, DEFAULT_STATES):
            out.append(f"invalid status {r.status!r}")
        for link in LINKS:
            if link not in m:
                continue
            if not isinstance(m[link], list) or not all(is_text(v) for v in m[link]):
                out.append(f"{link} must be a list of IDs")
                continue
            for ref in m[link]:
                if link == "scope" and ref == "global":
                    continue
                target = self.records.get(ref)
                if target is None:
                    out.append(f"unknown {link} target {ref}")
                elif link == "supersedes" and target.type != r.type:
                    out.append(f"supersedes requires a previous {r.type} ({ref})")
                elif link in LINK_TARGETS and target.type not in LINK_TARGETS[link]:
                    out.append(f"{link} cannot point to a {target.type} ({ref})")
        if ((r.type in {"rule", "policy", "decision"} and r.status not in {"rejected", "retired"})
                or (r.type == "task" and r.status not in FINISHED)):
            for field in ("chimera_actions", "chimera_resources"):
                if field in m and (not isinstance(m[field], list) or not m[field]
                                   or not all(is_text(v) and v == v.strip() for v in m[field])):
                    out.append(f"{field} must be a nonempty list of exact names")
        if r.type in {"rule", "policy", "decision"} and r.status in {"active", "accepted"}:
            for key in ("authority", "source"):
                if not is_text(m.get(key)):
                    out.append(f"authoritative records need {key}")
        if r.type == "decision" and r.status == "accepted" and "recorded_at" not in m:
            out.append("accepted decisions need recorded_at")
        for key in ("recorded_at", "effective_from", "review_by", "measure_at"):
            if key in m:
                try:
                    as_date(m[key])
                except ChimeraError as exc:
                    out.append(f"{key}: {exc}")
        if r.type == "objective" and "stage" in m and (not is_text(m["stage"]) or m["stage"] not in OUTCOME_STAGES):
            out.append(f"stage must be one of {sorted(OUTCOME_STAGES)}")
        if "context_paths" in m:
            paths = m["context_paths"]
            if r.type != "decision" or not isinstance(paths, list) or not paths or not all(is_text(p) for p in paths):
                out.append("context_paths must be a nonempty list of paths on a decision")
        if "risk_paths" in m:
            from .routes import DECLARABLE
            scoped = m["risk_paths"]
            if (r.type not in {"rule", "policy", "decision"} or not isinstance(scoped, dict)
                    or not scoped or not all(k in DECLARABLE and isinstance(v, list) and v
                                            and all(is_text(p) for p in v) for k, v in scoped.items())):
                out.append(f"risk_paths must map risks {sorted(DECLARABLE)} to nonempty path lists")
            elif not r.links("paths") and "global" not in r.links("scope"):
                out.append("risk_paths needs paths or global scope for direct changes")
            elif "global" not in r.links("scope") and any(
                not patterns_overlap([p], r.links("paths")) for ps in scoped.values() for p in ps
            ):
                out.append("risk_paths must overlap the record's paths")
        if r.type in {"rule", "policy", "decision", "component", "process"} and "paths" in m and m["paths"] is not None:
            paths = m["paths"]
            if not isinstance(paths, list) or not all(is_text(p) for p in paths):
                out.append("paths must be a list of path patterns")
        if r.type == "task":
            out.extend(self.task_issues(r))
        return out

    def rule_warnings(self, r):
        out = []
        paths = r.meta.get("paths")
        if isinstance(paths, list):
            broad = []
            for p in paths:
                if not is_text(p):
                    continue
                norm = normalize_own_pattern(p)
                if norm in {"*", "**", "**/*", "?*", "**/?*"} or (
                    matches_owns("a.txt", [p]) and matches_owns("dir/sub/b.txt", [p])
                ):
                    broad.append(p)
            if broad:
                out.append("paths uses a blanket wildcard (* or **); use narrow paths or scope: [global] to avoid context overflow")
        return out

    def task_issues(self, t):
        m, out, policy = t.meta, [], self.policy
        if "mode" in m and (not is_text(m["mode"]) or m["mode"] not in MODES):
            out.append(f"mode must be one of {sorted(MODES)}")
        criteria = m.get("acceptance", [])
        if not isinstance(criteria, list):
            return out + ["acceptance must be a list"]
        seen = set()
        for c in criteria:
            if not isinstance(c, dict):
                out.append("acceptance entries must be mappings")
                continue
            cid = c.get("id")
            if not is_text(cid) or not ID_RE.fullmatch(cid) or cid in seen:
                out.append(f"criterion id {cid!r} is missing, malformed or duplicated")
            else:
                seen.add(cid)
            if not is_text(c.get("expect")):
                out.append(f"{cid}: expect is required")
            src = c.get("source")
            if not isinstance(src, list) or not src or not all(is_text(s) for s in src):
                out.append(f"{cid}: source must list the rules, features or decisions it comes from")
            else:
                out.extend(f"{cid}: unknown source {s}" for s in src if s not in self.records)
            method = c.get("method")
            if "improve" in c:
                goal = c["improve"]
                if (not isinstance(goal, dict) or set(goal) != {"metric", "direction", "condition"}
                        or goal.get("direction") not in ("lower", "higher")
                        or not all(is_text(goal[key]) for key in ("metric", "condition"))):
                    out.append(f"{cid}: improve needs a metric, direction (lower or higher) and condition")
                if (method != "automated" or not isinstance(c.get("proves"), list)
                        or "comparison" not in c["proves"] or not c.get("lines")):
                    out.append(f"{cid}: improve needs an automated comparison mapped to request lines")
            if method == "automated":
                if not is_text(c.get("check")) or (c["check"] not in policy.checks and t.status not in FINISHED):
                    out.append(f"{cid}: check {c.get('check')!r} is not defined in chimera.yml")
                if "sensitivity" in c and not is_text(c["sensitivity"]):
                    out.append(f"{cid}: sensitivity must name a check")
                elif ("sensitivity" in c and c["sensitivity"] not in policy.checks
                      and not (t.status in FINISHED and c["sensitivity"] in policy.archived_checks)):
                    out.append(f"{cid}: sensitivity check {c['sensitivity']!r} is not defined in chimera.yml")
            elif method == "manual":
                if policy.workflow == "github" and not is_text(c.get("role")):
                    out.append(f"{cid}: manual criteria name the role that judges them")
                ev = c.get("evidence", [])
                if not isinstance(ev, list) or not all(is_text(e) for e in ev):
                    out.append(f"{cid}: evidence must list file paths or patterns for the judge")
                if "covers" in c:
                    cov = c["covers"]
                    if not isinstance(cov, list) or not cov or not all(is_text(p) for p in cov):
                        out.append(f"{cid}: covers must be a nonempty list of path patterns")
            else:
                out.append(f"{cid}: method must be automated or manual")
        skills = m.get("skills", [])
        if skills is not None and not isinstance(skills, list) and t.status not in FINISHED:
            out.append("skills must be a list of routes")
        for route in skills if isinstance(skills, list) else []:
            if not isinstance(route, str) or not re.fullmatch(r"[a-z][a-z0-9-]*/[a-z][a-z0-9-]*", route):
                out.append(f"invalid skill route {route!r}")
            else:
                resolved = policy.resolve_skill(self.root, route)
                if resolved.get("error"):
                    out.append(resolved["error"])
        who = m.get("claimed_by")
        if who is not None and policy.principals and (not is_text(who) or who not in policy.principals):
            out.append(f"claimed_by {who!r} is not a known principal")
        if "owns" in m and m["owns"] is not None:
            owns = m["owns"]
            if not isinstance(owns, list) or not all(is_text(p) for p in owns):
                out.append("owns must be a list of path patterns")
        return out

    def task_warnings(self, t):
        out, policy = [], self.policy
        skills = t.meta.get("skills", [])
        for route in skills if isinstance(skills, list) else []:
            if isinstance(route, str) and re.fullmatch(r"[a-z][a-z0-9-]*/[a-z][a-z0-9-]*", route):
                resolved = policy.resolve_skill(self.root, route)
                if resolved.get("warning"):
                    out.append(resolved["warning"])
        return out

    def cycles(self, field):
        errors, done, visiting = [], set(), set()

        def visit(identifier):
            if identifier in visiting:
                errors.append(f"{field} cycle at {identifier}")
                return
            if identifier in done or identifier not in self.records:
                return
            visiting.add(identifier)
            for ref in self.records[identifier].links(field):
                visit(ref)
            visiting.discard(identifier)
            done.add(identifier)

        for identifier in self.records:
            visit(identifier)
        return errors


def find_drift(project, changed, reconciled=()):
    """Return component/process drift messages for changed files not edited or reconciled."""
    changed_set = set(changed)
    reconciled_set = set(reconciled)
    edited = {r.id for r in project.records.values() if r.path in changed_set}
    messages = []
    for r in sorted(project.records.values(), key=lambda rec: rec.id):
        paths = r.links("paths") if r.type in {"component", "process"} and project.is_current(r) else []
        hits = [p for p in sorted(changed_set) if paths and matches(p, paths)]
        if hits and r.id not in edited and r.id not in reconciled_set:
            messages.append(
                f"{', '.join(hits[:3])} changed but {r.id} ({r.type}) was neither updated nor "
                "listed under reconciled: in the task"
            )
    return messages


def matching_topics(project, actions, resources):
    """Add current obligations selected by explicit task intent, even outside known paths."""
    if not actions and not resources:
        return
    for r in project.records.values():
        if r.type not in {"rule", "policy", "decision"}:
            continue
        hits = [f"{kind} {key}" for kind, terms in (("action", actions), ("resource", resources))
                for key in r.links("chimera_" + kind + "s") if key in terms]
        if hits and project.is_current(r):
            yield r, hits


def path_matching_rules(project, items, *, is_patterns=False):
    """Return active current rule/policy/decision records whose paths: match files or overlap patterns.

    Returns list of (record, matched_items) sorted by record ID.
    """
    clean_items = [str(x) for x in items if is_text(x)]
    if not clean_items:
        return []
    hits_by_id: dict[str, list[str]] = {}
    for r in sorted(project.records.values(), key=lambda rec: rec.id):
        if r.type not in {"rule", "policy", "decision"}:
            continue
        if not project.effective(r) or not project.is_current(r):
            continue
        paths = r.meta.get("paths")
        if not isinstance(paths, list) or not paths:
            continue
        rule_pats = [p for p in paths if is_text(p)]
        if not rule_pats:
            continue
        if is_patterns:
            matched = [it for it in clean_items if patterns_overlap([it], rule_pats)]
        else:
            matched = [it for it in clean_items if matches_owns(it, rule_pats)]
        if not matched:
            continue
        bucket = hits_by_id.setdefault(r.id, [])
        for m in matched:
            if m not in bucket:
                bucket.append(m)
    return [(project.records[rid], sorted(matched)) for rid, matched in sorted(hits_by_id.items())]


def find_rule_drift(project, changed, covered_ids=(), reconciled=(), *, task=None):
    """Report new obligations outside the start record and explicit reconciliation."""
    covered = set(covered_ids) | set(reconciled)
    hits = path_matching_rules(project, sorted(changed), is_patterns=False)
    if task:
        hits.extend(matching_topics(project, task.links("chimera_actions"), task.links("chimera_resources")))
    out = []
    for rec, matched in hits:
        if rec.id not in covered:
            out.append((rec, matched))
            covered.add(rec.id)
    return out
