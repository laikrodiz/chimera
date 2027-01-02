"""Built-in checks for any kind of project.

Most projects are not only code: documents, courses, procedures, reports, spreadsheets and
campaign plans are files too, and many of their requirements are objective. These checks let
a project verify them without writing a test program.

They run inside the trusted engine (the protected base revision in CI), not as commands from
the change under review, so a change cannot alter how it is judged. They read only files
that Git can see in the candidate, never follow symlinks and never print file contents.

  exists    each pattern matches at least one file (optionally at least min_bytes)
  sections  each file has Markdown headings containing each required title
  phrases   each file contains every `require` phrase and no `forbid` phrase
  links     relative links and images in Markdown files point to files that exist
  words     each file's word count is within min..max
  table     each CSV file has the required columns, no empty cells in `nonempty`, min_rows

A sensitivity check for a built-in check uses `against: <check>` with other `files`: it runs
the same rule on a known-bad sample, which must fail.
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from . import board_reads
from .records import ChimeraError, is_text, matches

KINDS = {"exists", "sections", "phrases", "links", "words", "table"}
MAX_BYTES = 5_000_000
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.M)


def validate(name, spec, checks):
    """Raise ChimeraError if a built-in check definition is malformed."""
    if "against" in spec:
        target = checks.get(spec["against"])
        if not isinstance(target, dict) or "builtin" not in target:
            raise ChimeraError(f"chimera.yml: check {name} is against {spec['against']!r}, which is not a built-in check")
        spec = {**target, **{k: v for k, v in spec.items() if k != "against"}}
    kind = spec.get("builtin")
    if kind not in KINDS:
        raise ChimeraError(f"chimera.yml: check {name} builtin must be one of {sorted(KINDS)}")
    files = spec.get("files")
    if not isinstance(files, list) or not files or not all(is_text(f) for f in files):
        raise ChimeraError(f"chimera.yml: check {name} needs files: a list of path patterns")
    for key in ("require", "forbid", "columns", "nonempty"):
        value = spec.get(key, [])
        if not isinstance(value, list) or not all(is_text(v) for v in value):
            raise ChimeraError(f"chimera.yml: check {name} {key} must be a list of strings")
    if kind == "sections" and not spec.get("require"):
        raise ChimeraError(f"chimera.yml: check {name} needs require: the headings that must exist")
    if kind == "phrases" and not (spec.get("require") or spec.get("forbid")):
        raise ChimeraError(f"chimera.yml: check {name} needs require or forbid phrases")
    if kind == "table" and not spec.get("columns"):
        raise ChimeraError(f"chimera.yml: check {name} needs columns")
    for key in ("min", "max", "min_bytes", "min_rows"):
        if key in spec and (not isinstance(spec[key], int) or isinstance(spec[key], bool) or spec[key] < 0):
            raise ChimeraError(f"chimera.yml: check {name} {key} must be a nonnegative integer")


def resolve(spec, checks):
    """The effective definition: `against` copies the target's rule and overrides its files."""
    if "against" in spec:
        return {**checks[spec["against"]], **{k: v for k, v in spec.items() if k != "against"}}
    return spec


def select(root, patterns):
    if reads := board_reads.active(root):
        return reads.select(patterns)
    every = board_reads.visible(root)
    return {p: sorted(f for f in every if matches(f, [p])) for p in patterns}


def _read(root, name, texts=()):
    path = Path(root) / name
    if path.is_symlink():
        return None, f"{name}: symlinks are not checked"
    size = len(texts[name].encode()) if name in texts else path.stat().st_size
    if size > MAX_BYTES:
        return None, f"{name}: larger than {MAX_BYTES} bytes"
    if name in texts:
        # Match read_text below. The size limit still applies to the actual bytes.
        return texts[name].replace("\r\n", "\n").replace("\r", "\n"), None
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        return None, f"{name}: not UTF-8 text"


def _fold(text):
    return " ".join(text.casefold().split())


def _has(folded, phrase):
    """Whole-phrase match, ignoring case and spacing: 'TODO' does not match 'mastodon'."""
    return re.search(rf"(?<!\w){re.escape(_fold(phrase))}(?!\w)", folded) is not None


def link_targets(root, name):
    """Return sorted (target, inside_root, exists) tuples for relative links in one Markdown file."""
    root = Path(root).resolve()
    text, error = _read(root, name)
    if error:
        return [(error, False, False)]
    seen = set()
    out = []
    for target in LINK.findall(text):
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        rel = target.split("#", 1)[0].split("?", 1)[0]
        if not rel or rel in seen:
            continue
        seen.add(rel)
        dest = ((root / name).parent / rel).resolve()
        inside = root in dest.parents or dest == root
        out.append((rel, inside, dest.exists() if inside else False))
    return sorted(out)


def would_change(root, spec, after):
    """Whether writing any of `after` ({name: new text}) could change this check's answer.

    Files are written one at a time. All the growing ones, or all the shrinking ones, give the extreme sizes.
    """
    root = Path(root).resolve()
    if spec["builtin"] != "exists":
        # Other rules judge each file independently. Treat names as paths, not new globs.
        selected = {name: [name] for name in after}
        return _check(root, spec, selected, ()) != _check(root, spec, selected, after)
    if not spec.get("min_bytes"):
        return False
    selected = select(root, spec["files"])
    grows = {n: t for n, t in after.items() if len(t.encode()) > (root / n).stat().st_size}
    shrinks = {n: t for n, t in after.items() if n not in grows}
    return _check(root, spec, selected, grows) != _check(root, spec, selected, shrinks)


def run(root, spec, texts=()):
    """Return (passed, messages). Messages name files and rules, never file contents.

    `texts` replaces the contents of the named files without writing them.
    """
    root = Path(root).resolve()
    return _check(root, spec, select(root, spec["files"]), texts)


def _check(root, spec, selected, texts):
    kind, problems = spec["builtin"], []
    files = sorted({f for found in selected.values() for f in found})
    if not files:
        if spec.get("allow_none"):
            return True, ["no matching files (allowed)"]
        return False, [f"no file matches {', '.join(spec['files'])}"]
    if kind == "exists":
        for pattern, found in selected.items():
            if not found:
                problems.append(f"nothing matches {pattern}")
            elif spec.get("min_bytes") and not any(
                    (len(texts[f].encode()) if f in texts else (root / f).stat().st_size) >= spec["min_bytes"]
                    for f in found):
                problems.append(f"{pattern}: every match is smaller than {spec['min_bytes']} bytes")
        return not problems, problems or [f"{len(files)} file(s) present"]
    if not spec.get("allow_none"):
        for pattern, found in selected.items():
            if not found and not any(ch in pattern for ch in "*?["):
                problems.append(f"missing file: {pattern}")
    for name in files:
        text, error = _read(root, name, texts)
        if error:
            problems.append(error)
            continue
        if kind == "sections":
            headings = [_fold(h) for h in HEADING.findall(text)]
            for want in spec["require"]:
                if not any(_fold(want) in h for h in headings):
                    problems.append(f"{name}: no heading containing {want!r}")
        elif kind == "phrases":
            folded = _fold(text)
            for want in spec.get("require", []):
                if not _has(folded, want):
                    problems.append(f"{name}: missing required phrase {want!r}")
            for bad in spec.get("forbid", []):
                if _has(folded, bad):
                    problems.append(f"{name}: contains forbidden phrase {bad!r}")
        elif kind == "links":
            for target in LINK.findall(text):
                if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                    continue
                rel = target.split("#", 1)[0].split("?", 1)[0]
                if not rel:
                    continue
                dest = ((root / name).parent / rel).resolve()
                if root not in dest.parents and dest != root:
                    problems.append(f"{name}: link {target!r} leaves the project")
                elif not dest.exists():
                    problems.append(f"{name}: broken link {target!r}")
        elif kind == "words":
            count = len(re.findall(r"\b\w[\w'’-]*\b", text))
            if "min" in spec and count < spec["min"]:
                problems.append(f"{name}: {count} words, fewer than {spec['min']}")
            if "max" in spec and count > spec["max"]:
                problems.append(f"{name}: {count} words, more than {spec['max']}")
        elif kind == "table":
            rows = list(csv.DictReader(io.StringIO(text)))
            header = [h.strip() for h in (csv.reader(io.StringIO(text)).__next__() if text.strip() else [])]
            for col in spec["columns"]:
                if col not in header:
                    problems.append(f"{name}: missing column {col!r}")
            for col in spec.get("nonempty", []):
                empty = [i + 2 for i, r in enumerate(rows) if not (r.get(col) or "").strip()]
                if col in header and empty:
                    problems.append(f"{name}: column {col!r} empty on line(s) {', '.join(map(str, empty[:5]))}")
            if len(rows) < spec.get("min_rows", 0):
                problems.append(f"{name}: {len(rows)} rows, fewer than {spec['min_rows']}")
    return not problems, problems or [f"{kind}: {len(files)} file(s) pass"]
