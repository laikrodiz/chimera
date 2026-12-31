"""Command line for Chimera. Run `python3 .chimera/chimera.py --help` (the Chimera source checkout: tools/chimera.py)."""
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
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

from . import VERSION
from .adapters import get_platform
from .context import closure, render
from .fingerprint import compute, environment, environment_difference, explain
from . import profiles
from .routes import ROUTES
from .policy import Policy, _fence_transition
from .records import (
    CHAIN, FINISHED, LINEAGE, LINKS, RECORD_FOLDERS, TYPES, Project, ChimeraError, record_folder,
    as_date, git, is_git, is_text, load_yaml, matches,
    ownership_conflict, path_matching_rules, patterns_overlap, reuse_git_mode, set_field, task_owns as _task_owns,
)

PREFIX = {
    "task": "TASK", "feature": "FEAT", "rule": "RULE", "decision": "DEC",
    "component": "ARCH", "process": "OPS", "policy": "POL",
    "objective": "OBJ", "capability": "CAP",
}


def warn_broken(project):
    for path, msg in sorted(project.broken.items()):
        print(f"WARN skipped {path}: {msg}", file=sys.stderr)


def new_id(kind, existing=(), root=None, folder=None):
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
        scan = Path(root) / (folder or RECORD_FOLDERS[kind])
        if scan.is_dir():
            for path in scan.glob("*.md"):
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
    cli_src = None
    # .chimera/chimera.py (project) or a flat install first; tools/chimera.py (source repo, older installs) next.
    for candidate in (engine_pkg.parent / "chimera.py", engine_pkg.parents[1] / "tools" / "chimera.py"):
        if candidate.is_file():
            cli_src = candidate
            break
    skill_src = None
    for candidate in (engine_pkg.parent, engine_pkg.parents[1] / ".agents" / "skills" / "chimera", engine_pkg.parents[2]):
        if (candidate / "SKILL.md").is_file() and (candidate / "references").is_dir():
            skill_src = candidate
            break
    return engine_pkg, cli_src, skill_src


def _bootstrap_runtime(root, skills_root, *, upgrade=False, preview=False):
    from . import install
    sources = _find_bundled_sources()
    old = root / "engine/chimera_engine"
    moved = []
    if old.exists() and not (root / ".chimera/chimera_engine").exists():
        if old.resolve() == sources[0].resolve():
            return []
        if upgrade:
            if preview:
                return ["legacy runtime migration"]
            moved = _migrate_legacy_layout(root, sources[0])
            if not moved:
                print("Run `python3 tools/chimera.py doctor` to confirm health.")
                return []
    result = install.install(root, sources, skills_root, upgrade=upgrade, preview=preview)
    return moved or result


FORWARDER_MARK = "chimera-forwarder"
FORWARDER = f"""#!/usr/bin/env python3
# {FORWARDER_MARK}: Chimera 1.4 moved its runtime to .chimera/. This file forwards old commands; delete it any time.
import runpy, sys
from pathlib import Path
target = Path(__file__).resolve().parents[1] / ".chimera" / "chimera.py"
sys.argv[0] = str(target)
runpy.run_path(str(target), run_name="__main__")
"""


def _active_tasks(root):
    """Started tasks whose latest start has no later VERIFIED finish (cancelled/accepted records excluded)."""
    work = Path(root) / ".chimera" / "local" / "work"
    if not work.is_dir():
        return []
    closed, known = set(), None
    try:
        from .records import Project
        tasks = [r for r in Project(Path(root)).records.values() if r.type == "task"]
        closed = {r.id for r in tasks if r.status in {"cancelled", "accepted"}}
        known = {r.id for r in tasks}
    except Exception:
        pass
    active = []
    for start in sorted(work.glob("*/start.json")):
        task_id = start.parent.name
        if task_id in closed or (known is not None and task_id not in known):
            continue  # finished/cancelled, or the record no longer exists
        fin = start.parent / "finish.json"
        try:
            result = json.loads(fin.read_text(encoding="utf-8")).get("result") if fin.is_file() else None
            fresh = fin.is_file() and fin.stat().st_mtime >= start.stat().st_mtime
        except (OSError, ValueError, AttributeError):
            result, fresh = None, False
        if not (result == "verified" and fresh):
            active.append(task_id)
    return active


def _migrate_legacy_layout(root, engine_pkg):
    """Move engine/chimera_engine and tools/chimera.py into .chimera/ (1.4.0). Never in the source checkout."""
    root = Path(root)
    legacy_eng = root / "engine" / "chimera_engine"
    legacy_cli = root / "tools" / "chimera.py"
    if not legacy_eng.is_dir() or legacy_eng.is_symlink() or legacy_eng.resolve() == engine_pkg.resolve():
        return []
    rerun = "rerun `init --upgrade` from a newer Chimera copy (python3 /path/to/chimera/tools/chimera.py --root . init --upgrade)"
    active = _active_tasks(root)
    if active:
        print(f"Layout migration to .chimera/ postponed: started tasks without a VERIFIED finish ({', '.join(active)}). "
              f"Their saved baselines name the old paths. Until then keep using `python3 tools/chimera.py`. "
              f"Finish or cancel them, then {rerun}.")
        return []
    if legacy_cli.is_symlink():
        print(f"Layout migration to .chimera/ skipped: tools/chimera.py is a symlink. Replace it with a regular file, then {rerun}.")
        return []
    dst = root / ".chimera" / "chimera_engine"
    cli_dst = root / ".chimera" / "chimera.py"
    if dst.exists():
        raise ChimeraError(f"both {legacy_eng} and {dst} exist; remove one before upgrading")
    notes = _unignore_runtime(root)
    if _in_git_worktree(root) and _git_ignores(root, ".chimera/chimera_engine/__init__.py"):
        for note in notes:
            print(note)
        print("Layout migration to .chimera/ postponed: Git would ignore .chimera/chimera_engine/ (check .gitignore, "
              f".git/info/exclude, and your global excludes with `git check-ignore -v .chimera/chimera_engine/__init__.py`). "
              f"Ignore only .chimera/local/, then {rerun}.")
        return []
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(legacy_eng, dst)
    moved = ["engine/chimera_engine/ -> .chimera/chimera_engine/"]
    if legacy_cli.is_file():
        try:
            os.replace(legacy_cli, cli_dst)
            legacy_cli.write_text(FORWARDER, encoding="utf-8")
        except OSError:
            if cli_dst.is_file() and not legacy_cli.exists():
                os.replace(cli_dst, legacy_cli)
            os.replace(dst, legacy_eng)
            raise
        moved.append("tools/chimera.py -> .chimera/chimera.py (tools/chimera.py now forwards)")
    engine_dir = root / "engine"
    leftovers = [p for p in engine_dir.iterdir() if p.name not in {"__pycache__", ".DS_Store"}] if engine_dir.is_dir() else []
    if engine_dir.is_dir() and not leftovers:
        shutil.rmtree(engine_dir, ignore_errors=True)
    for note in notes:
        print(note)
    if _in_git_worktree(root):
        print("Commit the moved runtime (.chimera/, engine/, tools/chimera.py) so clones and worktrees get the new layout.")
    return moved


def _unignore_runtime(root):
    """Before moving the checker into .chimera/, make sure .gitignore ignores only .chimera/local/."""
    ignore = Path(root) / ".gitignore"
    if not ignore.is_file() or ignore.is_symlink():
        return []
    try:
        text = ignore.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return []
    lines = text.splitlines()
    whole = {".chimera/", ".chimera", "/.chimera/", "/.chimera", ".chimera/*", ".chimera/**"}
    if not any(ln.strip() in whole for ln in lines):
        return []
    kept, added = [], any(ln.strip() in {".chimera/local/", "/.chimera/local/"} for ln in lines)
    for ln in lines:
        if ln.strip() in whole:
            if not added:
                kept.append(".chimera/local/")
                added = True
            continue
        kept.append(ln)
    ignore.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return [".gitignore: replaced the whole-folder .chimera/ ignore with .chimera/local/ so the checker is committed."]


@contextmanager
def _id_lock(root, timeout=10.0, stale_after=60.0, *, name=".new-id.lock"):
    """Cross-platform exclusive lockfile for atomic sequential ID allocation."""
    lock_path = Path(root) / ".chimera" / "local" / name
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
    folder = Path(record_folder(kind, project.policy))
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
    if getattr(args, "owns", None) and kind != "task":
        raise ChimeraError("--owns applies only to task records")
    if getattr(args, "depends_on", None) and kind != "task":
        raise ChimeraError("--depends-on applies only to task records")
    slug = _slugify(args.title)
    (project.root / folder).mkdir(parents=True, exist_ok=True)
    with _id_lock(project.root):
        taken = set(project.records)
        while True:
            ident = new_id(kind, taken, root=project.root, folder=folder.as_posix())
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
    if getattr(args, "owns", None):
        set_field(target, "owns", list(args.owns))
    if getattr(args, "depends_on", None):
        set_field(target, "depends_on", list(args.depends_on))
    print(f"Created {target.relative_to(project.root)} ({ident}). Fill it in; it stays a draft until you activate it.")
    if kind == "task":
        owns_txt = ("owns " + ", ".join(args.owns)) if getattr(args, "owns", None) else "no owns: declared yet"
        print(f"Draft {ident} {json.dumps(args.title, ensure_ascii=False)} ({owns_txt})")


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
    records = sorted(
        (project.get(i) for i in seen if project.get(i).type == origin.type and origin.type in LINEAGE | {"task"}),
        key=lambda r: (str(r.meta.get("recorded_at", "")), r.id),
    )
    for r in records:
        state = "current" if project.is_current(r) else (
            "scheduled" if r.status in {"active", "accepted"} and not project.effective(r) else "historical")
        print(f"{r.id} [{state}; {r.status}] {r.meta.get('title')}")
        if r.type == "task":
            continue
        print(f"  recorded {r.meta.get('recorded_at', '?')} · effective {r.meta.get('effective_from', 'on acceptance')}"
              f" · authority {r.meta.get('authority', '?')} · supersedes {', '.join(r.links('supersedes')) or 'none'}")
    if not records:
        print("No linked decisions.")


def _playbook_routes(project):
    """Parse live `## Route` tables from all playbooks under skills_root/references/."""
    refs_dir = project.root / project.policy.skills_root / "references"
    if not refs_dir.is_dir():
        return []
    routes = []
    row_re = re.compile(r"^\|\s*\[([a-z0-9-]+)\]\(#([a-z0-9-]+)\)\s*\|\s*(.+?)\s*\|$", re.I)
    for md in sorted(refs_dir.glob("*.md")):
        branch = md.stem
        try:
            text = md.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue
        in_route = False
        for line in text.splitlines():
            if re.match(r"^##\s+Route\s*$", line, re.I):
                in_route = True
                continue
            if in_route and re.match(r"^##\s+", line):
                break
            if in_route:
                m = row_re.match(line.strip())
                if m:
                    leaf = m.group(2).lower()
                    routes.append((f"{branch}/{leaf}", m.group(3).strip()))
    return routes


def _suggest_playbooks(project, query_text="", paths=()):
    """Match keywords or changed paths against live playbook Route tables."""
    routes = _playbook_routes(project)
    if not routes:
        return []
    stop = {"the", "and", "for", "with", "that", "this", "from", "into", "when", "need", "needs", "have", "are", "was", "not", "all", "one", "new", "add", "use", "did", "does"}
    terms = [t for t in re.findall(r"[a-z0-9]+", str(query_text).casefold()) if len(t) >= 3 and t not in stop]
    scored = []
    env_files = set((project.policy.environment or {}).get("files") or [])
    for route, cue in routes:
        score = 0
        route_words = re.findall(r"[a-z0-9]+", route.casefold())
        cue_words = re.findall(r"[a-z0-9]+", cue.casefold())
        for t in terms:
            if any(w.startswith(t) for w in route_words):
                score += 2
            elif any(w.startswith(t) for w in cue_words):
                score += 1
        if paths and route == "security/supply-chain" and (set(paths) & env_files):
            score += 4
        if score > 0:
            scored.append((-score, route, cue))
    scored.sort()
    return [(route, cue) for _, route, cue in scored[:4]]


def cmd_impact(project, args):
    has_id = bool(args.id)
    has_path = bool(args.path)
    has_changed = bool(getattr(args, "changed", False))
    has_situation = bool(getattr(args, "situation", None))
    topics = args.action or args.resource
    if not any((has_id, has_path, has_changed, has_situation, topics)):
        raise ChimeraError("give ID, --path FILE, --changed, --action, --resource or --situation \"...\"")
    if has_id and (has_path or has_changed or topics):
        raise ChimeraError("use ID alone, or combine --path / --changed / --action / --resource / --situation")

    if has_id:
        hit = {args.id}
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
        if has_situation:
            sugs = _suggest_playbooks(project, args.situation)
            if sugs:
                print("\nSuggested playbook sections:")
                for route, cue in sugs:
                    print(f"- {route} — {cue}")
        return 0

    target_paths = []
    if has_path:
        root_resolved = project.root.resolve()
        for raw_p in args.path:
            cand = Path(raw_p)
            resolved = cand.resolve() if cand.is_absolute() else (root_resolved / raw_p.replace("\\", "/")).resolve()
            try:
                rel = resolved.relative_to(root_resolved).as_posix()
            except ValueError:
                raise ChimeraError(f"--path is outside project root: {raw_p}") from None
            target_paths.append(rel)
    if has_changed:
        from .local_work import direct_changes, working_files
        files = working_files(project)
        changed, _ = direct_changes(project, files)
        target_paths.extend(sorted(changed))
    target_paths = sorted(set(target_paths))

    must_follow = {}
    for rec in sorted(project.records.values(), key=lambda r: r.id):
        if rec.type in {"policy", "decision"} and project.is_current(rec) and "global" in rec.links("scope"):
            must_follow[rec.id] = (rec, ["global"])
    for rec, matched in path_matching_rules(project, target_paths, is_patterns=False):
        must_follow[rec.id] = (rec, matched)

    from .records import matching_topics
    for rec, reasons in matching_topics(project, args.action, args.resource):
        must_follow[rec.id] = (rec, reasons)
    reconcile = []
    hit = set()
    for p in target_paths:
        for r in project.records.values():
            if matches(p, r.meta.get("paths", []) or []):
                hit.add(r.id)
                if r.type in {"component", "process"} and r.id not in {x.id for x in reconcile}:
                    reconcile.append(r)
    for rid in must_follow:
        hit.add(rid)
    while True:
        more = {r.id for r in project.records.values()
                if any(set(r.links(l)) & hit for l in LINKS)} - hit
        if not more:
            break
        hit |= more

    if must_follow:
        print("Must follow here:")
        for rid, (rec, matched) in sorted(must_follow.items()):
            why = ", ".join(matched[:3])
            print(f"- {rec.id} [{rec.type}/{rec.status}] {rec.meta.get('title')} ({why}) — {rec.summary}")
    if reconcile:
        print("\nReconcile (components/processes covering these paths):")
        for r in sorted(reconcile, key=lambda rec: rec.id):
            print(f"- {r.id} [{r.type}/{r.status}] {r.meta.get('title')} — {r.path}")
    sugs = _suggest_playbooks(project, args.situation or "", target_paths)
    if sugs:
        print("\nSuggested playbook sections:")
        for route, cue in sugs:
            print(f"- {route} — {cue}")
    if target_paths:
        print("\nCandidates to review (links and paths suggest impact; they do not prove it):")
        for i in sorted(hit):
            if i in project.records:
                print(f"- {i} [{project.get(i).type}/{project.get(i).status}] {project.get(i).meta.get('title')}")
        if not hit:
            print("No mapped records. Check component paths before concluding there is no impact.")
    elif not must_follow and not sugs:
        print("No matching rules or playbook routes found.")
    return 0


def evidence_dir(project, task_id):
    return project.root / ".chimera" / "local" / task_id


def cmd_check(project, args):
    from . import planning
    from .verify import verify_task
    if project.policy.workflow == "local" and (project.policy.data.get("planning")
            or len(args.ids) > 1 or planning.path(project, args.ids[0]).exists()):
        from .local_work import preview
        with reuse_git_mode(project.source):
            return preview(project, args.ids, reassess=args.reassess)
    if args.reassess:
        raise ChimeraError("--reassess applies to planned local checks only")
    if len(args.ids) != 1:
        raise ChimeraError("Git-based check takes one task ID")
    task = project.task(args.ids[0])
    prints = compute(project, task.id, probes={})
    v = verify_task(project, task.id)
    current = environment(project.policy, project.root, task, probes={})
    if problem := environment_difference(prints["environment"]["parts"], current):
        v.problems.append(problem)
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


def _print_run_board(project):
    """Print an at-a-glance run board for all open/recent tasks and active integration runs."""
    from contextlib import redirect_stdout
    from io import StringIO

    from .board_reads import BoardReads, reuse_reads

    warn_broken(project)
    if project.policy.workflow != "local":
        return _render_run_board(project)
    # Hold the output until the reused listing is confirmed. If files came or went, read directly.
    out, code, error = StringIO(), 0, None
    reads = BoardReads(project.root)
    try:
        with reuse_reads(reads), redirect_stdout(out):
            code = _render_run_board(project)
    except Exception as exc:  # noqa: BLE001 - re-raised below unless the listing was outdated
        error = exc
    if not reads.unchanged():
        return _render_run_board(project)
    sys.stdout.write(out.getvalue())
    if error is not None:
        raise error
    return code


def _render_run_board(project):
    from . import parallel_run, planning
    from .gate import readiness
    from .local_work import finish_status, working_files

    run = parallel_run.load_run(project.root)
    held = run["preserved"] if run else parallel_run.retained_worktrees(project.root)
    inspections = [f"inspect preserved worktree ({item['task']}): {item['path']} ({item['reason']})"
                   for item in held[:2]]
    if len(held) > 2:
        inspections.append(f"{len(held) - 2} more in .chimera/local/retained-worktrees.json")
    local = project.policy.workflow == "local"
    if run:
        tmap = run.get("tasks", {})
        merged_count = len(tmap)
        int_head = ""
        ipath = Path(run.get("integration_path", ""))
        if parallel_run._is_linked_worktree(project.root, ipath):
            try:
                int_head = f" at {git(ipath, 'rev-parse', '--short', 'HEAD').strip()}"
            except ChimeraError:
                pass
        shown_sha = (run.get("landed_head") if run.get("status") == "landed" else run["base"])[:7]
        print(
            f"Run {run['run_id']} ({run.get('status', 'active')}) · "
            f"{run['branch']} at {shown_sha} · "
            f"integration {run['integration_branch']}{int_head} ({merged_count} merged)"
        )
    else:
        branch_info = ""
        if is_git(project.root):
            try:
                br = git(project.root, "symbolic-ref", "--short", "HEAD").strip()
                sha = git(project.root, "rev-parse", "--short", "HEAD").strip()
                branch_info = f" · {br} at {sha}"
            except ChimeraError:
                pass
        print(f"Chimera status ({project.policy.workflow} mode{branch_info})")

    tasks = sorted((r for r in project.records.values() if r.type == "task" and r.status != "cancelled"), key=lambda r: r.id)
    snap = None
    status_cache = {}
    reviews = {}
    historical = set()
    run_task_ids = set((run or {}).get("tasks", {}))
    if local:
        snap = working_files(project)
        candidates = [t for t in tasks if t.status != "delivered" or t.id in run_task_ids]
        issues = project.issues() if candidates else None
        status_cache = {t.id: finish_status(project, t, files=snap, issues=issues) for t in candidates}
        requests = {}
        for t in tasks:
            if t.id not in status_cache:
                continue
            last, _ = status_cache[t.id]
            if t.status == "accepted" and (last or {}).get("environment_issue") and last["result"] == "verified":
                file = planning.path(project, t.id)
                if not file.exists() or planning.has_receipt(project, planning.saved_plan(file)):
                    historical.add(t.id)
                    continue
            if step := planning.review_step(project, t, snap, status_cache, requests):
                reviews[t.id] = step
    open_tasks = [t for t in tasks if t.status not in FINISHED]
    stale_accepted_ids = {
        t.id
        for t in tasks
        if local and t.status == "accepted" and t.id not in historical and status_cache[t.id][0] and not status_cache[t.id][1]
    }
    shown = [t for t in tasks if t.status not in FINISHED or t.id in run_task_ids
             or t.id in stale_accepted_ids or t.id in reviews]
    if not shown:
        print("No active or open tasks.")
        if inspections:
            print("\nNeeds me:")
            for item in inspections:
                print(f"  - {item}")
        return 0

    open_ids = {t.id for t in open_tasks}
    wave1 = [t for t in shown if not (set(t.links("depends_on")) & open_ids)]
    wave2 = [t for t in shown if set(t.links("depends_on")) & open_ids]

    needs_you = []
    needs_me = []
    ready_candidates = []
    building_ids = []
    active_held = [t for t in open_tasks if t.status in {"active", "verified"}]

    def describe_task(t):
        title = str(t.meta.get("title", ""))[:32]
        details = []
        run_info = (run or {}).get("tasks", {}).get(t.id)
        if run_info:
            details.append(f"merged {run_info['commit'][:7]}")
        state_label = t.status
        if local:
            last, fresh = status_cache.get(t.id, (None, False))
            if t.id in reviews:
                if last and not fresh:
                    details.append("STALE")
                state_label = "pending"
                needs_me.append(reviews[t.id])
            elif last is not None:
                res = last.get("result", "?")
                if res == "verified" and fresh:
                    details.append("current")
                elif res == "verified" and not fresh:
                    details.append("STALE")
                    needs_me.append(f"rerun finish {t.id} (inputs changed)")
                else:
                    state_label = "failed" if res == "failed" else ("verifying" if t.status == "active" else t.status)
                    if res == "failed":
                        needs_me.append(f"fix failing checks for {t.id}")
                    for gap in (last.get("unverified") or [])[:3]:
                        if "observation required" in gap or "trial" in gap or "after the observation" in gap:
                            needs_you.append(f"{t.id}: {gap}")
                        elif gap.startswith(("drift:", "rule:", "changed outside owns")):
                            needs_me.append(f"{t.id}: {gap}")
                    details.append(res)
            elif t.status == "active":
                state_label = "building"
                details.append("no finish yet")
                if not (run and run.get("status") != "landed" and t.id in (run.get("tasks") or {})):
                    building_ids.append(t.id)
            elif t.status in {"proposed", "ready"}:
                probs = readiness(project, project, t, project.policy, local=True, check_stale_deps=True, files=snap)
                if probs:
                    state_label = "blocked"
                    details.append(probs[0])
                else:
                    state_label = "ready"
                    ready_candidates.append(t)
        info_text = " · ".join(details) if details else ""
        return f"  {t.id:<10} {title:<32} {state_label:<10} {info_text}".rstrip()

    if wave1:
        print("\nWave 1")
        for t in wave1:
            print(describe_task(t))
    if wave2:
        print("\nWave 2 (dependent)")
        for t in wave2:
            print(describe_task(t))

    if ready_candidates:
        wave, _ = _select_wave(ready_candidates, active_held)
        safe_wave = [t.id for t in wave]
        if safe_wave:
            action = "start" if len(safe_wave) == 1 else "ready"
            needs_me.append(f"{action} {' '.join(safe_wave)}")

    if building_ids:
        needs_me.append(f"finish {' '.join(building_ids)}")

    if run:
        if run.get("status") != "landed":
            ipath = Path(run.get("integration_path", ""))
            valid_wt = parallel_run._is_linked_worktree(project.root, ipath)
            has_branch = (
                is_git(project.root)
                and subprocess.run(
                    ["git", "rev-parse", "--verify", f"refs/heads/{run['integration_branch']}"],
                    cwd=project.root,
                    capture_output=True,
                ).returncode == 0
            )
            non_empty_hollow = ipath.exists() and not valid_wt and (not ipath.is_dir() or any(ipath.iterdir()))
            if valid_wt or (has_branch and not non_empty_hollow):
                needs_me.append(f"land run {run['run_id']} when ready (`python3 .chimera/chimera.py land`)")
            else:
                needs_me.append(f"integration checkout for run {run['run_id']} is invalid; inspect or run `python3 .chimera/chimera.py land --abort`")
    needs_me.extend(inspections)

    print("\nNeeds you: " + (" · ".join(dict.fromkeys(needs_you)) if needs_you else "nothing"))
    print("Needs me:  " + (" · ".join(dict.fromkeys(needs_me)) if needs_me else "nothing"))
    return 0


def cmd_status(project, args):
    if getattr(args, "delivery", False) or getattr(args, "receipt", None):
        if not args.delivery or not args.id or args.stats or args.handoff or project.policy.workflow != "local":
            raise ChimeraError("use status TASK-ID --delivery [--receipt FILE] for a local project")
        from .delivery import status
        return status(project, args.id, args.receipt)
    from . import planning
    if args.stats:
        from . import activity
        if project.policy.workflow != "local" or args.handoff:
            raise ChimeraError("use --stats alone with a local project")
        return activity.report(project, args.id)
    if args.handoff:
        if project.policy.workflow != "local":
            raise ChimeraError("handoff requires local workflow")
        return planning.handoff(project, args.id)
    if not args.id:
        return _print_run_board(project)
    task = project.task(args.id)
    print(f"{task.id} [{task.status}] {task.meta.get('title')}"
          + (f" · claimed by {task.meta['claimed_by']}" if task.meta.get("claimed_by") else ""))
    if project.policy.workflow == "local":
        from .local_work import finish_status, task_revision_tag, working_files
        snap = working_files(project)
        last, fresh = finish_status(project, task, files=snap)
        step = planning.review_step(project, task, snap, {task.id: (last, fresh)})
        if step:
            if last and not fresh:
                print("Last finish: STALE")
            print(f"REQUEST PENDING · {step}")
            return 0
        rev_tag = task_revision_tag(project, task, files=snap)
        if last is not None:
            state = "current inputs" if fresh else "STALE"
            if last.get("environment_issue"):
                state += " · " + last["environment_issue"]
            elif fresh and project.policy.environment.get("commands"):
                state = "files current · tool versions not rechecked"
            print(f"Last finish: {last['result'].upper()} ({state}) · rev {rev_tag}.")
        else:
            action = f"finish {task.id}"
            if task.status in {"proposed", "ready"}:
                action = f"ready {task.id}" if task.links("depends_on") else f"start {task.id}"
            print(f"No local finish run yet (rev {rev_tag}). Run: {action}")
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
    elif project.policy.environment.get("commands"):
        print(f"Last local run ({last['recorded_at']}): {verdict}. Files match. Tool versions not rechecked.")
    else:
        print(f"Last local run ({last['recorded_at']}) is fresh: {verdict}.")
    return 0


def cmd_move(project, args, claim=False):
    if not claim and project.policy.workflow == "local" and args.state == "delivered":
        from .reuse import claim_lock
        with claim_lock(project, [args.id]) as current:
            return _move(current, args, claim)
    return _move(project, args, claim)


def _move(project, args, claim):
    from .gate import transition_error
    task = project.task(args.id)
    observation = None
    if getattr(args, "receipt", None) and (project.policy.workflow != "local" or args.state != "delivered"):
        raise ChimeraError("--receipt requires a local move to delivered")
    if project.policy.workflow == "local":
        if claim or args.state == "active":
            from .local_work import start
            return start(project, args.id)
        if args.state == "delivered":
            from . import delivery
            observation = delivery.record(project, task, getattr(args, "receipt", None))
        if args.state in {"verified", "accepted"}:
            raise ChimeraError(f"use finish {args.id} to verify local completion")
    target = "active" if claim else args.state
    if target not in CHAIN + ["cancelled"]:
        raise ChimeraError(f"unknown state {target}")
    current = task.status
    if error := transition_error(current, target):
        raise ChimeraError(error)
    path = project.root / task.path
    if claim:
        who = get_platform("local", project.root).author()
        set_field(path, "claimed_by", who)
        print(f"Claimed {task.id} as {who}.")
    set_field(path, "status", target)
    print(f"{task.id}: {current} → {target} (local edit).")
    if (observation or target == "cancelled") and project.root.parent.parent.name == "releases":
        from . import candidate
        if candidate.registered(project.root):
            from .delivery import archive
            archive(project, observation)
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


def _git_private_paths(root, probes):
    """Ask Git once for ignore rules and once for tracked private files."""
    try:
        ignored = subprocess.run(["git", "check-ignore", "--no-index", "--", *probes.values()],
                                 cwd=root, capture_output=True, text=True)
        if ignored.returncode not in (0, 1):
            return None
        specs = [label.rstrip("/") for label in probes]
        tracked = git(root, "ls-files", "-z", "--", *specs, ":(glob)**/__pycache__/**").split("\0")
    except (OSError, UnicodeError, ChimeraError):
        return None
    def held(label, path):
        if label == "__pycache__/":
            return "__pycache__" in path.split("/")[:-1] or path == "__pycache__"
        return path == label.rstrip("/") or path.startswith(label.rstrip("/") + "/")
    missing = [label for label, probe in probes.items() if probe not in ignored.stdout.splitlines()]
    return missing, [label for label in probes if any(held(label, p) for p in tracked)]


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


def cmd_doctor(root, today=None, storage=False):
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
    from . import install
    for problem in install.faults(root):
        if problem.startswith("customized file:"):
            print("LOCAL " + problem)
        else:
            err(problem)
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
            sources = [(canonical_skill, canonical_text)]
            routing = canonical_skill.parent / "references/routing.md"
            if routing.is_file() and "references/routing.md" in canonical_text:
                try:
                    sources.append((routing, routing.read_text(encoding="utf-8-sig")))
                except (OSError, UnicodeError) as exc:
                    err(f"skill: cannot read routing reference: {exc}")
            for source, text in sources:
                for link, file_part in _local_markdown_links(text):
                    if not (source.parent / file_part).is_file():
                        err(f"skill: broken link in {source.name} -> {link}")
            if not errors:
                ok(f"skill: {skills_clean}/SKILL.md valid")

    from . import health
    if storage:
        health.storage(project)
    rec_errors, rec_warnings = project.issues()
    from . import documentation
    # Keep independent diagnostics available during a migration with invalid records.
    for message in documentation.diagnostics(project):
        warn(message)
    for message in health.diagnostics(project, check_context=not rec_errors):
        warn(message)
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
    probes = {".chimera/local/": ".chimera/local/probe", "__pycache__/": "__pycache__/probe.pyc",
              ".claude/settings.local.json": ".claude/settings.local.json"}
    in_git = _in_git_worktree(root)
    used_git = False
    if in_git is True:
        if ignore.is_file():
            try:
                ignore.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as exc:
                warn(f"gitignore: unreadable .gitignore: {exc}")
        git_checks = _git_private_paths(root, probes)
        if git_checks is not None:
            used_git = True
            missing_git, tracked = git_checks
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

    runtime = root / ".chimera" / "chimera_engine"
    if runtime.is_dir():
        hidden = None
        if in_git is True:
            hidden = _git_ignores(root, ".chimera/chimera_engine/__init__.py")
        elif ignore.is_file():
            try:
                lines = {ln.strip().lstrip("/") for ln in ignore.read_text(encoding="utf-8-sig").splitlines()}
            except (OSError, UnicodeError):
                lines = set()
            hidden = bool(lines & {".chimera/", ".chimera", ".chimera/*", ".chimera/**"})
        if hidden:
            warn("gitignore: .chimera/ is ignored as a whole, so the project's checker (.chimera/chimera.py, "
                 ".chimera/chimera_engine/) is never committed; ignore only .chimera/local/")
    legacy = [p for p in ("engine/chimera_engine", "tools/chimera.py") if (root / p).exists()]
    forwarder = root / "tools" / "chimera.py"
    if forwarder.is_file():
        try:
            if FORWARDER_MARK in forwarder.read_text(encoding="utf-8"):
                legacy.remove("tools/chimera.py")
        except (OSError, UnicodeError):
            pass
    if legacy and not runtime.is_dir() and not (root / ".chimera" / "chimera.py").is_file():
        warn(f"layout: pre-1.4 runtime at {', '.join(legacy)}; to move it into .chimera/, run "
             "`python3 /path/to/newer/chimera/tools/chimera.py --root . init --upgrade` from a newer Chimera copy")

    if errors:
        print(f"Doctor: FAILED ({len(errors)} error(s), {len(warnings)} warning(s)).")
        return 1
    print(f"Doctor: OK ({len(warnings)} warning(s)).")
    return 0


def cmd_init(root, args):
    target = root / "chimera.yml"
    if args.recover:
        from . import install
        install.recover(root)
        print("Restored the previous installation. Run doctor.")
        return 0
    if args.dry_run and not args.upgrade:
        raise ChimeraError("use --dry-run with --upgrade")
    if args.upgrade:
        if not target.is_file():
            raise ChimeraError("chimera.yml not found; run init --kind <kind> for a new project")
        policy = Policy(load_yaml(target.read_text(encoding="utf-8"), "chimera.yml"))
        skills_root = args.skills_root if args.skills_root is not None else policy.skills_root
        if policy.workflow == "local" and "planning" not in policy.data:
            print("This policy predates 1.5. Add planning: required to chimera.yml to require plans for new tasks.")
        from . import documentation
        project = Project(root, policy=policy)
        for name in sorted(project.broken):
            print(f"Documentation migration: repair {name} and run doctor.")
        for message in documentation.diagnostics(project):
            print("Documentation migration: " + message)
        if notice := policy.reuse_notice():
            # Existing auto-updaters forward documentation findings to the Lead.
            print("Documentation migration: " + notice + " Review chimera.yml before planning.")
        all_changes = _bootstrap_runtime(root, skills_root, upgrade=True, preview=args.dry_run)
        if args.dry_run:
            print("Upgrade preview · " + (", ".join(all_changes) or "already up to date"))
            return 0
        agents_file = root / "AGENTS.md"
        agents_differs = False
        if agents_file.is_file() and not agents_file.is_symlink():
            try:
                agents_differs = agents_file.read_text(encoding="utf-8-sig") != profiles.agents_md(profiles.normalize_skills_root(skills_root))
            except (OSError, UnicodeError):
                pass
        if not all_changes:
            print(f"Chimera {VERSION} is already up to date in this directory (chimera.yml, PROJECT.md, tasks/, and knowledge/ preserved).")
            if agents_differs:
                print("Note: AGENTS.md differs from the latest Chimera template; review AGENTS.md if you want the updated workflow guidance.")
            return 0
        print(f"Upgraded Chimera runtime to {VERSION} without modifying chimera.yml, PROJECT.md, tasks/, or knowledge/: {', '.join(all_changes)}.")
        if agents_differs:
            print("Note: AGENTS.md was preserved and differs from the latest Chimera template; review AGENTS.md if you want the updated workflow guidance.")
        cli_rel = ".chimera/chimera.py" if (root / ".chimera" / "chimera.py").is_file() else "tools/chimera.py"
        print(f"Run `python3 {cli_rel} doctor` to confirm health.")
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
    engine_pkg, _, _ = _find_bundled_sources()
    running_outside = root.resolve() not in engine_pkg.resolve().parents
    if (root / "engine" / "chimera_engine").is_dir() and not (root / ".chimera" / "chimera_engine").exists():
        # Runtime copied in the pre-1.4 layout: protect and exclude the paths actually in use.
        text = text.replace('".chimera/chimera.py", ".chimera/chimera_engine/**"', '"tools/chimera.py", "engine/chimera_engine/**"')
    Policy(load_yaml(text, "generated chimera.yml"))  # refuse to write a policy the engine would reject
    root.mkdir(parents=True, exist_ok=True)
    created = []
    if not args.no_bootstrap and (args.bootstrap or running_outside):
        created.extend(_bootstrap_runtime(root, skills_root))
    target.write_text(text, encoding="utf-8")
    created.append("chimera.yml")
    if not (root / "PROJECT.md").exists():
        (root / "PROJECT.md").write_text(profiles.project_md(args.kind, args.title or root.name, skills_root), encoding="utf-8")
        created.append("PROJECT.md")
    created.extend(_write_agent_bridges(root, skills_root))
    new_policy = Policy(load_yaml(target.read_text(encoding="utf-8"), "chimera.yml"))
    for d in ("knowledge", record_folder("task", new_policy)):
        (root / d).mkdir(parents=True, exist_ok=True)
        if not any((root / d).iterdir()):
            (root / d / ".gitkeep").write_text("", encoding="utf-8")
    shape = f"solo ({args.solo} holds every human role)" if args.solo else "team (fill in principals)"
    task_dir = record_folder("task", new_policy)
    print(f"Initialized a {args.kind} project, {shape if workflow == 'github' else 'local'}: {', '.join(created)}, knowledge/ (tasks in {task_dir}/).")
    if workflow == "local":
        if new_policy.code_requires_command_check:
            from .local_work import save_test_baseline
            save_test_baseline(Project(root))
        print("Local workflow: configure project checks in chimera.yml and run finish after changes.")
    else:
        print("Configure the GitHub gate and branch rules as described in README.md.")
    return 0


def _select_wave(candidates, active, slots=None):
    wave, waiting = [], []
    held = list(active)
    for task in candidates:
        if slots is not None and len(wave) >= slots:
            waiting.append((task, f"queued by --slots {slots}"))
        elif problem := ownership_conflict(task, held):
            waiting.append((task, problem))
        else:
            wave.append(task)
            held.append(task)
    return wave, waiting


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
    ids = list(getattr(args, "ids", None) or [])
    slots = getattr(args, "slots", None)
    if slots is not None and slots < 1:
        raise ChimeraError("--slots must be >= 1")

    snap = None
    if local:
        from .local_work import working_files
        snap = working_files(project)

    if len(ids) == 1 and not args.all and slots is None:
        tid = ids[0]
        problems = readiness(project, project, project.task(tid), project.policy, local=local, check_stale_deps=True, files=snap)
        held = [t for t in project.records.values() if t.type == "task" and t.status in {"active", "verified"}]
        if conflict := ownership_conflict(project.task(tid), held):
            problems.append(conflict)
        for p in problems:
            print(f"NOT READY {p}")
        if not problems:
            note = "dependencies satisfied, start checks approval" if local else "locally; dependencies are re-checked against the protected branch by the gate"
            print(f"READY {tid} ({note})")
        return 1 if problems else 0

    warn_broken(project)
    all_open = sorted((r for r in project.records.values() if r.type == "task" and r.status not in FINISHED),
                      key=lambda r: r.id)
    if ids:
        selected = [project.task(tid) for tid in ids]
        selected_ids = {t.id for t in selected}
        # Always check overlap against active tasks outside the request selection too.
        external_active = [t for t in all_open if t.id not in selected_ids and t.status in {"active", "verified"}]
        tasks = [t for t in selected if t.status not in FINISHED]
    else:
        external_active = []
        tasks = all_open

    if not tasks:
        print("No open tasks.")
        return 0

    active, ready_tasks, blocked = [], [], []
    for t in tasks:
        if t.status in {"active", "verified"}:
            active.append(t)
            continue
        problems = readiness(project, project, t, project.policy, local=local, check_stale_deps=True, files=snap)
        if problems:
            blocked.append((t, problems))
        else:
            ready_tasks.append(t)

    wave, waiting = _select_wave(ready_tasks, external_active + active, slots)

    if active or external_active:
        print("Active:")
        for t in active + external_active:
            owns = _task_owns(t)
            scope = ", ".join(owns) if owns else "no owns: declared"
            tag = " (outside selection)" if t in external_active else ""
            print(f"  - {t.id} [{t.status}] {t.meta.get('title')} (owns: {scope}){tag}")
    if wave:
        if len(wave) == 1 and not active and not external_active:
            print("Ready (single task, dependencies satisfied, start checks approval):")
        else:
            print("Parallel candidates by dependencies and scope. Start checks approval. Use sequential work unless interfaces are settled and overlap saves more time than coordination:")
        for t in wave:
            owns = _task_owns(t)
            scope = ", ".join(owns) if owns else "no owns: declared (build directly)"
            print(f"  - {t.id} [{t.status}] {t.meta.get('title')} (owns: {scope})")
    if waiting:
        print("Waiting (overlap, undeclared owns, or slot cap):")
        for t, msg in waiting:
            print(f"  - {t.id} {t.meta.get('title')} — {msg}")
    if blocked:
        print("Blocked:")
        for t, probs in blocked:
            print(f"  - {t.id} {t.meta.get('title')} — {probs[0]}")
    return 0 if (active or wave) else 1


def _task_links(task):
    """Direct relationships and shared contracts relevant to an Engineer."""
    refs = {task.id}
    for key in LINKS:
        refs.update(task.links(key))
    criteria = task.meta.get("acceptance")
    for criterion in criteria if isinstance(criteria, list) else ():
        sources = criterion.get("source") if isinstance(criterion, dict) else None
        if isinstance(sources, list):
            refs.update(ref for ref in sources if isinstance(ref, str))
    return refs


def cmd_brief(project, args):
    warn_broken(project)
    role = args.role
    task = project.task(args.id)
    ctx_text, code = render(project, task.id, args.max_chars)
    if code:
        print(ctx_text.rstrip())
        return code
    print(_brief_text(project, task, role, ctx_text))
    print(f"prepared a brief for {role.capitalize()} {task.id}", file=sys.stderr)
    return 0


def _brief_text(project, task, role, ctx_text):
    from . import planning
    local_wf = project.policy.workflow == "local"
    rev_tag = None
    if local_wf and role == "verifier":
        from .local_work import record_verifier_brief, task_revision_tag
        recorded = record_verifier_brief(project, task)
        rev_tag = recorded[:12] if recorded else task_revision_tag(project, task)

    worktree_note = None
    active_siblings = []
    if role == "engineer":
        owns = _task_owns(task)
        model_tier = "Match Lead model and effort unless overridden."
        writable = (", ".join(owns) if owns else "UNDECLARED — set owns: on the task before parallel dispatch.")
        write_rules = "Only owned edits. Lead owns tasks/**, knowledge/** and chimera.yml. Isolate Git worktree. Commits need permission."
        report = "Report files changed, checks, results, blockers, assumptions and Git hash/worktree."
        related = _task_links(task)
        worker = project.root / ".chimera/local/work" / task.id / "engineer"
        rolling = local_wf and (worker.parent / "wave.json").exists()
        for other in sorted(project.records.values(), key=lambda r: r.id):
            if other.type != "task" or other.id == task.id or other.status != "active":
                continue
            paths = _task_owns(other)
            scope = ", ".join(paths) or "(none)"
            shared = related & _task_links(other)
            # The common feature is already in the contract. Keep details for
            # actual dependencies, shared interfaces, and ambiguous ownership.
            if (rolling and owns and paths and not patterns_overlap(owns, paths)
                    and all(key in project.records and project.get(key).type == "feature" for key in shared)):
                active_siblings.append(f"  - {other.id}: {other.meta.get('title')}")
            elif not owns or not paths or patterns_overlap(owns, paths) or shared:
                outcome = str(other.meta.get("outcome") or other.summary or "").strip()
                active_siblings.append(f"  - {other.id}: {other.meta.get('title')} | owns: {scope} | outcome: {outcome}")
            else:
                active_siblings.append(f"  - {other.id}: {scope}")
        if rolling:
            write_rules = (f"Only owned files in {worker}. No commits, workflow commands or policy edits."
                           " Put disposable output, even ignored logs, in .chimera/local/scratch/ only.")
            report = ("Run focused checks as needed. Stop your test processes. "
                      "Report edits, checks and results. Lead runs collect.")
        elif is_git(project.root):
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
    else:  # verifier
        task_mode = str(task.meta.get("mode", "standard")).lower()
        task_skills = [str(s).lower() for s in task.links("skills")]
        needs_flagship = task_mode == "rigorous" or any(
            s == "verify/review" or s.startswith(("security/", "design/")) for s in task_skills
        )
        if needs_flagship:
            model_tier = (
                "Lead's tier (flagship, high effort, fresh independent context; cross-provider only when the user names one) "
                "— required for rigorous, architecture, design, or security verification. Never reuse a lower-tier Verifier "
                "for this task. See references/coordinate.md."
            )
        else:
            model_tier = (
                "Lower tier (1–2 capability tiers below Lead, same provider, medium effort, fresh independent context) "
                "for scripted tests and walkthrough trials; upgrade to Lead's tier (fresh session) if verification requires "
                "architectural, security, or complex design judgment. Check model tier before reusing any Verifier. "
                "See references/coordinate.md."
            )
        writable = "READ-ONLY on repository files. Use a self-cleaning temporary directory outside the repo for disposable output."
        write_rules = "Never edit source code, tests, knowledge/**, or tasks/**. Test against frozen inputs using real behavior, not mocks of the target."
        if local_wf:
            from . import parallel_run
            run_data = parallel_run.load_run(project.root)
            if run_data and run_data.get("status") != "landed" and task.id in (run_data.get("tasks") or {}):
                worktree_note = (
                    f"{task.id} is staged in unlanded run {run_data['run_id']}; run `python3 .chimera/chimera.py land` "
                    "BEFORE verifying so the tested revision matches the landed working tree."
                )
            rev_flag = f" --revision {rev_tag}" if rev_tag else ""
            report = (
                "Return PASS or FAIL per acceptance criterion, exact commands/trials executed, observed results, and evidence limits. "
                f'Record manual criterion outcomes in the main repo with: python3 .chimera/chimera.py observe {task.id} <AC-ID> pass|fail "<what was observed>" --by verifier{rev_flag}'
            )
        else:
            report = (
                "Return PASS or FAIL per acceptance criterion, exact commands/trials executed, observed results, and evidence limits. "
                "In GitHub mode, submit an independent pull request review and attach required evidence files."
            )

    role_label = role.capitalize()
    lines = [
        f"Subagent name: {role_label} {task.id}",
        f"Workflow: {project.policy.workflow}",
    ]
    if rev_tag:
        lines.append(f"Tested revision: {rev_tag}")
        if planning.path(project, task.id).is_file():
            lines.append(f"This short revision is for manual observations only. For a plan or result decision "
                         f"use the full hash from review plan {task.id} or review result {task.id}.")
    lines.extend([
        f"Model: {model_tier}",
        f"Writable scope: {writable}",
        write_rules,
        "Isolate temporary files, server ports and browser profiles.",
    ])
    if worktree_note:
        lines.append(f"Worktree note: {worktree_note}")
    if active_siblings:
        lines.append("Active wave siblings:")
        lines.extend(active_siblings)
        lines.append(
            "Shared interfaces: Disjoint owns: does not guarantee independent behavior. "
            "Honor data contracts and invariants. Ask Lead if unclear."
        )
    out_of_scope = task.meta.get("out_of_scope") or []
    if out_of_scope:
        lines.append("Out of scope: " + "; ".join(str(x) for x in out_of_scope))
    lines.append(report)
    lines.append("")
    lines.append(ctx_text.rstrip())
    return "\n".join(lines)


def cmd_wave(project, args):
    from . import parallel_run
    from . import rolling
    run = parallel_run.load_run(project.root)
    if run and run["status"] != "landed":
        overlap = set(run["tasks"]).intersection(args.ids)
        if overlap:
            raise ChimeraError(f"already in Git integration: {', '.join(sorted(overlap))}")
    if args.prepare:
        # Keep start notices visible without mixing them into the assignment JSON.
        with redirect_stdout(sys.stderr):
            project = rolling.prepare(project, args.ids)
    assignments = rolling.wave(project, args.ids)
    if args.prepare:
        warn_broken(project)
        for tid, item in assignments.items():
            context, code = render(project, tid)
            if code:
                raise ChimeraError(context.rstrip())
            item["brief"] = _brief_text(project, project.task(tid), "engineer", context)
    print(json.dumps(assignments, ensure_ascii=False, separators=(",", ":")))
    return 0


def cmd_check_scope(project, args):
    from . import parallel_run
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

    if not parallel_run.check_scope(task, owns, changed, check_only=True):
        return 1
    print(f"SCOPE OK for {task.id}: {len(changed)} file(s) inside owns ({', '.join(owns)}).")
    return 0


def cmd_integrate(project, args):
    from . import parallel_run, planning
    task = project.task(args.task)
    if not args.no_merge and os.path.lexists(project.root / ".chimera/local/work" / task.id / "collecting.json"):
        raise ChimeraError(f"interrupted collection for {task.id}. Resolve it before Git integration.")
    if project.policy.workflow == "local" and not args.no_merge and planning.path(project, task.id).exists():
        plan = planning.checked(project, task.id)
        from . import review
        review.require(project, plan, "plan")
    owns = _task_owns(task)
    if not owns:
        raise ChimeraError(f"{task.id} has no owns: patterns; declare owns: before integrating")
    if is_git(project.root):
        return parallel_run.integrate_git(
            project, task, owns, args.source,
            no_merge=args.no_merge,
            commit_merge=args.commit,
            direct=args.direct,
            staged=args.staged,
        )
    return parallel_run.integrate_nongit_atomic(project, task, owns, args.source, no_merge=args.no_merge)


def cmd_land(project, args):
    from . import parallel_run
    return parallel_run.land_run(
        project,
        commit_merge=args.commit,
        keep_worktrees=args.keep_worktrees,
        abort=args.abort,
    )


def build_parser(*, submitting=False):
    p = argparse.ArgumentParser(prog="chimera", formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--as-of", help="evaluate effective dates on YYYY-MM-DD (read commands)")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")
    groups = {}

    def command(group, name, description, **options):
        groups.setdefault(group, []).append(name)
        return sub.add_parser(name, description=description, **options)

    for name in ("list", "search"):
        s = command("Records", name, "current records" if name == "list" else "full-text search")
        if name == "search":
            s.add_argument("query")
        s.add_argument("--type", choices=sorted(TYPES))
        s.add_argument("--status")
        s.add_argument("--all", action="store_true", help="include finished, superseded and inactive records")
        s.add_argument("--limit", type=int, default=20)
        s.add_argument("--offset", type=int, default=0)
    s = command("Records", "show", "one record, or one section of it")
    s.add_argument("id")
    s.add_argument("--section")
    s = command("Plan", "plan",
                "Local. Pipe the full request in order. Mask secrets and private identifiers. "
                "Number nonblank lines from 1. Use product for distinct outcomes, even in one file.",
                usage="%(prog)s ROUTE TASK-ID [TASK-ID ...] [options]\n"
                      "       %(prog)s ROUTE --submit [options]")
    s.add_argument("route", choices=ROUTES, metavar="ROUTE", help=", ".join(ROUTES))
    # Older argparse versions lose trailing IDs after options with nargs="*".
    s.add_argument("ids", nargs="*" if submitting else "+", metavar="TASK-ID", help="existing tasks only")
    s.add_argument("--submit", action="store_true",
                   help="new tasks, no IDs. Pipe JSON or YAML with request and tasks. "
                        "Use request: | for multiline. No comments. Each task: outcome, owns, "
                        "source IDs, lines and check or acceptance. Known target: delivery: {ref: target} "
                        "grants no permission. Example in references/cli.md, Submit tasks. "
                        "Software bug: proves: [reproduction, cause, regression]. Signal only the confirmed defect "
                        "with CHIMERA_REGRESSION AC-ID and exit 1. See Software regression checks.")
    s.add_argument("--start", action="store_true", help="with permission use --submit --start. Required review still blocks start")
    s.add_argument("--also", action="append", default=[], choices=ROUTES, metavar="ROUTE",
                   help="repeat for each extra route. Do not put routes or risks in task fields")
    s.add_argument("--integration", metavar="CHECK", help="combined check for multiple tasks")
    s.add_argument("--review", action="store_true", help="require independent plan and result reviews")
    s.add_argument("--max-chars", type=int)
    s = command("Plan", "amend",
                "Use --submit with YAML or JSON for an incremental amendment. "
                "Map replacement lines in --supersede order, then append new lines. "
                "Example: {request: 'Sort by date.', tasks: [{id: TASK-001, outcome: 'Sort by date'}]}. "
                "For a full replacement, supply fresh task IDs and pipe the correction as plain text.")
    s.add_argument("previous", help="one task ID from the current plan")
    s.add_argument("ids", nargs="*" if submitting else "+", help="fresh IDs for full replacement only")
    s.add_argument("--submit", action="store_true", help="send only changed tasks by id and new tasks without id")
    s.add_argument("--dry-run", action="store_true", help="preview the impact of --submit without writing")
    s.add_argument("--revise-test", action="append", default=[], metavar="PATH",
                   help="name each deliberately edited test. Requires independent review and rechecks every task")
    s.add_argument("--reason", required=True)
    s.add_argument("--supersede", action="append", type=int, default=[], help="replace this current request line")
    s.add_argument("--also", action="append", default=[], choices=ROUTES, metavar="ROUTE", help=", ".join(ROUTES))
    s.add_argument("--integration")
    s.add_argument("--review", action="store_true")
    s.add_argument("--max-chars", type=int)
    s = command("Work", "reconcile", "Only for named unchanged records. Pipe a JSON map of IDs to reasons.")
    s.add_argument("id")
    s = command("Verify", "witness", "pipe independent Python assertions for a software result")
    s.add_argument("id")
    s.add_argument("--by", required=True)
    s.add_argument("--revision", required=True)
    s.set_defaults(stage="result", approve=False, reject=False)
    s = command("Verify", "review", "inspect a request or record a Verifier decision")
    s.add_argument("stage", choices=("plan", "result"))
    s.add_argument("id")
    s.add_argument("--by")
    s.add_argument("--revision")
    verdict = s.add_mutually_exclusive_group()
    verdict.add_argument("--approve", action="store_true")
    verdict.add_argument("--reject", action="store_true")
    s = command("Team", "wave", "prepare isolated Engineer copies for the selected local tasks")
    s.add_argument("--prepare", action="store_true",
                   help="validate and start the exact unstarted set and include full Engineer briefs in JSON")
    s.add_argument("ids", nargs="+")
    s = command("Team", "collect", "check and integrate stopped Engineers in order, stopping on failure")
    s.add_argument("ids", nargs="+", metavar="TASK-ID")
    s = command("Storage", "scratch", "get a managed directory for disposable output")
    target = s.add_mutually_exclusive_group()
    target.add_argument("task", nargs="?", metavar="TASK-ID", help="active task (default: direct work)")
    target.add_argument("--release", metavar="NAME", help="prepare a local release build")
    s.add_argument("--from", dest="from_task", metavar="TASK-ID", help="use an approved source in --release NAME")
    s.add_argument("--source", type=Path, help="directory with the saved approved inputs for --from")
    target.add_argument("--released", metavar="NAME", help="seal a successful build and retain the latest two")
    s = command("Storage", "clean", "preview cleanup of managed project copies and disposable output",
                       allow_abbrev=False)
    s.add_argument("--reply", nargs=2, metavar=("PREVIEW_ID", "ANSWER"), help="relay the next Yes or No in chat")
    s = command("Plan", "context", "everything a task needs, by relationship type")
    s.add_argument("id")
    s.add_argument("--max-chars", type=int)
    for name, text in (("history", "decision, rule, policy, feature or task lineage"),
                       ("claim", "claim a ready task under your identity and start it")):
        s = command("Records" if name == "history" else "Work", name, text)
        s.add_argument("id")
    s = command("Verify", "check", "provisional task checks. Include all planned IDs to test integration")
    s.add_argument("ids", nargs="+", metavar="TASK-ID")
    s.add_argument("--reassess", metavar="REASON", help="explain a diagnostic retry after repeated failures")
    s = command("Work", "status", "run board (omit ID) or one task's freshness and revision")
    s.add_argument("id", nargs="?")
    s.add_argument("--delivery", action="store_true", help="check local delivery eligibility without running the suite")
    s.add_argument("--receipt", type=Path, help="compare a current provider observation with --delivery")
    s.add_argument("--handoff", action="store_true", help="show the shared local plan and next gate")
    s.add_argument("--stats", action="store_true", help="local execution history as JSON (omit ID for direct work)")
    s = command("Plan", "ready", "check readiness for one task, a request wave, or all open tasks")
    s.add_argument("ids", nargs="*")
    s.add_argument("--all", action="store_true", help="list all active, parallel-ready, waiting, and blocked tasks")
    s.add_argument("--slots", type=int, help="cap number of parallel tasks selected in this wave")
    s = command("Team", "brief", "generate a self-contained task brief")
    s.add_argument("id", metavar="TASK-ID")
    s.add_argument("--role", choices=("engineer", "verifier"), required=True)
    s.add_argument("--max-chars", type=int)
    s = command("Team", "check-scope", "verify changed files stay within a task's owns: patterns")
    s.add_argument("id")
    s.add_argument("--files", nargs="+", help="explicit file paths to check against owns:")
    s.add_argument("--base", help="Git ref to diff against (default: HEAD)")
    s = command("Team", "integrate", "verify scope and integrate a worktree, branch, or staging folder")
    s.add_argument("source", help="Git worktree path, branch/commit ref, or non-Git staging directory")
    s.add_argument("--task", required=True, help="task ID whose owns: patterns govern this integration")
    s.add_argument("--no-merge", action="store_true", help="check scope only without merging or copying")
    s.add_argument("--commit", action="store_true", help="create a Git merge commit instead of squashing (direct mode)")
    s.add_argument("--direct", action="store_true", help="merge directly into main checkout instead of a run integration worktree")
    s.add_argument("--staged", action="store_true", help="force using a run-owned integration worktree even for one task")
    s = command("Team", "land", "land staged work and retire only the safe Chimera integration checkout")
    s.add_argument("--commit", action="store_true", help="fast-forward commit instead of squashing into working tree")
    s.add_argument("--keep-worktrees", action="store_true", help="keep the integration checkout too. Worker checkouts always stay")
    s.add_argument("--abort", action="store_true", help="discard a staged integration run safely without touching main or worker worktrees")
    s = command("Plan", "impact", "affected records, path-matched rules, and suggested playbook sections")
    s.add_argument("id", nargs="?")
    s.add_argument("--action", action="append", default=[], help="match rules for this operation")
    s.add_argument("--resource", action="append", default=[], help="match rules for this resource")
    s.add_argument("--path", nargs="+", help="one or more project-relative file paths")
    s.add_argument("--changed", action="store_true", help="inspect all currently changed/untracked files")
    s.add_argument("--situation", help="describe a mid-task shift to find matching playbook sections")
    command("Records", "validate", "structure of all records (drafts only warn)")
    s = command("Project", "doctor", "check project setup, policy, skill bridges, and record health")
    s.add_argument("--storage", action="store_true", help="also inventory private work sizes without deleting files")
    s = command("Records", "new", "create a record with the next sequential ID (PREFIX-NNN)")
    s.add_argument("type", choices=sorted(TYPES))
    s.add_argument("title")
    s.add_argument("--owns", nargs="+", help="task only: path/glob patterns owned by this task")
    s.add_argument("--depends-on", nargs="+", dest="depends_on", help="task only: prerequisite task IDs")
    s = command("Work", "move",
                "Local: active starts work. Only finish can verify and accept. After authorized handover "
                "and receipt checks, move TASK-ID delivered records an accepted task with delivery.ref "
                "and fresh whole-request evidence. It never deploys or authorizes. "
                "GitHub changes require the protected gate.")
    s.add_argument("id", metavar="TASK-ID")
    s.add_argument("--receipt", type=Path, help="live JSON observation for a delivered artifact")
    s.add_argument("state", metavar="STATE", help=", ".join([*CHAIN, "cancelled"]) + ". Transition rules apply.")
    s = command("Work", "start", "save local requirements before work (accepts 1+ task IDs)")
    s.add_argument("ids", nargs="+")
    s.add_argument("--restart", action="store_true", help="archive the saved baseline and save a fresh one")
    s.add_argument("--reason", help="required with --restart: explain why the baseline changed")
    s = command("Verify", "finish", "verify working files (omit IDs for direct project checks; pass 1+ IDs for a wave)")
    s.add_argument("ids", nargs="*")
    s.add_argument("--reassess", metavar="REASON", help="explain a diagnostic retry after repeated failures")
    s = command("Verify", "observe", "record an actual observation for a manual criterion")
    s.add_argument("id")
    s.add_argument("criterion")
    s.add_argument("result", choices=("pass", "fail"))
    s.add_argument("note", help="what was observed on this revision")
    s.add_argument("--by", help="who performed the trial or supplied the result")
    s.add_argument("--revision", help="tested 12-char or full revision hash from brief/status; rejects if files changed")
    s = command("Project", "gate", "the acceptance gate (authoritative only in protected CI)")
    s.add_argument("--platform", choices=("local", "github"), default="local")
    s.add_argument("--base")
    s.add_argument("--report")
    s.add_argument("--no-checks", action="store_true", help="authority and lifecycle only; skip running checks")
    s.add_argument("--checks-only", action="store_true", help="run trusted policy and task checks only (no token/approval check)")
    s = command("Records", "due", "reviews, outcome measurements and waivers coming due")
    s.add_argument("--days", type=int, default=14)
    command("Project", "codeowners", "print a CODEOWNERS file derived from authority classes")
    s = command("Project", "update", "inspect and maintain project and workstation versions")
    updates = s.add_mutually_exclusive_group()
    updates.add_argument("--mode", choices=("notify", "auto", "pinned"), help="set workstation policy")
    updates.add_argument("--check", action="store_true", help="check for stable releases without installing")
    updates.add_argument("--apply", action="store_true", help="apply an eligible update")
    updates.add_argument("--install", action="store_true", help="install the shared skill from this release")
    updates.add_argument("--recover", action="store_true", help="undo an interrupted shared update")
    s = command("Project", "init", "write a starter chimera.yml and PROJECT.md for a kind of project")
    s.add_argument("--kind", choices=sorted(profiles.KINDS))
    s.add_argument("--bridges", action="store_true", help="add missing agent bridge files without modifying chimera.yml")
    s.add_argument("--recover", action="store_true", help="restore an interrupted upgrade")
    s.add_argument("--dry-run", action="store_true", help="preview --upgrade without writing")
    s.add_argument("--upgrade", action="store_true", help="upgrade .chimera/chimera.py, the engine, and skill files (moving a pre-1.4 engine/ and tools/ layout into .chimera/) while preserving chimera.yml and project records")
    s.add_argument("--workflow", choices=("local", "github"), help="default: local (--solo implies github)")
    s.add_argument("--solo", metavar="LOGIN", help="you work alone with agents; LOGIN is your platform login")
    s.add_argument("--title")
    s.add_argument("--skills-root", default=None)
    s.add_argument("--bootstrap", action="store_true", help="copy .chimera/chimera.py, .chimera/chimera_engine/, and skills into the project")
    s.add_argument("--no-bootstrap", action="store_true", help="do not copy runtime files when initializing from an external install")
    s.add_argument("--force", action="store_true")
    p.description = "Use chimera COMMAND --help for details.\n\n" + "\n".join(
        f"{label:9} {' '.join(names)}" for label, names in groups.items()
    ) + ("\n\ncheck is provisional. move TASK-ID delivered records a handoff, never deploys.\n"
         "clean previews user-requested cleanup. Only protected CI makes gate authoritative.")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:  # legacy consoles (cp1252) must not crash on arrows or dashes in messages
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser(submitting="--submit" in (sys.argv[1:] if argv is None else argv)).parse_args(argv)
    try:
        today = as_date(args.as_of) if args.as_of else None
        root = args.root.resolve()
        from . import install
        if (root / install.PENDING).exists() and not getattr(args, "recover", False):
            raise ChimeraError("unfinished upgrade. Use init --recover from a complete installation")
        if args.command == "update":
            from . import updates
            return updates.run(root, args)
        if args.command in ("new", "plan"):
            from .updates import before_work
            if before_work(root):
                # No mutation or stdin read yet. Execute once under the installed engine.
                cmd = [sys.executable, "-B", str(root / ".chimera/chimera.py")]
                return subprocess.call(cmd + (sys.argv[1:] if argv is None else argv),
                                       env=dict(os.environ, CHIMERA_OFFLINE="1"))
        if args.command == "init":
            return cmd_init(root, args)
        if args.command == "doctor":
            return cmd_doctor(root, today=today, storage=args.storage)
        if args.command == "gate":
            from .gate import run_gate
            if args.no_checks and args.checks_only:
                raise ChimeraError("use at most one of --no-checks and --checks-only")
            platform = get_platform(args.platform, root, args.base)
            result = run_gate(root, platform, args.base, today, run_checks=not args.no_checks, checks_only=args.checks_only)
            print(result.render())
            if args.report:
                Path(args.report).write_text(json.dumps(result.as_dict(), indent=2, default=str), encoding="utf-8")
            return 0 if result.passed else 1
        project = None
        if root.parent.parent.name == "releases":
            from . import candidate
            project = candidate.open_root(root, today)
            if project and args.command in {"plan", "amend", "start", "claim", "review", "witness", "check", "finish", "observe", "wave", "collect"}:
                candidate.guard(project, "verify")
        project = project or Project(root, today=today)
        if args.command == "scratch" and (args.from_task or args.source):
            if not args.release or not args.from_task:
                raise ChimeraError("use scratch --release NAME --from TASK-ID [--source DIR]")
            from . import candidate
            print(candidate.prepare(project, args.release, args.from_task, args.source))
            return 0
        if args.command in {"clean", "scratch"}:
            from . import storage
            return storage.run(project, args)
        if args.command == "reconcile":
            from . import documentation
            return documentation.reconcile(project, args.id)
        if args.command in {"review", "witness"}:
            from . import activity, review
            with reuse_git_mode(project.source):
                if args.command == "review" and not (args.approve or args.reject):
                    return review.run(project, args)
                action = "witness" if args.command == "witness" else "review-" + args.stage
                with activity.operation(project, action, [args.id], args.revision) as event:
                    if action == "witness":
                        event["outcome"] = "incomplete"
                    rc = review.run(project, args)
                    event["outcome"] = ("passed" if action == "witness" else
                                        "approved" if args.approve else "rejected")
                    return rc
        if args.command == "wave":
            with reuse_git_mode(project.source):
                return cmd_wave(project, args)
        if args.command == "collect":
            from . import activity, rolling
            with activity.operation(project, "collect-stage", args.ids) as event:
                rc = rolling.collect_many(project, args.ids)
                event["outcome"] = "stopped" if rc else "collected"
                return rc
        if args.command == "amend":
            from . import planning
            if args.submit:
                from .amendment import submit
                submit(project, args, sys.stdin.read())
            elif args.dry_run or args.revise_test or not args.ids:
                raise ChimeraError("use amend --submit for incremental work or supply fresh task IDs")
            else:
                planning.amend(project, args, sys.stdin.read())
            return 0
        if args.command == "plan":
            from . import planning
            if args.submit:
                from .submission import submit
                submit(project, args, sys.stdin.read())
            elif args.ids:
                planning.plan(project, args, sys.stdin.read())
            else:
                raise ChimeraError("provide task IDs or --submit. See plan --help")
            return 0
        if args.command in {"start", "finish", "observe"}:
            from . import local_work
            if project.policy.workflow != "local":
                raise ChimeraError("this project selects the GitHub workflow in chimera.yml (add workflow: local to opt in to local mode)")
            if args.command == "start":
                return local_work.start_many(project, args.ids, restart=args.restart, reason=args.reason)
            if args.command == "observe":
                from . import activity
                with activity.operation(project, "observe", [args.id], args.revision) as event:
                    rc = local_work.observe(
                        project, args.id, args.criterion, args.result, args.note,
                        by=args.by, tested_revision=args.revision,
                    )
                    event["outcome"] = args.result
                    return rc
            with reuse_git_mode(project.source):
                return local_work.finish_many(project, args.ids, reassess=args.reassess)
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
        elif args.command == "land":
            return cmd_land(project, args)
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
    except KeyboardInterrupt:
        print(f"{args.command} interrupted. Check status before continuing.", file=sys.stderr)
        return 130
    except (ChimeraError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
