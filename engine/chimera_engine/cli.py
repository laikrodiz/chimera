"""Command line for Chimera. Run `python3 tools/chimera.py --help`."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import VERSION
from .adapters import get_platform
from .context import closure, render
from .fingerprint import compute, explain
from .gate import rank, run_gate
from . import profiles
from .policy import Policy, _fence_transition
from .records import (
    CHAIN, FINISHED, LINKS, PRUNE_DIRS, RECORD_FOLDERS, TYPES, Project, ChimeraError,
    as_date, git, is_git, is_text, load_yaml, matches, matches_owns, patterns_overlap, set_field,
)
from .verify import verify_task

PREFIX = {
    "task": "TASK", "feature": "FEAT", "rule": "RULE", "decision": "DEC",
    "component": "ARCH", "process": "OPS", "policy": "POL",
    "objective": "OBJ", "capability": "CAP",
}


def warn_broken(project):
    for path, msg in sorted(project.broken.items()):
        print(f"WARN skipped {path}: {msg}", file=sys.stderr)


def new_id(kind, existing=(), root=None):
    prefix = PREFIX[kind]
    id_pat = re.compile(rf"^{re.escape(prefix)}-(\d+)\Z")
    stem_pat = re.compile(rf"^{re.escape(prefix)}-(\d+)(?:-|\Z)")
    max_num = 0
    existing_set = set(existing)
    for ident in existing_set:
        m = id_pat.match(str(ident))
        if m:
            max_num = max(max_num, int(m.group(1)))
    if root is not None:
        folder = Path(root) / RECORD_FOLDERS[kind]
        if folder.is_dir():
            for path in folder.glob("*.md"):
                m = stem_pat.match(path.stem)
                if m:
                    max_num = max(max_num, int(m.group(1)))
    num = max_num + 1
    while True:
        ident = f"{prefix}-{num:03d}"
        if ident not in existing_set:
            return ident
        num += 1


def _slugify(title, max_len=40):
    slug = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug


def _find_bundled_sources():
    """Locate bundled engine, CLI, and canonical skill files relative to this engine package."""
    engine_pkg = Path(__file__).resolve().parent
    cli_src = engine_pkg.parents[1] / "tools" / "chimera.py"
    skill_src = None
    for candidate in (engine_pkg.parents[2], engine_pkg.parents[1] / ".agents" / "skills" / "chimera"):
        if (candidate / "SKILL.md").is_file() and (candidate / "references").is_dir():
            skill_src = candidate
            break
    return engine_pkg, cli_src if cli_src.is_file() else None, skill_src


def _bootstrap_runtime(root, skills_root, *, upgrade=False):
    """Copy local CLI, engine, and skill files into root (or upgrade them in place)."""
    updated = []
    engine_pkg, cli_src, skill_src = _find_bundled_sources()
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
    root_resolved = Path(root).resolve()
    eng_dst = root / "engine" / "chimera_engine"
    if upgrade and eng_dst.is_symlink():
        raise ChimeraError(f"refusing to upgrade symlinked engine directory: {eng_dst}")
    same_eng = eng_dst.exists() and engine_pkg.resolve() == eng_dst.resolve()
    if not same_eng and (upgrade or not eng_dst.exists()):
        eng_dst.parent.mkdir(parents=True, exist_ok=True)
        if upgrade and eng_dst.exists():
            staging = eng_dst.parent / f".chimera_engine.upgrade.{os.getpid()}"
            if staging.exists():
                shutil.rmtree(staging)
            shutil.copytree(engine_pkg, staging, ignore=ignore)
            backup = eng_dst.parent / f".chimera_engine.old.{os.getpid()}"
            if backup.exists():
                shutil.rmtree(backup)
            eng_dst.rename(backup)
            try:
                staging.rename(eng_dst)
            except OSError:
                backup.rename(eng_dst)
                raise
            finally:
                if staging.exists():
                    shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(backup, ignore_errors=True)
        else:
            shutil.copytree(engine_pkg, eng_dst, ignore=ignore)
        updated.append("engine/chimera_engine/")
    if cli_src is not None:
        cli_dst = root / "tools" / "chimera.py"
        if upgrade and cli_dst.is_symlink():
            raise ChimeraError(f"refusing to upgrade symlinked CLI file: {cli_dst}")
        same_cli = cli_dst.exists() and cli_src.resolve() == cli_dst.resolve()
        if not same_cli and (upgrade or not cli_dst.exists()):
            cli_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cli_src, cli_dst)
            updated.append("tools/chimera.py")
    if skill_src is not None:
        skills_clean = profiles.normalize_skills_root(skills_root)
        skill_dst = root / skills_clean
        skill_dst_resolved = skill_dst.resolve()
        try:
            skill_dst_resolved.relative_to(root_resolved)
            inside_root = True
        except ValueError:
            inside_root = False
        if upgrade and not inside_root:
            raise ChimeraError(f"refusing to upgrade skills_root outside project root: {skills_root}")
        same_skill = skill_dst.exists() and skill_src.resolve() == skill_dst_resolved
        if inside_root and not same_skill and (upgrade or not (skill_dst / "SKILL.md").exists()):
            skill_dst.mkdir(parents=True, exist_ok=True)
            skill_text = (skill_src / "SKILL.md").read_text(encoding="utf-8")
            # Strip global-install-only CLI note when copying into a self-contained project.
            skill_text = re.sub(
                r"\nIf the current project does not have `tools/chimera\.py` yet[^\n]*\n",
                "\n",
                skill_text,
                count=1,
            )
            (skill_dst / "SKILL.md").write_text(skill_text, encoding="utf-8")
            for sub in ("references", "assets"):
                src_sub = skill_src / sub
                dst_sub = skill_dst / sub
                if not src_sub.is_dir():
                    continue
                if upgrade:
                    # Copy bundled files in place so custom project-added templates/docs survive.
                    for src_file in sorted(src_sub.rglob("*")):
                        if not src_file.is_file() or src_file.name == ".DS_Store" or src_file.suffix == ".pyc":
                            continue
                        if "__pycache__" in src_file.parts:
                            continue
                        rel = src_file.relative_to(src_sub)
                        dst_file = dst_sub / rel
                        dst_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_file, dst_file)
                elif not dst_sub.exists():
                    shutil.copytree(src_sub, dst_sub, ignore=ignore)
            updated.append(f"{skills_clean}/")
    return updated


@contextmanager
def _id_lock(root, timeout=10.0, stale_after=60.0):
    """Cross-platform exclusive lockfile for atomic sequential ID allocation."""
    lock_path = Path(root) / ".chimera" / "local" / ".new-id.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    fd = None
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
            os.close(fd)
            fd = None
            break
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
                if age > stale_after:
                    lock_path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise ChimeraError(f"timed out waiting for ID lock {lock_path} (remove it if no chimera process is running)")
            time.sleep(0.02)
    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def cmd_new(project, args):
    kind = args.type
    folder = Path(RECORD_FOLDERS[kind])
    template = project.root / project.policy.skills_root / "assets" / "templates" / f"{kind}.md"
    if template.is_file():
        template_text = template.read_text(encoding="utf-8")
    else:
        _, _, skill_src = _find_bundled_sources()
        bundled = (skill_src / "assets" / "templates" / f"{kind}.md") if skill_src is not None else None
        if bundled is not None and bundled.is_file():
            print(f"WARN template missing at {project.policy.skills_root}/assets/templates/{kind}.md; used bundled template.",
                  file=sys.stderr)
            template_text = bundled.read_text(encoding="utf-8")
        else:
            print(f"WARN template not found for {kind}; wrote minimal stub (missing mode, outcome, skills, and acceptance fields).",
                  file=sys.stderr)
            template_text = f"---\nid: X\ntype: {kind}\ntitle: X\nsummary: One factual sentence.\nstatus: draft\n---\n\n# X\n"
    slug = _slugify(args.title)
    (project.root / folder).mkdir(parents=True, exist_ok=True)
    with _id_lock(project.root):
        taken = set(project.records)
        while True:
            ident = new_id(kind, taken, root=project.root)
            filename = f"{ident}-{slug}.md" if slug else f"{ident}.md"
            target = project.root / folder / filename
            text = re.sub(r"^id: .*$", f"id: {ident}", template_text, count=1, flags=re.M)
            text = re.sub(r"^title: .*$", "title: " + json.dumps(args.title, ensure_ascii=False), text, count=1, flags=re.M)
            try:
                with target.open("x", encoding="utf-8") as handle:
                    handle.write(text)
                break
            except FileExistsError:
                taken.add(ident)
    print(f"Created {target.relative_to(project.root)} ({ident}). Fill it in; it stays a draft until you activate it.")


def cmd_list(project, args):
    warn_broken(project)
    rows = []
    for r in project.records.values():
        if args.type and r.type != args.type or args.status and r.status != args.status:
            continue
        if not (args.all or args.status) and not project.is_current(r):
            continue
        if args.command == "search":
            terms = args.query.casefold().split()
            text = r.raw.casefold()
            if not terms or not all(t in text for t in terms):
                continue
            score = sum(text.count(t) + 5 * str(r.meta.get("title", "")).casefold().count(t) for t in terms)
        else:
            score = 0
        rows.append((-score, r.id, f"{r.id} [{r.type}/{r.status}] {r.meta.get('title', '')} — {r.summary}"))
    rows.sort()
    for row in rows[args.offset:args.offset + args.limit]:
        print(row[2])
    print(f"Showing {len(rows[args.offset:args.offset + args.limit])} of {len(rows)}.")


def cmd_history(project, args):
    origin = project.get(args.id)
    pending, seen = [origin.id], set()
    while pending:
        i = pending.pop()
        if i in seen or i not in project.records:
            continue
        seen.add(i)
        pending += project.get(i).links("supersedes") + project.successors(i, effective_only=False)
    decisions = sorted((project.get(i) for i in seen if project.get(i).type == "decision"),
                       key=lambda r: (str(r.meta.get("recorded_at", "")), r.id))
    for r in decisions:
        state = "current" if project.is_current(r) else (
            "scheduled" if r.status == "accepted" and not project.effective(r) else "historical")
        print(f"{r.id} [{state}; {r.status}] {r.meta.get('title')}")
        print(f"  recorded {r.meta.get('recorded_at', '?')} · effective {r.meta.get('effective_from', 'on acceptance')}"
              f" · authority {r.meta.get('authority', '?')} · supersedes {', '.join(r.links('supersedes')) or 'none'}")
    if not decisions:
        print("No linked decisions.")


def cmd_impact(project, args):
    if bool(args.id) == bool(args.path):
        raise ChimeraError("give exactly one of ID or --path")
    hit = {args.id} if args.id else {r.id for r in project.records.values()
                                    if matches(args.path, r.meta.get("paths", []) or [])}
    while True:
        more = {r.id for r in project.records.values()
                if any(set(r.links(l)) & hit for l in LINKS)} - hit
        if not more:
            break
        hit |= more
    print("Candidates to review (links and paths suggest impact; they do not prove it):")
    for i in sorted(hit):
        if i in project.records:
            print(f"- {i} [{project.get(i).type}/{project.get(i).status}] {project.get(i).meta.get('title')}")
    if not hit:
        print("No mapped records. Check component paths before concluding there is no impact.")


def evidence_dir(project, task_id):
    return project.root / ".chimera" / "local" / task_id


def cmd_check(project, args):
    task = project.task(args.id)
    prints = compute(project, task.id)
    v = verify_task(project, task.id)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = evidence_dir(project, task.id) / f"{stamp}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"task": task.id, "recorded_at": stamp, "provisional": True,
                                  "fingerprints": prints, "results": v.results, "problems": v.problems,
                                  "notes": v.notes}, indent=2, sort_keys=True), encoding="utf-8")
    for name, r in v.results.items():
        print(f"{r['state'].upper():12} {name}  ({len(r['attempts'])} attempt{'s' if len(r['attempts']) > 1 else ''})")
    for p in v.problems:
        print(f"PROBLEM      {p}")
    for n in v.notes:
        print(f"NOTE         {n}")
    decision = ("Run finish for local completion." if project.policy.workflow == "local"
                else "Only the protected gate's own run counts for acceptance.")
    print(f"\nProvisional result saved to {target.relative_to(project.root)}. {decision}")
    return 0 if v.ok else 1


def cmd_status(project, args):
    task = project.task(args.id)
    print(f"{task.id} [{task.status}] {task.meta.get('title')}"
          + (f" · claimed by {task.meta['claimed_by']}" if task.meta.get("claimed_by") else ""))
    if project.policy.workflow == "local":
        from .local_work import finish_status
        last, fresh = finish_status(project, task)
        if last is not None:
            print(f"Last finish: {last['result'].upper()} ({'current inputs' if fresh else 'STALE'}).")
        else:
            print(f"No local finish run yet. Run: finish {task.id}")
        return 0
    runs = sorted(evidence_dir(project, task.id).glob("*.json"))
    if not runs:
        print("No local check run yet. Run: check " + task.id)
        return 0
    last = json.loads(runs[-1].read_text(encoding="utf-8"))
    reasons = explain(last["fingerprints"], compute(project, task.id))
    verdict = "passing" if not last["problems"] else f"{len(last['problems'])} problem(s)"
    if reasons:
        print(f"Last local run ({last['recorded_at']}, {verdict}) is STALE:")
        for r in reasons:
            print(f"  - {r}")
    else:
        print(f"Last local run ({last['recorded_at']}) is fresh: {verdict}.")
    return 0


def cmd_move(project, args, claim=False):
    task = project.task(args.id)
    if project.policy.workflow == "local":
        if claim or args.state == "active":
            from .local_work import start
            return start(project, args.id)
        if args.state == "delivered":
            from .local_work import finish_status
            delivery = task.meta.get("delivery")
            if task.status != "accepted" or not isinstance(delivery, dict) or not is_text(delivery.get("ref")):
                raise ChimeraError("delivery needs a verified, accepted task and a delivery.ref")
            last, fresh = finish_status(project, task)
            if last is None or last.get("result") != "verified" or not fresh:
                raise ChimeraError(f"delivery needs a fresh verified finish for {task.id}; run finish {task.id}")
        if args.state in {"verified", "accepted"}:
            raise ChimeraError(f"use finish {args.id} to verify local completion")
    target = "active" if claim else args.state
    if target not in CHAIN + ["cancelled"]:
        raise ChimeraError(f"unknown state {target}")
    current = task.status
    if target != "cancelled" and (current, target) != ("verified", "active") and rank(target) <= rank(current):
        raise ChimeraError(f"{current} → {target} is not a legal transition")
    path = project.root / task.path
    if claim:
        who = get_platform("local", project.root).author()
        set_field(path, "claimed_by", who)
        print(f"Claimed {task.id} as {who}.")
    set_field(path, "status", target)
    print(f"{task.id}: {current} → {target} (local edit).")
    return 0


def cmd_due(project, args):
    horizon = project.today + dt.timedelta(days=args.days)
    rows = []
    for r in project.records.values():
        for key, label in (("review_by", "review"), ("measure_at", "measure outcome")):
            if key in r.meta:
                try:
                    when = as_date(r.meta[key])
                except ChimeraError:
                    continue
                if when <= horizon and not (r.type == "objective" and key == "measure_at"
                                            and r.meta.get("stage") in {"evaluated", "retained", "revised", "retired"}):
                    rows.append((when, f"{'OVERDUE' if when < project.today else 'due'} {when} {label}: {r.id} — {r.meta.get('title')} (owner {r.meta.get('owner', '?')})"))
    for w in project.policy.waivers:
        when = as_date(w["expires"])
        if when <= horizon:
            rows.append((when, f"{'EXPIRED' if when < project.today else 'expires'} {when} waiver: {w['check']} — {w['reason']}"))
    for _, line in sorted(rows):
        print(line)
    print(f"{len(rows)} item(s) due within {args.days} days." if rows else "Nothing due.")
    return 1 if any(line.startswith(("OVERDUE", "EXPIRED")) for _, line in rows) else 0


def cmd_codeowners(project, args):
    policy = project.policy
    print("# Generated by `chimera codeowners` from chimera.yml authority classes. Regenerate after editing chimera.yml.")
    for name, spec in policy.authority.items():
        owners = sorted(f"@{login}" for login, p in policy.principals.items() if spec["role"] in p.get("roles", []))
        print(f"\n# {name}: requires {spec['role']}")
        for pattern in spec["paths"]:
            print(f"/{pattern.lstrip('/')} {' '.join(owners) or '# no principal holds this role'}")
    for record in sorted(project.records.values(), key=lambda r: r.path):
        extra = set(policy.classify(record.path, [record.type])) - set(policy.classify(record.path))
        if extra:
            roles = {role for _, role in policy.classify(record.path, [record.type])}
            owners = sorted("@" + user for user in policy.principals if roles & policy.roles(user))
            if owners:
                print("/" + record.path.replace(" ", "\\ ") + " " + " ".join(owners))
    return 0


def _parse_skill_frontmatter(path):
    text = path.read_text(encoding="utf-8-sig")
    m = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.S)
    if not m:
        raise ChimeraError("missing YAML front matter")
    meta = load_yaml(m.group(1), str(path))
    if not isinstance(meta, dict):
        raise ChimeraError("YAML front matter must be a mapping")
    name = meta.get("name")
    desc = meta.get("description")
    if not is_text(name):
        raise ChimeraError("front matter requires nonempty 'name'")
    if not is_text(desc):
        raise ChimeraError("front matter requires nonempty 'description'")
    return name.strip(), desc.strip()


def _references_skill(text, root, canonical_resolved):
    candidates = []
    for span in re.findall(r"`([^`\r\n]+)`", text):
        cleaned = span.strip()
        if cleaned.endswith("SKILL.md"):
            candidates.append(cleaned)
    plain = re.sub(r"`[^`\r\n]+`", " ", text)
    for token in plain.split():
        cleaned = token.lstrip(",;:!?'\"()<>[]").rstrip(".,;:!?'\"()<>[]")
        if cleaned.endswith("SKILL.md"):
            candidates.append(cleaned)
    for ref in candidates:
        candidate = Path(ref.replace("\\", "/"))
        resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
        if resolved == canonical_resolved:
            return True
    return False


def _strip_inline_code(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            ticks = text[i:j]
            end = text.find(ticks, j)
            while end != -1 and ((end > 0 and text[end - 1] == "`") or (end + len(ticks) < n and text[end + len(ticks)] == "`")):
                end = text.find(ticks, end + 1)
            if end != -1:
                out.append("".join("\n" if ch == "\n" else " " for ch in text[i:end + len(ticks)]))
                i = end + len(ticks)
                continue
            out.append(ticks)
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _extract_link_dest(raw_dest):
    from urllib.parse import unquote
    dest = raw_dest.strip()
    if not dest or dest.startswith("#") or re.match(r"[a-z][a-z0-9+.-]*:", dest, re.I):
        return None
    file_part = unquote(dest.partition("#")[0].partition("?")[0])
    return file_part or None


def _local_markdown_links(text):
    links = []
    # Strip fenced code blocks first, preserving blank lines as paragraph boundaries.
    non_fenced = []
    fence_char, fence_len = None, 0
    for line in text.splitlines():
        was_fenced = fence_char is not None
        fence_char, fence_len = _fence_transition(line, fence_char, fence_len)
        if was_fenced or fence_char is not None:
            non_fenced.append("")
        else:
            non_fenced.append(line)

    # Strip inline code spans per paragraph first so neither reference definitions nor inline links match inside code.
    paragraphs = re.split(r"\n[ \t]*\n", "\n".join(non_fenced))
    for para in paragraphs:
        cleaned_lines = _strip_inline_code(para).splitlines()
        body_lines = []
        idx, total = 0, len(cleaned_lines)
        while idx < total:
            line = cleaned_lines[idx]
            ref_def = re.match(r"^ {0,3}\[([^\]]+)\]:[ \t]*(.*)$", line)
            if ref_def:
                rest = ref_def.group(2).strip()
                consumed_next = False
                if not rest and idx + 1 < total and cleaned_lines[idx + 1].strip():
                    rest = cleaned_lines[idx + 1].strip()
                    consumed_next = True
                if rest:
                    if rest.startswith("<") and ">" in rest:
                        raw = rest[1:rest.index(">")]
                    else:
                        raw = rest.split()[0]
                    file_part = _extract_link_dest(raw)
                    if file_part:
                        links.append((raw.strip(), file_part))
                idx += 2 if consumed_next else 1
                continue
            body_lines.append(line)
            idx += 1

        cleaned = "\n".join(body_lines)
        i, n = 0, len(cleaned)
        while i < n:
            pos = cleaned.find("](", i)
            if pos == -1:
                break
            k = pos + 2
            while k < n and cleaned[k] in " \t\r\n":
                k += 1
            if k >= n:
                break
            if cleaned[k] == "<":
                end_angle = cleaned.find(">", k + 1)
                if end_angle == -1:
                    i = k + 1
                    continue
                raw = cleaned[k + 1:end_angle]
                close_paren = cleaned.find(")", end_angle + 1)
                i = close_paren + 1 if close_paren != -1 else end_angle + 1
            else:
                depth = 0
                j = k
                while j < n:
                    ch = cleaned[j]
                    if ch in " \t\r\n":
                        break
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        if depth == 0:
                            break
                        depth -= 1
                    j += 1
                raw = cleaned[k:j]
                i = j + 1
            file_part = _extract_link_dest(raw)
            if file_part:
                links.append((raw.strip(), file_part))
    return links


def _in_git_worktree(root):
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode == 0:
        return proc.stdout.strip() == "true"
    return False


def _git_has_tracked(root, *specs):
    try:
        proc = subprocess.run(
            ["git", "ls-files", "--", *specs],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return bool(proc.stdout.strip())


def _git_ignores(root, rel_path):
    try:
        proc = subprocess.run(
            ["git", "check-ignore", "--quiet", "--no-index", rel_path],
            cwd=root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    return None


def _is_same_location(root, skills_clean, claude_stub):
    canonical_abs = os.path.normpath(os.path.join(str(root), skills_clean, "SKILL.md"))
    stub_abs = os.path.normpath(str(claude_stub))
    if canonical_abs == stub_abs:
        return True
    if claude_stub.is_symlink() or claude_stub.parent.is_symlink():
        return False
    return (root / skills_clean / "SKILL.md").resolve() == claude_stub.resolve()


def _write_agent_bridges(root, skills_root):
    created = []
    skills_clean = profiles.normalize_skills_root(skills_root)
    instructions = root / "AGENTS.md"
    agents_text = profiles.agents_md(skills_clean)
    if not instructions.exists():
        instructions.write_text(agents_text, encoding="utf-8")
        created.append("AGENTS.md")
    else:
        print("Keep existing AGENTS.md instructions. Add this workflow section to it:\n")
        print(agents_text.rstrip())
    claude_file = root / "CLAUDE.md"
    if not claude_file.exists():
        claude_file.write_text(profiles.claude_md(), encoding="utf-8")
        created.append("CLAUDE.md")
    else:
        try:
            existing_claude = claude_file.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError) as exc:
            print(f"Keep existing CLAUDE.md (could not read it: {exc}).")
        else:
            if "@AGENTS.md" not in [line.strip() for line in existing_claude]:
                print('Keep existing CLAUDE.md. Add "@AGENTS.md" to it so Claude Code loads AGENTS.md.')
    canonical = root / skills_clean / "SKILL.md"
    claude_stub = root / ".claude" / "skills" / "chimera" / "SKILL.md"
    if not _is_same_location(root, skills_clean, claude_stub):
        if not claude_stub.exists() and not claude_stub.is_symlink():
            desc = None
            if canonical.is_file():
                try:
                    _, desc = _parse_skill_frontmatter(canonical)
                except (ChimeraError, OSError, UnicodeError, ValueError):
                    desc = None
            claude_stub.parent.mkdir(parents=True, exist_ok=True)
            claude_stub.write_text(profiles.claude_skill_stub(skills_clean, desc), encoding="utf-8")
            created.append(".claude/skills/chimera/SKILL.md")
        else:
            print(f"Keep existing .claude/skills/chimera/SKILL.md. Edit it to point to {skills_clean}/SKILL.md if needed.")
    ignore = root / ".gitignore"
    try:
        lines = ignore.read_text(encoding="utf-8-sig").splitlines() if ignore.exists() else []
    except (OSError, UnicodeError) as exc:
        print(f"Keep existing .gitignore (could not read it: {exc}).")
    else:
        added = [entry for entry in (".chimera/local/", "__pycache__/", ".claude/settings.local.json") if entry not in lines]
        if added:
            ignore.write_text("\n".join(lines + added) + "\n", encoding="utf-8")
    return created


def cmd_doctor(root, today=None):
    errors = []
    warnings = []

    def ok(msg):
        print(f"OK    {msg}")

    def warn(msg):
        warnings.append(msg)
        print(f"WARN  {msg}")

    def err(msg):
        errors.append(msg)
        print(f"ERROR {msg}")

    try:
        project = Project(root, today=today)
    except (ChimeraError, OSError, UnicodeError, ValueError) as exc:
        err(f"policy: {exc}")
        print(f"Doctor: FAILED ({len(errors)} error(s), {len(warnings)} warning(s)).")
        return 1

    policy = project.policy
    skills_clean = profiles.normalize_skills_root(policy.skills_root)
    ok(f"policy: chimera.yml loaded (workflow={policy.workflow}, skills_root={skills_clean})")

    canonical_skill = root / skills_clean / "SKILL.md"
    canonical_resolved = canonical_skill.resolve()
    canonical_desc = None
    if not canonical_skill.is_file():
        err(f"skill: canonical entry missing at {skills_clean}/SKILL.md")
    else:
        try:
            _, canonical_desc = _parse_skill_frontmatter(canonical_skill)
            canonical_text = canonical_skill.read_text(encoding="utf-8-sig")
        except (ChimeraError, OSError, UnicodeError, ValueError) as exc:
            err(f"skill: invalid {skills_clean}/SKILL.md: {exc}")
        else:
            broken_links = [raw for raw, file_part in _local_markdown_links(canonical_text)
                            if not (canonical_skill.parent / file_part).is_file()]
            for link in broken_links:
                err(f"skill: broken link in {skills_clean}/SKILL.md -> {link}")
            if not broken_links:
                ok(f"skill: {skills_clean}/SKILL.md valid")

    rec_errors, rec_warnings = project.issues()
    for w in rec_warnings:
        warn(f"record: {w}")
    for e in rec_errors:
        err(f"record: {e}")
    if not rec_errors and not rec_warnings:
        ok(f"records: {len(project.records)} valid")

    if not policy.checks and not policy.always:
        warn("checks: none configured in chimera.yml; add real checks with covers: and list project-wide checks under always")
    elif not policy.always:
        if policy.workflow == "local":
            warn("checks: always is empty; direct finish reports UNVERIFIED until at least one check is listed under always")
        else:
            warn("checks: always is empty; list project-wide checks under always so every change runs them")
    else:
        ok(f"checks: {len(policy.checks)} configured ({len(policy.always)} in always)")
        if policy.workflow == "local":
            for name in policy.always:
                spec = policy.checks.get(name) or {}
                if "command" in spec and not spec.get("covers"):
                    warn(f"checks: always command check '{name}' has no covers: list; add covers: [...] so local finish counts its file coverage")

    bridge_warns_before = len(warnings)
    agents_file = root / "AGENTS.md"
    if not agents_file.is_file():
        warn("bridges: AGENTS.md missing; run init --bridges to add agent bridge files")
    else:
        try:
            agents_text = agents_file.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            warn(f"bridges: unreadable AGENTS.md: {exc}")
        else:
            if not _references_skill(agents_text, root, canonical_resolved):
                warn(f"bridges: AGENTS.md does not reference {skills_clean}/SKILL.md; edit AGENTS.md to point to the configured skill")
    claude_md = root / "CLAUDE.md"
    if not claude_md.is_file():
        warn("bridges: CLAUDE.md missing; run init --bridges so Claude Code loads AGENTS.md")
    else:
        try:
            claude_lines = [line.strip() for line in claude_md.read_text(encoding="utf-8-sig").splitlines()]
        except (OSError, UnicodeError) as exc:
            warn(f"bridges: unreadable CLAUDE.md: {exc}")
        else:
            if "@AGENTS.md" not in claude_lines:
                warn('bridges: CLAUDE.md does not include "@AGENTS.md"; edit CLAUDE.md to add "@AGENTS.md" so Claude Code loads AGENTS.md')
    claude_stub = root / ".claude" / "skills" / "chimera" / "SKILL.md"
    claude_skill_dir = root / ".claude" / "skills" / "chimera"
    if claude_stub.is_symlink() or claude_skill_dir.is_symlink():
        warn("bridges: .claude/skills/chimera/SKILL.md is a symlink; remove the symlink and run init --bridges for a portable stub")
    elif not _is_same_location(root, skills_clean, claude_stub):
        if not claude_stub.exists():
            warn("bridges: .claude/skills/chimera/SKILL.md missing; run init --bridges so Claude Code discovers the skill")
        elif not claude_stub.is_file():
            warn("bridges: .claude/skills/chimera/SKILL.md is not a regular file; replace it using init --bridges")
        else:
            try:
                stub_text = claude_stub.read_text(encoding="utf-8-sig")
                _, stub_desc = _parse_skill_frontmatter(claude_stub)
            except (ChimeraError, OSError, UnicodeError, ValueError) as exc:
                warn(f"bridges: invalid .claude/skills/chimera/SKILL.md: {exc}")
            else:
                if not _references_skill(stub_text, root, canonical_resolved):
                    warn(f"bridges: .claude/skills/chimera/SKILL.md does not point to {skills_clean}/SKILL.md; edit it to point to the configured skill")
                if canonical_desc and stub_desc != canonical_desc:
                    warn("bridges: .claude/skills/chimera/SKILL.md description differs from canonical SKILL.md; edit it to match")
    if len(warnings) == bridge_warns_before:
        ok("bridges: AGENTS.md, CLAUDE.md, and Claude skill bridge are in sync")

    if claude_md.exists() or (root / ".claude").exists():
        missing_ex = []
        if not matches("CLAUDE.md", policy.artifacts_exclude):
            missing_ex.append("CLAUDE.md")
        if not matches(".claude/skills/chimera/SKILL.md", policy.artifacts_exclude):
            missing_ex.append('".claude/**"')
        if missing_ex:
            warn(f"policy: add {', '.join(missing_ex)} to artifacts.exclude in chimera.yml")
    if policy.workflow == "github":
        unprotected = [p for p in ("AGENTS.md", "CLAUDE.md", ".claude/skills/chimera/SKILL.md")
                       if (root / p).exists() and not policy.classify(p)]
        if unprotected:
            warn(f"policy: protect {', '.join(unprotected)} under authority.architecture.paths in chimera.yml")

    ignore = root / ".gitignore"
    probes = (
        (".chimera/local/", ".chimera/local/probe", (".chimera/local",)),
        ("__pycache__/", "__pycache__/probe.pyc", ("__pycache__", ":(glob)**/__pycache__/**")),
        (".claude/settings.local.json", ".claude/settings.local.json", (".claude/settings.local.json",)),
    )
    in_git = _in_git_worktree(root)
    used_git = False
    if in_git is True:
        if ignore.is_file():
            try:
                ignore.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as exc:
                warn(f"gitignore: unreadable .gitignore: {exc}")
        git_checks = [(label, _git_ignores(root, probe), _git_has_tracked(root, *track_specs))
                      for label, probe, track_specs in probes]
        if all(res is not None for _, res, _ in git_checks):
            used_git = True
            missing_git = [label for label, res, _ in git_checks if not res]
            tracked = [label for label, _, is_tr in git_checks if is_tr is True]
            if missing_git:
                warn(f"gitignore: Git does not ignore {', '.join(missing_git)}; update .gitignore")
            if tracked:
                warn(f"gitignore: {', '.join(tracked)} is tracked by Git; remove it from the index and ignore it")
            if not missing_git and not tracked:
                ok("gitignore: Git ignores local state, cache, and Claude local settings")
    if not used_git:
        if ignore.is_file():
            try:
                raw_lines = [line.strip() for line in ignore.read_text(encoding="utf-8-sig").splitlines() if line.strip() and not line.strip().startswith("#")]
            except (OSError, UnicodeError) as exc:
                warn(f"gitignore: unreadable .gitignore: {exc}")
            else:
                ig_norm = {line.lstrip("/") for line in raw_lines if not line.startswith("!")}
                negated = {line[1:].lstrip("/") for line in raw_lines if line.startswith("!")}
                missing_ig = []
                if not (ig_norm & {".chimera/local/", ".chimera/local", ".chimera/", ".chimera"}) or (negated & {".chimera/local/", ".chimera/local", ".chimera/", ".chimera"}):
                    missing_ig.append(".chimera/local/")
                if not (ig_norm & {"__pycache__/", "__pycache__"}) or (negated & {"__pycache__/", "__pycache__"}):
                    missing_ig.append("__pycache__/")
                if not (ig_norm & {".claude/settings.local.json", ".claude/", ".claude"}) or (negated & {".claude/settings.local.json", ".claude/", ".claude"}):
                    missing_ig.append(".claude/settings.local.json")
                if missing_ig:
                    warn(f"gitignore: add {', '.join(missing_ig)} to .gitignore (or run init --bridges)")
                else:
                    ok("gitignore: recommended entries present in .gitignore (not a Git repo)")
        else:
            warn("gitignore: .gitignore missing; add .chimera/local/, __pycache__/, and .claude/settings.local.json (or run init --bridges)")

    if errors:
        print(f"Doctor: FAILED ({len(errors)} error(s), {len(warnings)} warning(s)).")
        return 1
    print(f"Doctor: OK ({len(warnings)} warning(s)).")
    return 0


def cmd_init(root, args):
    target = root / "chimera.yml"
    if args.upgrade:
        if not target.is_file():
            raise ChimeraError("chimera.yml not found; run init --kind <kind> for a new project")
        policy = Policy(load_yaml(target.read_text(encoding="utf-8"), "chimera.yml"))
        skills_root = args.skills_root if args.skills_root is not None else policy.skills_root
        updated = _bootstrap_runtime(root, skills_root, upgrade=True)
        bridges = _write_agent_bridges(root, skills_root)
        # Keep Claude skill stub description in sync with the upgraded canonical SKILL.md.
        skills_clean = profiles.normalize_skills_root(skills_root)
        canonical = root / skills_clean / "SKILL.md"
        claude_stub = root / ".claude" / "skills" / "chimera" / "SKILL.md"
        if canonical.is_file() and claude_stub.is_file() and not claude_stub.is_symlink() and not _is_same_location(root, skills_clean, claude_stub):
            _, canonical_desc = _parse_skill_frontmatter(canonical)
            expected_stub = profiles.claude_skill_stub(skills_clean, description=canonical_desc)
            if claude_stub.read_text(encoding="utf-8") != expected_stub:
                claude_stub.write_text(expected_stub, encoding="utf-8")
                updated.append(".claude/skills/chimera/SKILL.md")
        all_changes = updated + bridges
        if not all_changes:
            print(f"Chimera {VERSION} is already up to date in this directory (chimera.yml, PROJECT.md, tasks/, and knowledge/ preserved).")
            return 0
        print(f"Upgraded Chimera runtime to {VERSION} without modifying chimera.yml, PROJECT.md, tasks/, or knowledge/: {', '.join(all_changes)}.")
        print("Run `python3 tools/chimera.py doctor` to confirm health.")
        return 0
    if args.bridges:
        if not target.is_file():
            raise ChimeraError("chimera.yml not found; run init --kind <kind> for a new project")
        policy = Policy(load_yaml(target.read_text(encoding="utf-8"), "chimera.yml"))
        skills_root = args.skills_root if args.skills_root is not None else policy.skills_root
        created = _write_agent_bridges(root, skills_root)
        summary = ", ".join(created) if created else "none (existing files kept)"
        print(f"Updated agent bridges without modifying chimera.yml: {summary}.")
        print('Check that chimera.yml excludes CLAUDE.md and ".claude/**" under artifacts.exclude, and protects '
              'AGENTS.md, CLAUDE.md, and ".claude/skills/**" under authority.architecture.paths.')
        return 0
    if not args.kind:
        raise ChimeraError("init requires --kind <kind> (or --bridges / --upgrade for an existing project)")
    skills_root = args.skills_root if args.skills_root is not None else ".agents/skills/chimera"
    if target.exists() and not args.force:
        raise ChimeraError("chimera.yml already exists; use --bridges or --upgrade for existing projects, or --force to replace chimera.yml")
    if args.solo and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*(\[bot\])?", args.solo):
        raise ChimeraError("--solo needs your platform login, for example --solo your-login")
    if args.workflow == "local" and args.solo:
        raise ChimeraError("--solo configures GitHub identities. Omit it for local mode.")
    workflow = args.workflow or ("github" if args.solo else "local")
    text = profiles.render(args.kind, args.solo, skills_root, workflow, root=root)
    Policy(load_yaml(text, "generated chimera.yml"))  # refuse to write a policy the engine would reject
    root.mkdir(parents=True, exist_ok=True)
    created = []
    engine_pkg, _, _ = _find_bundled_sources()
    running_outside = root.resolve() not in engine_pkg.resolve().parents
    if not args.no_bootstrap and (args.bootstrap or running_outside):
        created.extend(_bootstrap_runtime(root, skills_root))
    target.write_text(text, encoding="utf-8")
    created.append("chimera.yml")
    if not (root / "PROJECT.md").exists():
        (root / "PROJECT.md").write_text(profiles.project_md(args.kind, args.title or root.name, skills_root), encoding="utf-8")
        created.append("PROJECT.md")
    created.extend(_write_agent_bridges(root, skills_root))
    for d in ("knowledge", "tasks"):
        (root / d).mkdir(exist_ok=True)
        if not any((root / d).iterdir()):
            (root / d / ".gitkeep").write_text("", encoding="utf-8")
    shape = f"solo ({args.solo} holds every human role)" if args.solo else "team (fill in principals)"
    print(f"Initialized a {args.kind} project, {shape if workflow == 'github' else 'local'}: {', '.join(created)}, knowledge/, tasks/.")
    if workflow == "local":
        print("Local workflow: configure project checks in chimera.yml and run finish after changes.")
    else:
        print("Configure the GitHub gate and branch rules as described in README.md.")
    return 0


def _task_owns(task):
    raw = task.meta.get("owns")
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(is_text(p) for p in raw):
        raise ChimeraError(f"{task.id}: owns must be a list of path patterns")
    return [p.strip() for p in raw]


def _normalize_repo_file(root, raw_path):
    text = str(raw_path).replace("\\", "/").strip()
    if not text:
        raise ChimeraError("empty file path")
    p = Path(text)
    resolved = p.resolve() if p.is_absolute() else (root / p).resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        raise ChimeraError(f"path escapes project root: {raw_path}")


def cmd_ready(project, args):
    from .gate import readiness
    local = project.policy.workflow == "local"
    if args.id and not args.all:
        problems = readiness(project, project, project.task(args.id), project.policy, local=local)
        for p in problems:
            print(f"NOT READY {p}")
        if not problems:
            print(f"READY {args.id} (locally; dependencies are re-checked against the protected branch by the gate)")
        return 1 if problems else 0

    warn_broken(project)
    tasks = sorted((r for r in project.records.values() if r.type == "task" and r.status not in FINISHED),
                   key=lambda r: r.id)
    if not tasks:
        print("No open tasks.")
        return 0

    active, ready_tasks, blocked = [], [], []
    for t in tasks:
        if t.status in {"active", "verified"}:
            active.append(t)
            continue
        problems = readiness(project, project, t, project.policy, local=local)
        if problems:
            blocked.append((t, problems))
        else:
            ready_tasks.append(t)

    wave = []
    waiting = []
    held = [(t, _task_owns(t)) for t in active]
    for t in ready_tasks:
        owns = _task_owns(t)
        conflict_msg = None
        for other, other_owns in held:
            if owns and other_owns:
                hits = patterns_overlap(owns, other_owns)
                if hits:
                    pair = ", ".join(f"{a} <-> {b}" for a, b in hits[:3])
                    conflict_msg = f"overlaps owns with {other.id} ({pair})"
                    break
            else:
                missing = t.id if not owns else other.id
                conflict_msg = f"cannot auto-parallelize with {other.id} ({missing} has no owns: declared)"
                break
        if conflict_msg:
            waiting.append((t, conflict_msg))
        else:
            wave.append(t)
            held.append((t, owns))

    if active:
        print("ACTIVE:")
        for t in active:
            owns = _task_owns(t)
            scope = ", ".join(owns) if owns else "no owns: declared"
            print(f"  - {t.id} [{t.status}] {t.meta.get('title')} (owns: {scope})")
    if wave:
        print("PARALLEL WAVE (safe to dispatch together):")
        for t in wave:
            owns = _task_owns(t)
            scope = ", ".join(owns) if owns else "no owns: declared (single Engineer only)"
            print(f"  - {t.id} [{t.status}] {t.meta.get('title')} (owns: {scope})")
    if waiting:
        print("WAIT (overlapping or undeclared owns):")
        for t, msg in waiting:
            print(f"  - {t.id} {t.meta.get('title')} — {msg}")
    if blocked:
        print("BLOCKED:")
        for t, probs in blocked:
            print(f"  - {t.id} {t.meta.get('title')} — {probs[0]}")
    return 0 if (active or wave) else 1


def cmd_brief(project, args):
    warn_broken(project)
    task = project.task(args.id)
    role = args.role
    owns = _task_owns(task)
    ctx_text, code = render(project, task.id, args.max_chars)

    support_tier = (
        "Explicitly select the current-generation model one capability tier below Coordinator from the same provider "
        "and connection at medium reasoning effort (check active catalog and known tier order; fallback to Coordinator's "
        "exact model at medium effort, or Coordinator's effort if medium is unsupported). Never silently switch providers."
    )
    worktree_note = None
    if role == "engineer":
        model_tier = "Same model and reasoning effort as Coordinator (always match the main model unless the user asks otherwise)."
        writable = (", ".join(owns) if owns else "UNDECLARED — Coordinator must set owns: on the task before parallel dispatch.")
        write_rules = "Edit only files inside owns:. Never edit tasks/**, knowledge/**, or chimera.yml. Work in an isolated Git worktree when in Git and commit locally before handback."
        report = "Return changed files, checks executed with results, commit hash/worktree path (in Git), and any blockers or assumptions."
        if is_git(project.root):
            c = closure(project, task.id)
            rec_paths = [task.path] + [project.get(i).path for i in c.full if i in project.records]
            try:
                dirty_recs = git(project.root, "status", "--porcelain=v1", "--untracked-files=all", "--", *rec_paths).strip()
            except ChimeraError:
                dirty_recs = ""
            if dirty_recs:
                worktree_note = (
                    "Task or contract records have uncommitted changes in the main repo and will not appear on disk in a "
                    "fresh Git worktree. Rely on the self-contained brief below, or commit records before creating worktrees."
                )
    elif role == "scout":
        model_tier = support_tier
        writable = "READ-ONLY (no repository file edits)."
        write_rules = "Do not edit files, create tasks, or run acceptance merges. Answer the bounded question from direct evidence."
        report = "Return a compact reading map: exact files, symbols, callers, contracts, tests, constraints, and unresolved gaps."
    elif role == "maintainer":
        model_tier = support_tier
        writable = "knowledge/** and PROJECT.md only."
        write_rules = (
            "Never edit source code, tests, tasks/**, or chimera.yml. Settle governing records (FEAT, RULE, DEC, POL, "
            "and criterion sources) before start and keep them frozen; reconcile affected ARCH/OPS records during the task "
            "before finish (update the record or list it under reconciled:)."
        )
        report = "Return updated knowledge/PROJECT.md paths, summary of recorded truth, and any semantic conflicts for Coordinator."
    else:  # verifier
        model_tier = support_tier + " Use a fresh independent context."
        writable = "READ-ONLY on repository files (temporary test/QA outputs outside the repo or under .chimera/local/ only)."
        write_rules = "Never edit source code, tests, knowledge/**, or tasks/**. Test against frozen inputs using real behavior, not mocks of the target."
        report = (
            "Return PASS or FAIL per acceptance criterion, exact commands/trials executed, observed results, and evidence limits. "
            f'Record manual criterion outcomes in the main repo with: python3 tools/chimera.py observe {task.id} <AC-ID> pass|fail "<what was observed>" --by verifier'
        )

    role_label = role.capitalize()
    lines = [
        f"# Subagent Brief — {role_label} ({task.id})",
        f"Subagent name: {role_label} {task.id}",
        f"Task: {task.id} — {task.meta.get('title')}",
        f"Mode: {task.meta.get('mode', 'standard')} · Status: {task.status}",
        f"Model profile: {model_tier}",
        f"Writable scope: {writable}",
        f"Boundary rules: {write_rules}",
        "Resource boundary: Use an isolated temporary directory, ephemeral server port, and private browser profile so parallel agents never collide.",
    ]
    if worktree_note:
        lines.append(f"Worktree note: {worktree_note}")
    out_of_scope = task.meta.get("out_of_scope") or []
    if out_of_scope:
        lines.append("Out of scope: " + "; ".join(str(x) for x in out_of_scope))
    lines.append(f"Report format: {report}")
    lines.append("")
    lines.append(ctx_text.rstrip())
    print("\n".join(lines))
    return code


def cmd_check_scope(project, args):
    task = project.task(args.id)
    owns = _task_owns(task)
    if not owns:
        raise ChimeraError(f"{task.id} has no owns: patterns; declare owns: before checking scope")
    if args.files:
        changed = sorted({_normalize_repo_file(project.root, f) for f in args.files})
    elif is_git(project.root):
        base = args.base or "HEAD"
        tracked = git(project.root, "diff", "--name-only", "--no-renames", "-z", base)
        untracked = git(project.root, "ls-files", "--others", "--exclude-standard", "-z")
        changed = sorted({f for f in (tracked + untracked).split("\0") if f})
    else:
        raise ChimeraError("outside Git, pass --files PATH ... to check scope")

    bad = [f for f in changed if not matches_owns(f, owns)]
    if bad:
        for f in bad:
            print(f"OUT OF SCOPE {f}")
        print(f"Scope check FAILED for {task.id}: {len(bad)} of {len(changed)} file(s) outside owns ({', '.join(owns)}).")
        return 1
    print(f"SCOPE OK for {task.id}: {len(changed)} file(s) inside owns ({', '.join(owns)}).")
    return 0


def _git_dir_path(root):
    raw = git(root, "rev-parse", "--git-dir").strip()
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (root / p).resolve()


def _git_common_dir(root):
    raw = git(root, "rev-parse", "--git-common-dir").strip()
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (root / p).resolve()


def cmd_integrate(project, args):
    task = project.task(args.task)
    owns = _task_owns(task)
    if not owns:
        raise ChimeraError(f"{task.id} has no owns: patterns; declare owns: before integrating")

    root = project.root.resolve()
    if is_git(root):
        gdir = _git_dir_path(root)
        for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer", "index.lock"):
            if (gdir / marker).exists():
                raise ChimeraError(f"unfinished Git operation in {root} ({marker}); finish or abort it before integrating")
        src_candidate = Path(args.source)
        if src_candidate.is_dir():
            src_dir = src_candidate.resolve()
            if not is_git(src_dir):
                raise ChimeraError(f"source directory is not a Git worktree: {src_dir}")
            if _git_common_dir(src_dir) != _git_common_dir(root):
                raise ChimeraError(f"source worktree does not belong to this Git repository: {src_dir}")
            dirty = git(src_dir, "status", "--porcelain=v1", "--untracked-files=normal")
            if dirty.strip():
                raise ChimeraError(f"worktree {src_dir} has uncommitted changes; commit inside the worktree before integrating")
            commit = git(src_dir, "rev-parse", "HEAD").strip()
        else:
            commit = git(root, "rev-parse", "--verify", f"{args.source}^{{commit}}").strip()

        merge_base = git(root, "merge-base", "HEAD", commit).strip()
        raw_changed = git(root, "diff", "--name-only", "--no-renames", "-z", merge_base, commit)
        changed = sorted(f for f in raw_changed.split("\0") if f)
        if not changed:
            print(f"No file changes to integrate from {args.source} for {task.id}.")
            return 0
        bad = [f for f in changed if not matches_owns(f, owns)]
        if bad:
            for f in bad:
                print(f"OUT OF SCOPE {f}")
            print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}). Working tree unchanged.")
            return 1
        if args.no_merge:
            print(f"SCOPE OK for {task.id}: {len(changed)} file(s) inside owns (dry run; not merged).")
            return 0
        merge_cmd = ["git", "merge", "--no-ff", "--no-edit", commit] if args.commit else ["git", "merge", "--squash", commit]
        proc = subprocess.run(merge_cmd, cwd=root, capture_output=True, text=True)
        if proc.returncode != 0:
            if proc.stdout.strip():
                print(proc.stdout.strip())
            if proc.stderr.strip():
                print(proc.stderr.strip(), file=sys.stderr)
            print(f"Integrate STOPPED for {task.id}: Git merge reported conflicts or dirty overlapping files. Resolve manually; never auto-pick sides.", file=sys.stderr)
            return 1
        mode_note = "merged and committed" if args.commit else "squashed into working tree"
        print(f"INTEGRATED {task.id} ({len(changed)} file(s) {mode_note}): {', '.join(changed[:10])}"
              + (f" (+{len(changed) - 10} more)" if len(changed) > 10 else ""))
        return 0

    # Git-optional fallback: integrate from a separate staging directory into project root.
    src_dir = Path(args.source).resolve()
    if not src_dir.is_dir():
        raise ChimeraError("outside Git, integrate requires a source directory path (or use check-scope --files ...)")
    if src_dir == root:
        raise ChimeraError("source directory is the project root itself; use check-scope --files ... instead")
    rel_files = []
    for dirpath, dirnames, filenames in os.walk(src_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE_DIRS)
        for fname in sorted(filenames):
            if fname == ".DS_Store":
                continue
            full = Path(dirpath) / fname
            if full.is_symlink():
                raise ChimeraError(f"symlinks are not supported: {full}")
            rel_files.append(full.relative_to(src_dir).as_posix())
    if not rel_files:
        print(f"No files found in {src_dir} for {task.id}.")
        return 0
    bad = [f for f in rel_files if not matches_owns(f, owns)]
    if bad:
        for f in bad:
            print(f"OUT OF SCOPE {f}")
        print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}).")
        return 1
    if args.no_merge:
        print(f"SCOPE OK for {task.id}: {len(rel_files)} file(s) inside owns (dry run; not copied).")
        return 0
    for rel in rel_files:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_dir / rel, dst)
    print(f"INTEGRATED {task.id} ({len(rel_files)} file(s) copied in non-Git mode): {', '.join(rel_files[:10])}"
          + (f" (+{len(rel_files) - 10} more)" if len(rel_files) > 10 else ""))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="chimera", description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--as-of", help="evaluate effective dates on YYYY-MM-DD (read commands)")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("list", "search"):
        s = sub.add_parser(name, help="current records" if name == "list" else "full-text search")
        if name == "search":
            s.add_argument("query")
        s.add_argument("--type", choices=sorted(TYPES))
        s.add_argument("--status")
        s.add_argument("--all", action="store_true", help="include finished, superseded and inactive records")
        s.add_argument("--limit", type=int, default=20)
        s.add_argument("--offset", type=int, default=0)
    s = sub.add_parser("show", help="one record, or one section of it")
    s.add_argument("id")
    s.add_argument("--section")
    s = sub.add_parser("context", help="everything a task needs, by relationship type")
    s.add_argument("id")
    s.add_argument("--max-chars", type=int)
    for name, text in (("history", "decision lineage"),
                       ("check", "run the task's checks locally (Git-based provisional preview)"),
                       ("status", "task state and whether the last local run is still fresh"),
                       ("claim", "claim a ready task under your identity and start it")):
        s = sub.add_parser(name, help=text)
        s.add_argument("id")
    s = sub.add_parser("ready", help="check readiness for one task or list parallel waves (--all)")
    s.add_argument("id", nargs="?")
    s.add_argument("--all", action="store_true", help="list active, parallel-ready, overlapping, and blocked tasks")
    s = sub.add_parser("brief", help="generate a self-contained subagent brief for a task")
    s.add_argument("id")
    s.add_argument("--role", choices=("scout", "engineer", "maintainer", "verifier"), required=True)
    s.add_argument("--max-chars", type=int)
    s = sub.add_parser("check-scope", help="verify changed files stay within a task's owns: patterns")
    s.add_argument("id")
    s.add_argument("--files", nargs="+", help="explicit file paths to check against owns:")
    s.add_argument("--base", help="Git ref to diff against (default: HEAD)")
    s = sub.add_parser("integrate", help="verify scope and integrate a worktree, branch, or staging folder")
    s.add_argument("source", help="Git worktree path, branch/commit ref, or non-Git staging directory")
    s.add_argument("--task", required=True, help="task ID whose owns: patterns govern this integration")
    s.add_argument("--no-merge", action="store_true", help="check scope only without merging or copying")
    s.add_argument("--commit", action="store_true", help="create a Git merge commit instead of squashing into working tree")
    s = sub.add_parser("impact", help="records that may be affected by a record or a file")
    s.add_argument("id", nargs="?")
    s.add_argument("--path")
    sub.add_parser("validate", help="structure of all records (drafts only warn)")
    sub.add_parser("doctor", help="check project setup, policy, skill bridges, and record health")
    s = sub.add_parser("new", help="create a record with the next sequential ID (PREFIX-NNN)")
    s.add_argument("type", choices=sorted(TYPES))
    s.add_argument("title")
    s = sub.add_parser("move", help="change a task's status locally")
    s.add_argument("id")
    s.add_argument("state")
    s = sub.add_parser("start", help="save local requirements before work")
    s.add_argument("id")
    s.add_argument("--restart", action="store_true", help="archive the saved baseline and save a fresh one")
    s.add_argument("--reason", help="required with --restart: explain why the baseline changed")
    s = sub.add_parser("finish", help="verify working files (omit ID for direct project checks only)")
    s.add_argument("id", nargs="?")
    s = sub.add_parser("observe", help="record an actual observation for a manual criterion")
    s.add_argument("id")
    s.add_argument("criterion")
    s.add_argument("result", choices=("pass", "fail"))
    s.add_argument("note", help="what was observed on this revision")
    s.add_argument("--by", help="who performed the trial or supplied the result")
    s = sub.add_parser("gate", help="the acceptance gate (authoritative only in protected CI)")
    s.add_argument("--platform", choices=("local", "github"), default="local")
    s.add_argument("--base")
    s.add_argument("--report")
    s.add_argument("--no-checks", action="store_true", help="authority and lifecycle only; skip running checks")
    s.add_argument("--checks-only", action="store_true", help="run trusted policy and task checks only (no token/approval check)")
    s = sub.add_parser("due", help="reviews, outcome measurements and waivers coming due")
    s.add_argument("--days", type=int, default=14)
    sub.add_parser("codeowners", help="print a CODEOWNERS file derived from authority classes")
    s = sub.add_parser("init", help="write a starter chimera.yml and PROJECT.md for a kind of project")
    s.add_argument("--kind", choices=sorted(profiles.KINDS))
    s.add_argument("--bridges", action="store_true", help="add missing agent bridge files without modifying chimera.yml")
    s.add_argument("--upgrade", action="store_true", help="upgrade tools/chimera.py, engine, and skill files while preserving chimera.yml and project records")
    s.add_argument("--workflow", choices=("local", "github"), help="default: local (--solo implies github)")
    s.add_argument("--solo", metavar="LOGIN", help="you work alone with agents; LOGIN is your platform login")
    s.add_argument("--title")
    s.add_argument("--skills-root", default=None)
    s.add_argument("--bootstrap", action="store_true", help="copy tools/chimera.py, engine/chimera_engine/, and skills into the project")
    s.add_argument("--no-bootstrap", action="store_true", help="do not copy runtime files when initializing from an external install")
    s.add_argument("--force", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        today = as_date(args.as_of) if args.as_of else None
        root = args.root.resolve()
        if args.command == "init":
            return cmd_init(root, args)
        if args.command == "doctor":
            return cmd_doctor(root, today=today)
        if args.command == "gate":
            if args.no_checks and args.checks_only:
                raise ChimeraError("use at most one of --no-checks and --checks-only")
            platform = get_platform(args.platform, root, args.base)
            result = run_gate(root, platform, args.base, today, run_checks=not args.no_checks, checks_only=args.checks_only)
            print(result.render())
            if args.report:
                Path(args.report).write_text(json.dumps(result.as_dict(), indent=2, default=str), encoding="utf-8")
            return 0 if result.passed else 1
        project = Project(root, today=today)
        if args.command in {"start", "finish", "observe"}:
            from . import local_work
            if project.policy.workflow != "local":
                raise ChimeraError("this project selects the GitHub workflow in chimera.yml (add workflow: local to opt in to local mode)")
            if args.command == "start":
                return local_work.start(project, args.id, restart=args.restart, reason=args.reason)
            if args.command == "observe":
                return local_work.observe(project, args.id, args.criterion, args.result, args.note, by=args.by)
            return local_work.finish(project, args.id)
        if args.command in {"list", "search"}:
            if not 1 <= args.limit <= 200 or args.offset < 0:
                raise ChimeraError("--limit must be 1..200 and --offset nonnegative")
            cmd_list(project, args)
        elif args.command == "show":
            warn_broken(project)
            r = project.get(args.id)
            text = r.section(args.section) if args.section else r.raw.rstrip()
            if text is None:
                raise ChimeraError(f"section not found: {args.section}")
            print(text)
        elif args.command == "context":
            warn_broken(project)
            text, code = render(project, project.task(args.id).id, args.max_chars)
            print(text, end="")
            return code
        elif args.command == "history":
            cmd_history(project, args)
        elif args.command == "impact":
            cmd_impact(project, args)
        elif args.command == "validate":
            errors, warnings = project.issues()
            for w in warnings:
                print(f"WARN  {w}")
            for e in errors:
                print(f"ERROR {e}")
            print(f"{len(project.records)} records; {len(errors)} errors; {len(warnings)} warnings.")
            return 1 if errors else 0
        elif args.command == "ready":
            return cmd_ready(project, args)
        elif args.command == "brief":
            return cmd_brief(project, args)
        elif args.command == "check-scope":
            return cmd_check_scope(project, args)
        elif args.command == "integrate":
            return cmd_integrate(project, args)
        elif args.command == "new":
            cmd_new(project, args)
        elif args.command == "check":
            return cmd_check(project, args)
        elif args.command == "status":
            return cmd_status(project, args)
        elif args.command == "claim":
            return cmd_move(project, args, claim=True)
        elif args.command == "move":
            return cmd_move(project, args)
        elif args.command == "due":
            return cmd_due(project, args)
        elif args.command == "codeowners":
            return cmd_codeowners(project, args)
        return 0
    except (ChimeraError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
