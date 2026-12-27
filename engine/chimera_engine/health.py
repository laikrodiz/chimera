"""Read-only project maintenance. No tests, network or background scans."""
from collections import Counter
import os
from pathlib import Path

from . import planning, local_work as work
from .context import closure, render
from .fingerprint import task_checks
from .records import FINISHED, ChimeraError


def breadth(task):
    paths = task.links("owns")
    return any(p in {"*", "**", "**/*"} for p in paths) or sum(
        p.endswith("/**") and p.count("/") == 1 for p in paths
    ) >= 2


def launchers(project):
    """An ignored launcher can silently select a different local toolchain."""
    if project.policy.environment.get("commands") or not project.source.git:
        return
    from .fingerprint import _executable

    candidates = {}
    for key, spec in project.policy.checks.items():
        if cmd := spec.get("command"):
            path = _executable(project.root, cmd)
            if path.is_relative_to(project.root) and path.is_file():
                candidates.setdefault(path.relative_to(project.root).as_posix(), key)
    if candidates:
        visible = set(project.source.files(["."]))
        for path, key in candidates.items():
            if path not in visible:
                yield f"{key}: ignored launcher {path}. Declare its tool version in environment.commands."


def diagnostics(project, *, check_context=True):
    if notice := project.policy.reuse_notice():
        yield notice + " Update chimera.yml during authorized maintenance. Leave locked checks unchanged."
    yield from launchers(project)
    missing = {}
    for key, spec in project.policy.checks.items():
        cmd = spec.get("command", [])
        # Recognize simple interpreter flags without treating inline program text as a path.
        args = [cmd[0]] if cmd else []
        for arg in cmd[1:]:
            if arg in {"-c", "-e", "-m", "--eval"}:
                break
            if not arg.startswith("-"):
                args.append(arg)
                break
        for arg in args:
            if (not arg.startswith("-") and not Path(arg).is_absolute() and "/" in arg
                    and ".." not in Path(arg).parts and not any(c.isspace() for c in arg)
                    and Path(arg).suffix in {".js", ".cjs", ".mjs", ".py", ".sh", ".rb", ".ts", ".ps1"}
                    and not (project.root / arg).is_file()):
                missing[key] = arg
    tasks = [r for r in project.records.values() if r.type == "task"]
    if missing:
        examples = [f"{k} ({v})" for k, v in missing.items()]
        yield (f"{len(missing)} missing check scripts. Repair active checks or move historical definitions "
               "to archived_checks: " + ", ".join(examples[:6]))
        required = sorted(set(project.policy.always).intersection(missing))
        if required:
            yield "Missing scripts required by always: " + ", ".join(required)
        for t in tasks:
            if not check_context and project.record_issues(t):
                continue
            blocked = sorted(set(task_checks(t)).intersection(missing))
            if t.status not in FINISHED and blocked:
                yield f"{t.id}: resolve open check references before archiving: " + ", ".join(blocked)
    finished = {k for t in tasks if t.status in {"accepted", "delivered"} for k in t.links("implements")}
    for task in tasks:
        folder = work.state_dir(project) / task.id
        if task.status in FINISHED:
            if task.status == "accepted" and (folder / "start.json").is_file() and not (folder / "finish.json").is_file():
                yield f"{task.id}: missing local finish evidence"
            continue
        if breadth(task):
            yield f"{task.id}: broad ownership. Check for independently testable outcomes."
        if task.status == "proposed" and finished.intersection(task.links("implements")):
            yield f"{task.id}: proposal shares an implementation with completed work. Check roadmap links."
        if not check_context or (task.is_draft and project.record_issues(task)):
            continue
        text, code = render(project, task.id)
        if code:
            keys = sorted(closure(project, task.id).full, key=lambda k: -len(project.get(k).raw))
            yield f"{task.id}: context · {text.splitlines()[0]} Largest records: " + ", ".join(keys[:3])
    for file in sorted(work.state_dir(project).glob("*/plan.json")):
        key = file.parent.name
        if key not in project.records:
            yield f"{key}: local plan without a task record"
            continue
        if project.get(key).status == "cancelled":
            continue
        try:
            data = planning.saved_plan(file)
            if project.get(key).status in FINISHED:
                if min(data["tasks"]) == key and data.get("review"):
                    for stage in ("plan", "result"):
                        decision = file.with_name(f"review-{stage}.json")
                        if not decision.is_file():
                            yield f"{key}: no {decision.name} on file. Check review status before handoff."
                continue
            if data["tasks"].get(key) != planning.signature(project, project.task(key)):
                yield f"{key}: stale task or governing requirements"
        except (ChimeraError, ValueError, KeyError, TypeError, AttributeError):
            yield f"{key}: inspect incomplete local plan"


def storage(project):
    """Count file sizes without opening payloads or following links."""
    root = project.root / ".chimera/local"
    if root.resolve() != root:
        raise ChimeraError("refusing redirected private storage")
    sizes = Counter()
    for folder, dirs, names in os.walk(root):
        path = Path(folder)
        dirs[:] = [d for d in dirs if not (path / d).is_symlink()]
        for name in names:
            file = path / name
            if file.is_symlink() or not file.is_file():
                continue
            parts = file.relative_to(root).parts
            if len(parts) >= 4 and parts[0] == "work" and parts[2] in {"engineer", "original"}:
                key = "/".join(parts[:3])
                task = project.records.get(parts[1])
                key += " · " + (task.status if task else "unlinked")
            elif parts[0] == "amendments":
                key = "amendment history and retired worker copies"
            elif parts[0] == "scratch":
                key = "managed scratch · " + (parts[1] if len(parts) > 1 else "other")
            elif parts[0] == "recovery":
                key = "worker recovery archives"
            elif parts[0] == "worktrees":
                key = "Git integration checkouts"
            elif parts[0] == "retire":
                key = "pending storage cleanup"
            elif parts[0].startswith("upgrade."):
                key = "upgrade recovery copies"
            elif parts[0] == "work":
                key = "task evidence and plans"
            else:
                key = "other private state"
            sizes[key] += file.stat().st_size
    print(f"Private storage · {sum(sizes.values()):,} bytes · read only")
    for group, size in sizes.most_common():
        print(f"  {size:,} bytes · {group}")
    if (root / "retained-worktrees.json").is_file():
        from .parallel_run import retained_worktrees
        held = retained_worktrees(project.root)
        if held:
            print(f"  {len(held)} kept Git checkouts · .chimera/local/retained-worktrees.json · external paths excluded")
    print("Logical sizes. Keep evidence and originals. Use /chimera-clean to preview safe cleanup.")
