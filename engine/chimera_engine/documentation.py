"""Use the same path links for task boundaries and documentation evidence."""

import json
import sys

from . import local_work as work
from .records import ChimeraError, digest, is_text, matches, matches_owns, patterns_overlap


def components(project):
    return [r for r in project.records.values() if r.type == "component" and project.is_current(r)]


def unmapped(project, names, patterns):
    if not patterns:
        return []
    mapped = [p for r in components(project) for p in r.links("paths")]
    return sorted(p for p in names if matches_owns(p, patterns) and not matches(p, mapped))


def scope_changes(project):
    """Report concrete new matches during manual and automatic upgrades."""
    from fnmatch import fnmatchcase
    from .records import match

    def patterns(obj):
        if isinstance(obj, dict):
            for value in obj.values():
                yield from patterns(value)
        elif isinstance(obj, list):
            for item in obj:
                yield from patterns(item)
        elif isinstance(obj, str) and "**/" in obj:
            yield obj

    groups = set(patterns(project.policy.data))
    for record in project.records.values():
        for key in ("paths", "owns", "risk_paths", "acceptance"):
            groups.update(patterns(record.meta.get(key)))
    if groups:
        paths = project.source.files(["."])
        for pattern in sorted(groups):
            added = [p for p in paths if match(p, pattern) and not fnmatchcase(p, pattern)]
            if added:
                yield f"Review {pattern}: **/ now also matches " + ", ".join(added[:4])


def diagnostics(project):
    yield from scope_changes(project)
    for r in project.records.values():
        if r.type not in {"policy", "rule", "decision"} or len(r.links("risks")) < 2:
            continue
        try:
            if project.is_current(r) and ("global" in r.links("scope") or any("*" in p for p in r.links("paths"))):
                yield f"{r.id}: all listed risks apply across this scope. Check whether risk_paths fits the policy."
        except ChimeraError:
            continue  # issues() already reports invalid lineages.
    records = components(project)
    patterns = project.policy.component_paths
    if not records and not patterns:
        return
    files = set(project.source.files(["."]))
    for record in records:
        for pattern in record.links("paths"):
            if not any(matches(name, [pattern]) for name in files):
                yield f"{record.id}: component path matches no files: {pattern}"
    if not patterns and project.policy.code_requires_command_check:
        patterns = [p for spec in project.policy.checks.values() for p in spec.get("covers", [])
                    if p not in {"*", "**"}]
        files -= work.test_paths(project.policy, files)
    missing = unmapped(project, files, patterns)
    if missing:
        from collections import Counter
        areas = Counter("/".join(p.split("/")[:2]) for p in missing)
        examples = [next(p for p in missing if "/".join(p.split("/")[:2]) == key)
                    for key, _ in areas.most_common(5)]
        yield f"{len(missing)} files without a component path: " + ", ".join(examples)


def path_changes(project, before, files, changed):
    """Only deletions in this task can retire a previously populated path."""
    removed = (changed & before.keys()) - files.keys()
    if removed:
        for record in components(project):
            for pattern in record.links("paths"):
                if any(matches(p, [pattern]) for p in removed) and not any(matches(p, [pattern]) for p in files):
                    yield f"{record.id}: component path lost its last file: {pattern}. Update or remove the path."


def new_unmapped(project, before, files, changed):
    policy = project.policy
    if policy.component_paths or not policy.code_requires_command_check or not components(project):
        return []
    added = (changed & files.keys()) - before.keys()
    patterns = [p for spec in policy.checks.values() for p in spec.get("covers", []) if p not in {"*", "**"}]
    return unmapped(project, added - work.test_paths(policy, added), patterns)


def snapshot(project, tasks):
    owned = [p for task in tasks for p in task.links("owns")]
    records = {}
    for record in project.records.values():
        if record.type not in {"component", "process", "feature", "capability"} or not project.is_current(record):
            continue
        paths = record.links("paths")
        if not paths or not patterns_overlap(paths, owned):
            continue
        add(records, record, paths)
        for key in record.links("implements"):
            linked = project.get(project.resolve(key)) if key in project.records else None
            if linked and linked.type in {"feature", "capability"} and project.is_current(linked):
                add(records, linked, paths)
    return records


def add(records, record, paths):
    item = records.setdefault(
        record.id, dict(type=record.type, paths=[], text=digest([record.summary, record.body.strip()]))
    )
    item["paths"] = sorted(set(item["paths"]) | set(paths))
    item["original"] = f"{record.summary}\n{record.body.strip()}"


def changes(before, descriptions, project):
    """Bounded excerpts only. The exact source remains in the private plan and current record."""
    from difflib import unified_diff
    from itertools import islice
    from os.path import commonprefix

    from .verify import redact
    for key, text in descriptions.items():
        old = before.get(key, {})
        record = project.get(key)
        if old.get("text") == text:
            continue
        label = f"{key} ({record.path})"
        if "original" not in old:
            if not old:
                yield label + " · newly linked record"
            continue
        after = f"{record.summary}\n{record.body.strip()}"
        diff = unified_diff(old["original"].splitlines(), after.splitlines(), n=0, lineterm="")
        lines = (s for s in islice(diff, 2, None) if s.startswith(("-", "+")))
        excerpt = redact("\n".join(lines))
        if len(excerpt) > 480:
            # A small change late in a long paragraph must survive truncation.
            a, b = redact(old["original"]), redact(after)
            pos = max(0, len(commonprefix([a, b])) - 70)
            excerpt = f"-…{a[pos:pos+210]}\n+…{b[pos:pos+210]}\n[compare full record with plan.json]"
        yield label + "\n" + excerpt


def hits(before, now, changed):
    affected = {}
    for records in (before, now):
        for key, entry in records.items():
            found = {name for name in changed if matches(name, entry["paths"])}
            if found:
                affected.setdefault(key, set()).update(found)
    return affected


def boundaries(tasks, routes, before, now, paths):
    if not {"feature", "product"}.intersection(routes):
        return
    found = {
        key: files
        for key, files in hits(before, now, paths).items()
        if (before.get(key) or now[key])["type"] in {"feature", "capability"}
    }
    owners = {
        key: {t.id for t in tasks if any(matches_owns(p, t.links("owns")) for p in files)}
        for key, files in found.items()
    }
    for key, paths in found.items():
        for other, more in found.items():
            if paths.isdisjoint(more) and not owners[key] - owners[other]:
                raise ChimeraError(
                    f"{key} and {other} cover separate outcomes. Please split into distinct checked tasks."
                )


def evidence(project, task, files, changed, plan, reasons=None):
    before = plan["documents"]
    now = snapshot(project, [task])
    affected = hits(before, now, changed)
    previous = [p for entry in before.values() if entry["type"] == "component" for p in entry["paths"]]
    lost = unmapped(project, set(changed).intersection(files), previous)
    if lost:
        raise ChimeraError("restore component path coverage for: " + ", ".join(lost[:5]))
    descriptions = {}
    missing = []
    for key in sorted(affected):
        record = project.records.get(key)
        if not record or not project.is_current(record):
            raise ChimeraError(f"affected record {key} removed or retired. Amend the plan")
        text = digest([record.summary, record.body.strip()])
        descriptions[key] = text
        if key in before and text == before[key]["text"]:
            missing.append(key)
    revision = digest([descriptions, {p: files.get(p) for paths in affected.values() for p in paths}])
    path = work.state_dir(project) / task.id / "reasons.json"
    if reasons is not None:
        if (
            not isinstance(reasons, dict)
            or set(reasons) != set(missing)
            or not all(is_text(v) for v in reasons.values())
        ):
            if not missing:
                raise ChimeraError("No unchanged affected records need reasons. Skip reconcile. Nothing was saved.")
            raise ChimeraError("give specific reasons for exactly these records: " + ", ".join(missing))
        work.save(path, dict(revision=revision, reasons=reasons))
    saved = work.load(path) if path.exists() else {}
    valid = saved.get("reasons", {}) if saved.get("revision") == revision else {}
    proof = dict(descriptions=descriptions, reasons=valid)
    if edits := list(changes(before, descriptions, project)):
        proof["changes"] = edits
    return proof, [k for k in missing if k not in valid]


def reconcile(project, tid):
    from . import planning

    task = project.task(tid)
    plan = planning.checked(project, tid)
    if project.policy.workflow != "local" or not plan or "documents" not in plan:
        raise ChimeraError("reconcile needs a 1.7 local plan")
    files = work.working_files(project)
    path = work.state_dir(project) / task.id / "start.json"
    if not path.is_file():
        raise ChimeraError(f"missing start for {task.id}. Use start before task work.")
    changed, _, _ = work._changes_since_start(project, task, files, work.load(path))
    evidence(project, task, files, changed, plan, json.load(sys.stdin))
    print("Recorded reasons for " + tid)
    return 0
