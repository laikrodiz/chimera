"""Preview adoption or rollback. The chat agent checks who replied. This helper checks what they approved."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
CORE = HERE.parents[2] / "chimera"
PACKAGE = CORE / "scripts" if (CORE / "scripts/engine").is_dir() else HERE.parents[4]
if not all(
    p.is_file()
    for p in (CORE / "SKILL.md", PACKAGE / "tools/chimera.py", PACKAGE / "engine/chimera_engine/__init__.py")
):
    raise SystemExit("Install both skills from the full Chimera package first.")
sys.path.insert(0, str(PACKAGE / "engine"))

import yaml
from chimera_engine import VERSION, install, local_work, profiles
from chimera_engine.consent import offer, pending_path, take_reply
from chimera_engine.policy import Policy
from chimera_engine.records import (
    ChimeraError,
    ID_RE,
    PRUNE_DIRS,
    Project,
    TYPES,
    digest,
    is_git,
    is_text,
    load_yaml,
    matches,
    record_folder,
)

ARCHIVE = "old sdlc"
INDEX = ARCHIVE + "/manifest.json"
BACKUP = ARCHIVE + "/originals.zip"
TESTS = ".chimera/local/test-inputs.json"
ENTRIES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", "PROJECT.md"}
ENTRY_NAMES = {name.casefold() for name in ENTRIES}
SKIP = PRUNE_DIRS | {".hg", ".svn", ".cache", ".next", "dist", "build", "target", "vendor"}
CONTROL = {
    "tasks.csv",
    "planning/tasks.csv",
    "docs/project.md",
    ".cursorrules",
    ".github/copilot-instructions.md",
    ".lean-events/events.jsonl",
}
TEXT = {".md", ".mdx", ".txt", ".rst", ".csv", ".jsonl", ".mdc"}


def require(ok, message):
    if not ok:
        raise ChimeraError(message)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "ambiguous duplicate JSON fields")
    return result


def regular(root, name):
    require(
        isinstance(name, str)
        and name == Path(name).as_posix()
        and name not in ("", ".")
        and "\\" not in name
        and not any(ord(c) < 32 for c in name),
        "invalid project path",
    )
    path = install.target(root, name)
    require(not path.is_symlink() and (not path.exists() or path.is_file()), f"unsafe target: {name}")
    return path


def private(p):
    return (
        p.name.lower().startswith((".env", ".netrc", ".npmrc", "id_rsa", "id_ed25519"))
        or p.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".jks"}
        or any(t in p.name.lower() for t in ("credentials", "secret", "password"))
    )


def inventory(root):
    """Fingerprint inputs without running repository code, following links or printing contents."""
    stamps, review, hints, skipped = {}, [], [], []

    def fail(err):
        raise err

    for folder, dirs, names in os.walk(root, onerror=fail):
        for d in dirs[:]:
            p = Path(folder) / d
            if d in SKIP or p.is_symlink() or private(p) or p == root / ARCHIVE:
                dirs.remove(d)
                skipped.append(p.relative_to(root).as_posix())
        for n in names:
            p = Path(folder) / n
            name = p.relative_to(root).as_posix()
            if p.is_symlink() or not p.is_file() or private(p) or n in {".DS_Store", ".git"}:
                skipped.append(name)
                continue
            fingerprint = hashlib.sha256()
            with p.open("rb") as src:
                for block in iter(lambda: src.read(1024 * 1024), b""):
                    fingerprint.update(block)
            stamps[name] = oct(stat.S_IMODE(p.stat().st_mode)) + ":" + fingerprint.hexdigest()
            low = name.lower()
            if (
                n.casefold() in ENTRY_NAMES
                or low in CONTROL
                or low.startswith((".cursor/rules/", ".github/instructions/"))
                or (p.suffix.lower() in TEXT and any(t in low for t in ("sdlc", "workflow", "playbook")))
                or n == "SKILL.md"
            ):
                review.append(name)
            if (
                p.suffix.lower() in TEXT
                or n
                in {
                    "package.json",
                    "Makefile",
                    "pyproject.toml",
                    "Cargo.toml",
                    "go.mod",
                    "build.gradle",
                    "pom.xml",
                    "composer.json",
                }
                or low.startswith(".github/workflows/")
                or n.startswith("test_")
                or ".test." in n
            ):
                hints.append(name)
    snapshot = digest([str(root), VERSION, stamps, sorted(skipped)])
    return dict(
        snapshot=snapshot,
        files=len(stamps),
        review=sorted(review),
        inspect=sorted(hints)[:80],
        additional=max(0, len(hints) - 80),
        skipped=len(skipped),
        existing=(root / "chimera.yml").exists(),
        rollback=(root / INDEX).is_file(),
    ), stamps


def retirable(name):
    p = Path(name)
    return (
        not private(p)
        and (p.suffix.lower() in TEXT or name in CONTROL)
        and not name.lower().startswith((".github/workflows/", ".git/", "old sdlc/"))
        and not set(p.parts).intersection({"src", "tests", "test", "node_modules"})
        and not p.stem.lower().startswith(
            ("readme", "license", "changelog", "contributing", "requirements", "constraints", "cmakelists")
        )
    )


def prepare_files(root, files, scan, stamps):
    require(
        isinstance(files, dict) and set(scan["review"]) <= set(files),
        "Decide how to handle each review file before migration.",
    )
    edits, retired_lines = {}, {}
    for name, decision in files.items():
        path = regular(root, name)
        require(
            name in stamps and isinstance(decision, dict) and is_text(decision.get("reason")),
            f"missing source or reason: {name}",
        )
        action = decision.get("action")
        require(
            set(decision) == ({"action", "reason", "remove"} if action == "strip" else {"action", "reason"}),
            f"unexpected decision fields: {name}",
        )
        if action == "keep":
            continue
        require(retirable(name), f"preserve application files and tests: {name}")
        if action == "archive":
            require(path.name.casefold() not in ENTRY_NAMES, f"strip only the retired instructions from {name}")
            edits[name] = None
        else:
            pieces = decision.get("remove")
            require(
                action == "strip" and isinstance(pieces, list) and pieces,
                f"expected keep, strip or archive: {name}",
            )
            text = path.read_bytes().decode()
            spans = []
            for piece in pieces:
                require(is_text(piece) and piece in text, f"need an exact retired block: {name}")
                start = text.index(piece)
                require(text.find(piece, start + 1) == -1, f"need a unique retired block: {name}")
                spans.append((start, start + len(piece)))
            # Refer to the original file even when removing more than one block.
            retired_lines[name] = []
            limit = len(text)
            for start, end in sorted(spans, reverse=True):
                require(end <= limit, f"overlapping retired blocks: {name}")
                retired_lines[name].append([1 + text.count("\n", 0, start), 1 + text.count("\n", 0, end - 1)])
                text, limit = text[:start] + text[end:], start
            retired_lines[name].reverse()
            edits[name] = text.encode()
    archived = {path for path, body in edits.items() if body is None}
    for name in scan["review"]:
        if Path(name).name.casefold() in ENTRY_NAMES:
            kept = edits[name] if name in edits else (root / name).read_bytes()
            require(b"lean-sdlc" not in kept.lower(), f"{name}: resolve the competing workflow")
            for ref in re.findall(r"\]\(([^)#]+)", kept.decode()):
                target = os.path.normpath(Path(name).parent / ref).replace(os.sep, "/")
                require(target not in archived, f"{name}: still links to {target}")
    return edits, retired_lines


def ledger(root, names, records):
    """A recognizable task ledger must not silently lose open work."""
    for name in names:
        if not name.lower().endswith(".csv"):
            continue
        tasks = [r for r in records if r["type"] == "task" and r["origin"] == name]
        mapped = {r.get("legacy_id", r["id"]): r for r in tasks}
        require(len(mapped) == len(tasks), f"multiple tasks claim the same source ID in {name}")
        seen = set()
        with (root / name).open(encoding="utf-8-sig", newline="") as src:
            for row in csv.DictReader(src):
                cells = {str(k).lower().replace("_", " "): v for k, v in row.items()}
                key = (cells.get("task id") or "").strip()
                if not key:
                    continue
                require(key not in seen, f"ambiguous task ID in {name}: {key}")
                seen.add(key)
                status = (cells.get("status") or "").strip().lower()
                pending = "review pending" in (cells.get("evidence") or "").lower()
                if status in {"completed", "done", "cancelled", "canceled", "closed", "backlog"} and not pending:
                    continue
                require(key in mapped, f"unmapped open work or pending review in {name}: {key}")
                owner = (cells.get("owner") or "").strip()
                require(not owner or mapped[key].get("owner") == owner, f"{key}: preserve the original owner")
                deps = cells.get("dependencies") or cells.get("depends on") or ""
                for dep in re.split(r"[,;\s]+", deps):
                    if dep in mapped:
                        require(
                            mapped[dep]["id"] in mapped[key].get("depends_on", []),
                            f"{key}: preserve open dependency {dep}",
                        )


def git_paths(root, *args, paths=None):
    """Query the target index without optional writes, project monitors or shell expansion."""
    error = "cannot inspect Git visibility. Check the repository and retry"
    data = None if paths is None else b"".join(os.fsencode(n) + b"\0" for n in paths)
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
            cwd=root,
            input=data,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ChimeraError(error) from exc
    # check-ignore exits 1 when no paths were excluded.
    require(result.returncode == 0 or (paths is not None and result.returncode == 1), error)
    require(not result.stdout or result.stdout.endswith(b"\0"), error)
    return os.fsdecode(result.stdout).split("\0")[:-1]


def hidden_paths(required, hidden, reasons):
    # One example per rule and area. A large runtime must not crowd out checks or other skill folders.
    groups = {}
    for name, role in required.items():
        if name in hidden:
            area = name.partition("/")[0] if role == "runtime" else name.rpartition("/")[0]
            reason = reasons.get(name, "absent from git ls-files")
            groups.setdefault((reason, role, area), []).append(name)
    lines = [f"Git hides {len(hidden)} required path(s)."]
    for (reason, role, _), names in list(groups.items())[:12]:
        show = names[:4] if role == "entry" else names[:1]
        more = f" (+{len(names) - len(show)} more)" if len(names) > len(show) else ""
        lines.append(f"  {role} {', '.join(map(repr, show))}{more} — {reason}")
    if len(groups) > 12:
        lines.append(f"  … and {len(groups) - 12} other groups")
    lines.append(
        "Review a narrow exception for each shared path and its parent folders. "
        "Keep private files excluded. Preview again."
    )
    raise ChimeraError("\n".join(lines))


def visibility(root, required, existing):
    """Use the same file selection as the checker. Ask Git about future files without creating them."""
    if not is_git(root):
        require(
            not any((d / ".git").exists() for d in (root, *root.parents)),
            "cannot inspect Git visibility. Check the repository and retry",
        )
        return None
    visible = set(git_paths(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."))
    # A tracked file stays visible even when the new .gitignore would hide an untracked copy.
    for name in (INDEX, BACKUP, TESTS, install.PENDING, ".chimera/local/upgrade.previous.zip"):
        require(name not in visible, f"Git can see the private path {name!r}. Review its tracking before migration")
    missing = required.keys() - visible
    reasons = {}
    if missing:
        for parent in {p for n in missing for p in Path(n).parents if p.parts}:
            if (root / parent / ".git").exists():
                name = min(n for n in missing if n.startswith(parent.as_posix() + "/"))
                raise ChimeraError(f"Git cannot share {name!r} from a nested repository. Check the project root")
        fields = git_paths(root, "check-ignore", "-v", "-z", "--stdin", paths=sorted(missing))
        require(len(fields) % 4 == 0, "incomplete Git visibility report")
        for i in range(0, len(fields), 4):
            source, line, pattern, name = fields[i : i + 4]
            if not pattern.startswith("!"):  # verbose Git also reports explicit inclusions
                reasons[name] = f"{source}:{line} ({pattern!r})"
    hidden = (missing & existing) | reasons.keys()
    if hidden:
        hidden_paths(required, hidden, reasons)
    return visible & existing


def check_inputs(root, checks, remaining):
    """Include every declared match and direct project file argument. Never evaluate a command."""
    inputs = {}
    for key, check in checks.items():
        for pattern in check.get("covers", []) + check.get("files", []):
            if any(c in pattern for c in "*?["):
                selected = sorted(n for n in remaining if matches(n, [pattern]))
            else:
                selected = [pattern] if pattern in remaining else []
            require(selected, f"{key}: unmatched check input {pattern}")
            inputs.update(dict.fromkeys(selected, f"check {key}"))
        for arg in check.get("command", []):
            path = Path(os.path.normpath(root / arg))
            if not path.is_relative_to(root):
                continue
            rel = path.relative_to(root)
            name = rel.as_posix()
            if name not in remaining:
                # External tools and dependency environments are not project inputs. Never open a
                # private file or follow a link to discover the contents of a skipped argument.
                if PRUNE_DIRS.intersection(rel.parts):
                    continue
                for part in reversed((rel, *rel.parents)):
                    require(not os.path.islink(root / part), f"{key}: use a regular check file instead of a link")
                if not os.path.isfile(path):
                    continue
                require(not any(private(Path(p)) for p in rel.parts), f"{key}: cannot verify a private check input")
                require(SKIP.intersection(rel.parts), f"{key}: check refers to a retired or unverified file")
            inputs[name] = f"check {key}"
    return inputs


def build(root, spec, scan, stamps):
    require(
        not scan["existing"] and not (root / ".chimera").exists(),
        "Existing or partial Chimera installation. Inspect it with doctor before any maintenance.",
    )
    require(not (root / ARCHIVE).exists() and not (root / ARCHIVE).is_symlink(), "old sdlc already exists")
    require(
        set(spec) == {"snapshot", "kind", "project", "unresolved", "files", "checks", "always", "records"},
        "expected snapshot, kind, project, unresolved, files, checks, always and records",
    )
    require(spec["snapshot"] == scan["snapshot"], "project changed since inspection. Scan again")
    require(
        spec["unresolved"] == [] and is_text(spec["project"]), "resolve open questions and describe the project"
    )
    kind = spec["kind"]
    require(kind in profiles.KINDS, "unknown project kind")
    edits, retired_lines = prepare_files(root, spec["files"], scan, stamps)
    checks, always = spec["checks"], spec["always"]
    require(
        isinstance(checks, dict) and checks and isinstance(always, list) and always,
        "identify real checks and at least one project-wide check",
    )
    config = load_yaml(profiles.render(kind), "chimera.yml")
    config.update(checks=checks, always=always)
    policy = Policy(config)
    if notice := policy.reuse_notice():
        raise ChimeraError(notice + " Update the proposal before preview.")
    if kind == "software":
        require(
            any("command" in checks[x] and checks[x].get("covers") for x in always),
            "software needs a project-wide command and its tested files",
        )
    remaining = set(stamps) - {n for n, value in edits.items() if value is None}
    inputs = check_inputs(root, checks, remaining)
    bundle = install.bundle((PACKAGE / "engine/chimera_engine", PACKAGE / "tools/chimera.py", CORE), install.SKILL)
    for name in bundle:
        require(not regular(root, name).exists(), f"existing Chimera component: {name}")
    generated = dict(bundle)
    generated[install.MANIFEST] = encode(install.manifest(bundle))
    generated["chimera.yml"] = yaml.safe_dump(config, sort_keys=False, allow_unicode=True).encode()
    records = spec["records"]
    required = {}
    require(isinstance(records, list) and records, "identify the project's active records")
    for item in records:
        require(isinstance(item, dict), "each record must be an object")
        r = dict(item)
        ident, typ = r.get("id"), r.get("type")
        require(
            is_text(ident) and ID_RE.fullmatch(ident),
            "use an uppercase ID such as RULE-001 or TASK-001, with a hyphen",
        )
        require(typ in TYPES, "unknown record type")
        require(is_text(r.get("status")), f"{ident}: state the record status")
        require(r.get("origin") in stamps, f"{ident}: cite a project source")
        if typ in {"rule", "policy", "decision"} and r.get("status") in {"active", "accepted"}:
            require(
                r.get("paths") or "global" in r.get("scope", []),
                f"{ident}: identify affected paths or explicitly choose global scope",
            )
        if typ == "task":
            require(
                r.get("status") == "proposed"
                and r.get("acceptance")
                and r.get("owns")
                and is_text(r.get("outcome"))
                and not ({"claimed_by", "delivery", "evidence"} & r.keys()),
                f"{ident}: import unfinished work as proposed, with scope and acceptance only",
            )
        name = f"{record_folder(typ, policy)}/{ident}.md"
        require(name not in generated and not regular(root, name).exists(), f"record collision: {name}")
        required[name] = "record"
        body = r.pop("body", "")
        generated[name] = (
            "---\n" + yaml.safe_dump(r, sort_keys=False, allow_unicode=True) + "---\n" + body + "\n"
        ).encode()
    require(
        any(r["status"] in {"active", "accepted", "proposed"} for r in records),
        "identify current requirements or open work before migrating",
    )
    ledger(root, spec["files"], records)
    for n in ("AGENTS.md", "CLAUDE.md", "PROJECT.md", ".gitignore"):
        old = install.contents(regular(root, n))
        kept = edits.get(n, old) or b""
        text = kept.decode()
        if n == ".gitignore":
            additions = ["__pycache__/", ".claude/settings.local.json"]
            # Later rules can undo an earlier exclusion. Keep private directories excluded last.
            extra = "\n".join(
                [s for s in additions if s not in text.splitlines()] + [".chimera/local/", "/old sdlc/"]
            )
        else:
            extra = {
                "AGENTS.md": profiles.agents_md(),
                "CLAUDE.md": profiles.claude_md(),
                "PROJECT.md": spec["project"],
            }[n]
        if extra and extra.strip() not in text.splitlines():
            kept += (b"\n" if kept and not kept.endswith(b"\n") else b"") + extra.rstrip().encode() + b"\n"
        if kept != old:
            edits[n] = kept
    required.update(inputs)
    required.update(dict.fromkeys(("AGENTS.md", "PROJECT.md", "CLAUDE.md", "chimera.yml"), "entry"))
    required.update(dict.fromkeys([install.MANIFEST, *bundle], "runtime"))
    visible = visibility(root, required, stamps.keys() | inputs.keys())
    selected = remaining if visible is None else remaining & visible
    # A directly named script in a skipped directory (such as vendor/) also needs a content fingerprint.
    approval_inputs = {
        "visible": sorted(visible) if visible is not None else None,
        "scripts": {name: local_work._hash_path(root, name) for name in inputs.keys() - stamps.keys()},
    }
    if policy.code_requires_command_check:
        generated[TESTS] = encode(
            {n: local_work._hash_path(root, n) for n in local_work.test_paths(policy, selected)}
        )
    edits.update(generated)
    # Validate in isolation. Never install into, import from or execute tests in the target to prepare a preview.
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td).resolve()
        for n in selected:
            if n.endswith(".md") and n.startswith(("knowledge/", "tasks/TASK-")):
                install.write(stage / n, (root / n).read_bytes())
        for n, body in edits.items():
            # Git already resolved tracked files, nested exceptions and workstation rules.
            if body is not None and not (visible is not None and n == ".gitignore"):
                install.write(regular(stage, n), body)
        validate(stage, records)
    return edits, set(bundle), retired_lines, required, approval_inputs


def validate(root, records):
    project = Project(root)
    errors = list(install.faults(root)) + project.issues()[0]
    for item in records:
        record = project.get(item["id"])
        errors.extend(project.record_issues(record))
    require(not errors, "; ".join(errors))


def archive(root, edits, spec):
    entries = {}
    raw = io.BytesIO()
    with ZipFile(raw, "w") as out:
        for name, value in sorted(edits.items()):
            path = regular(root, name)
            old = install.contents(path)
            mode = stat.S_IMODE(path.stat().st_mode) if old is not None else None
            if old is not None:
                out.writestr(ZipInfo(name), old, compress_type=ZIP_DEFLATED)
            entries[name] = dict(before=digest(old), mode=mode, after=digest(value))
    created = directories(root, edits) | {root / ARCHIVE}
    index = dict(
        version=VERSION,
        files=entries,
        created_dirs=sorted(p.relative_to(root).as_posix() for p in created),
        decisions={k: {"action": v["action"], "reason": v["reason"]} for k, v in spec["files"].items()},
        records={r["id"]: r["origin"] for r in spec["records"]},
    )
    with ZipFile(raw, "a") as out:
        out.comment = digest(index).encode()
    edits[BACKUP] = raw.getvalue()
    index["archive"] = digest(edits[BACKUP])
    edits[INDEX] = encode(index)


def directories(root, edits):
    return {
        p
        for name in (*edits, install.PENDING)
        for p in (root / name).parents
        if root in p.parents and not p.exists()
    }


def undo(root):
    manifest = json.loads(regular(root, INDEX).read_bytes(), object_pairs_hook=unique)
    raw = regular(root, BACKUP).read_bytes()
    require(digest(raw) == manifest.pop("archive"), "migration archive changed")
    require(not install.busy(root), "finish pending work before rollback")
    require(not (root / ".chimera/local/work").exists(), "later work exists. Preserve it before rollback")
    edits, modes = {}, {}
    runtime = install.metadata(regular(root, install.MANIFEST))["files"]
    require(
        not list(install.faults(root))
        and all(
            n.startswith((".chimera/chimera_engine/", install.SKILL + "/"))
            or n in (install.STUB, ".chimera/chimera.py")
            for n in runtime
        ),
        "unexpected runtime changes",
    )
    allowed = set(runtime) | {TESTS, install.MANIFEST, "chimera.yml", ".gitignore"} | ENTRIES
    with ZipFile(io.BytesIO(raw)) as z:
        entries = manifest["files"]
        originals = {n for n, item in entries.items() if item["mode"] is not None}
        require(
            z.comment == digest(manifest).encode() and sorted(z.namelist()) == sorted(originals),
            "archive and migration manifest disagree",
        )
        # A recorded installer upgrade may change the managed files, never the owner's files.
        if manifest["version"] != install.installed(root):
            before = {
                n: "100644:" + item["after"]
                for n, item in entries.items()
                if n in runtime or n == install.MANIFEST
            }
            after = {n: local_work._hash_path(root, n) for n in set(runtime) | {install.MANIFEST}}
            require(install.verified_upgrade(root, before, after), "cannot verify intervening runtime upgrade")
            for name in after:
                entries[name] = dict(mode=None, after=after[name].split(":")[1], before=digest(None))
        for name, item in entries.items():
            path = regular(root, name)
            current = install.contents(path)
            require(digest(current) == item["after"], f"changed after migration: {name}. Preserve the edit first")
            mode = item["mode"]
            if current is not None:
                require(
                    stat.S_IMODE(path.stat().st_mode) == (mode if mode else 0o644),
                    f"permissions changed after migration: {name}",
                )
            if mode is None:
                require(
                    name in allowed
                    or (
                        name.startswith("knowledge/") and path.suffix == ".md" and path.stem in manifest["records"]
                    ),
                    f"unexpected rollback target: {name}",
                )
                edits[name] = None
            else:
                require(
                    name in ENTRIES | {".gitignore"} or (name in manifest["decisions"] and retirable(name)),
                    f"unexpected archive entry: {name}",
                )
                require(isinstance(mode, int) and 0 <= mode <= 0o777, "invalid file permissions")
                modes[name] = mode
                edits[name] = z.read(name)
            require(digest(edits[name]) == item["before"], f"backup mismatch: {name}")
    edits[INDEX] = edits[BACKUP] = None
    created = {install.target(root, name) for name in manifest["created_dirs"]}
    require(
        created <= {p for n in (*edits, install.PENDING) for p in (root / n).parents if root in p.parents},
        "unexpected archive directories",
    )
    return edits, modes, set(runtime), created


def review(root, plan, rollback):
    scan, stamps = inventory(root)
    required, inputs = {}, None
    if rollback:
        edits, modes, bundle, created = undo(root)
        summary = {
            "operation": "rollback",
            "restore": sorted(modes),
            "remove": sorted(n for n, v in edits.items() if v is None and n not in bundle),
        }
        records = []
    else:
        require(
            plan.is_file() and not plan.is_symlink() and root not in plan.resolve().parents,
            "use a regular proposal file outside the project",
        )
        if os.name == "posix":
            require(plan.stat().st_mode & 0o077 == 0, "use a private proposal file with permissions 0600")
        raw = plan.read_bytes()
        spec = json.loads(raw, object_pairs_hook=unique)
        require(isinstance(spec, dict), "the proposal must be one JSON object")
        edits, bundle, retired_lines, required, inputs = build(root, spec, scan, stamps)
        records, modes = spec["records"], {}
        summary = dict(
            operation="migrate",
            backup=ARCHIVE + "/",
            kind=spec["kind"],
            project=spec["project"],
            archive=sorted(k for k, v in edits.items() if v is None),
            edit=sorted(k for k, v in edits.items() if v is not None and k in stamps),
            create=sorted(k for k in edits if k not in stamps and k not in bundle),
            retired_lines=retired_lines,
            decisions={n: d["reason"] for n, d in spec["files"].items()},
            records={
                r["id"]: {k: r[k] for k in ("title", "type", "origin", "status", "owner", "legacy_id") if k in r}
                for r in records
            },
            checks=spec["checks"],
            always=spec["always"],
        )
        archive(root, edits, spec)
        created = directories(root, edits)
    summary.update(root=str(root), version=VERSION, runtime_files=len(bundle))
    expected = {}
    for name in edits:
        mode, previous = install.original(regular(root, name))
        expected[name] = (mode, digest(previous))
    fingerprint = digest(
        [
            summary,
            None if rollback else [str(plan.resolve()), digest(raw)],
            scan["snapshot"],
            inputs,
            {k: digest(v) for k, v in edits.items()},
            expected,
            modes,
            sorted(str(p) for p in created),
        ]
    )
    return summary, fingerprint, edits, modes, records, created, expected, required


def run(root, plan=None, ticket=None, rollback=False, *, reply=None):
    require(
        root.is_dir()
        and not root.is_symlink()
        and root.resolve().parent != root.resolve()
        and root.resolve() not in HERE.parents,
        "choose a real project directory",
    )
    root = root.resolve()
    require(not (root / install.PENDING).exists(), "interrupted install. Inspect and recover first")
    require((ticket is None) == (reply is None), "provide both the preview ID and the later chat reply")
    require(not rollback or plan is None, "rollback cannot take a plan")
    if plan is None and not rollback:
        require(ticket is None, "preview the proposal first")
        return inventory(root)[0]

    pending = pending_path(root)
    operation = "rollback" if rollback else "migrate"
    if ticket is None:
        pending.unlink(missing_ok=True)
        summary, fingerprint, *_ = review(root, plan, rollback)
        ticket = offer(pending, fingerprint, operation)
        action = "roll back this migration" if rollback else "migrate this project"
        return dict(summary, id=ticket, question=f"Do you want me to {action} now? Reply Yes or No.")

    approved = take_reply(pending, ticket, reply, operation)
    if approved is None:
        return {"result": "Cancelled. No changes made."}
    _, fingerprint, edits, modes, records, created, expected, required = review(root, plan, rollback)
    require(approved == fingerprint, "project, Git visibility or plan changed since preview. Preview again")

    def verify():
        for name, body in edits.items():
            path = regular(root, name)
            require(install.contents(path) == body, f"write mismatch: {name}")
            if name in modes:
                path.chmod(modes[name])
        if not rollback:
            visibility(root, required, set(required))
            validate(root, records)

    if not rollback:
        (root / ARCHIVE).mkdir(mode=0o700)
    try:
        install.replace(root, edits, verify, expected=expected, created=() if rollback else created)
    except BaseException:
        if not rollback:
            install.remove_empty(created)
        raise
    # This operation has a separate durable archive. Remove only our own transient installer copy.
    (root / install.PENDING).with_name("upgrade.previous.zip").unlink()
    if rollback:
        install.remove_empty(created)
    return dict(
        result="Rolled back" if rollback else "Migrated. Run doctor and verify the agreed checks.", preview=ticket
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument(
        "--reply",
        nargs=2,
        metavar=("PREVIEW_ID", "ANSWER"),
        help="relay the next human chat reply (Yes or No) for the matching preview",
    )
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    try:
        ticket, reply = args.reply or (None, None)
        print(encode(run(args.root, args.plan, ticket, args.rollback, reply=reply)).decode(), end="")
    except (ChimeraError, ValueError, OSError, TypeError, KeyError, BadZipFile, csv.Error, yaml.YAMLError) as exc:
        parser.exit(1, f"Blocked: {exc}\n")
