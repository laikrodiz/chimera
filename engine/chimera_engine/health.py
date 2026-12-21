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


def diagnostics(project):
    missing = {}
    for key, spec in project.policy.checks.items():
        cmd = spec.get("command", [])
        for arg in cmd[:2]:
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
        if task.is_draft and project.record_issues(task):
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
    print("Keep evidence and original files. Review any unsaved Engineer work before cleanup.")
