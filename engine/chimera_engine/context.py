"""Task context built from typed relationships.

  constrained_by, governed_by   -> MUST FOLLOW   full text, transitively
  implements, acceptance source -> CONTRACTS     full text
  scoped and global policies    -> MUST FOLLOW   full text
  depends_on                    -> DEPENDENCIES  status and summary
  belongs_to                    -> BACKGROUND    summary only, up the chain
  supports                      -> REFERENCES    title only
  related_to                    -> ON REQUEST    IDs only
  supersedes                    -> resolved to the effective decision; history on request
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .records import ChimeraError, is_text, matching_topics, path_matching_rules, patterns_overlap

MUST_FOLLOW_TYPES = {"rule", "policy", "decision"}


@dataclass
class Closure:
    task: str
    full: list = field(default_factory=list)        # mandatory records, read in full
    background: list = field(default_factory=list)  # belongs_to chain, summaries
    deps: list = field(default_factory=list)
    refs: list = field(default_factory=list)
    on_request: list = field(default_factory=list)
    remaps: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)


def closure(project, task_id):
    task = project.get(task_id)
    c = Closure(task_id)
    selected, queue = {}, [task_id]

    def add(ref, why, *, indirect=False):
        if ref not in project.records:
            c.problems.append(f"{why} references missing record {ref}")
            return
        try:
            resolved = project.resolve(ref)
        except ChimeraError as exc:
            c.problems.append(str(exc))
            return
        record = project.get(resolved)
        # Only an explicitly scoped, indirect leaf can be irrelevant. Never prune its obligations.
        if (indirect and record.type == "decision" and record.links("context_paths") and task.links("owns")
                and not any(record.meta.get(k) for k in ("critical", "risks", "risk_paths", "scope",
                                                         "paths", "constrained_by", "governed_by", "implements"))
                and not patterns_overlap(task.links("owns"), record.links("context_paths"))):
            return
        if resolved != ref:
            c.remaps[ref] = resolved
        if record.type != "task" and not project.effective(record):
            c.problems.append(f"{why} needs {resolved}, which is {record.status} (not in effect)")
            return
        if resolved not in selected:
            selected[resolved] = record
            queue.append(resolved)

    selected[task_id] = task
    for rule, reasons in matching_topics(project, task.links("chimera_actions"), task.links("chimera_resources")):
        add(rule.id, ", ".join(reasons))
    while True:
        while queue:
            record = project.get(queue.pop(0))
            for link in ("constrained_by", "governed_by", "implements"):
                for ref in record.links(link):
                    add(ref, f"{record.id}.{link}", indirect=record.id != task_id)
            if record.type == "task":
                for criterion in record.meta.get("acceptance", []) or []:
                    if isinstance(criterion, dict):
                        for ref in criterion.get("source", []) or []:
                            add(ref, f"{record.id}/{criterion.get('id')}")
        ids = set(selected) | set(c.remaps)
        extra = [r.id for r in project.records.values()
                 if r.type in {"policy", "decision", "rule"} and project.effective(r) and r.id not in selected
                 and ("global" in r.links("scope") or ids.intersection(r.links("scope")))]
        extra = [e for e in extra if project.is_current(project.get(e))]
        # Also auto-include active rule/policy/decision records whose paths: overlap task owns:
        # or any selected component/process paths:.
        scope_pats = []
        for rec in selected.values():
            if rec.type == "task":
                scope_pats.extend(p for p in (rec.meta.get("owns") or []) if is_text(p))
            elif rec.type in {"component", "process"}:
                scope_pats.extend(p for p in (rec.meta.get("paths") or []) if is_text(p))
        for rec, _ in path_matching_rules(project, scope_pats, is_patterns=True):
            if rec.id not in selected and rec.id not in extra:
                extra.append(rec.id)
        if not extra:
            break
        for e in extra:
            add(e, "scope")

    order = {"policy": 0, "rule": 1, "decision": 2}
    c.full = sorted((i for i in selected if i != task_id),
                    key=lambda i: (order.get(selected[i].type, 3), i))
    seen = set(selected)
    for i in [task_id] + c.full:
        node = selected[i]
        for parent in node.links("belongs_to"):
            chain = [parent]
            while chain:
                p = chain.pop()
                if p in seen or p not in project.records:
                    continue
                seen.add(p)
                c.background.append(p)
                chain.extend(project.get(p).links("belongs_to"))
    c.deps = task.links("depends_on")
    c.refs = sorted({s for i in selected for s in selected[i].links("supports")} - seen)
    c.on_request = sorted({s for i in selected for s in selected[i].links("related_to")} - seen - set(c.refs))
    return c


def render(project, task_id, max_chars=None, *, shown=None, submitted=False):
    """Return (text, exit_code). Mandatory content is never truncated: it fails instead."""
    c = closure(project, task_id)
    task = project.get(task_id)
    if c.problems:
        return "CONTEXT INCOMPLETE — resolve before acting:\n" + "\n".join(f"- {p}" for p in c.problems) + "\n", 2
    must = [i for i in c.full if project.get(i).type in MUST_FOLLOW_TYPES]
    contracts = [i for i in c.full if i not in must]
    out = [f"# Context for {task_id}: {task.meta.get('title', '')}",
           f"Mode: {task.meta.get('mode', 'standard')} · status: {task.status} · as of {project.today}"]
    routes = task.meta.get("skills") or []
    if routes:
        from .policy import ROUTE_RE
        out.append("\n## Your route")
        for route in routes:
            if not isinstance(route, str) or not ROUTE_RE.fullmatch(route):
                continue
            resolved = project.policy.resolve_skill(project.root, route)
            if resolved.get("error"):
                out.append(f"- {route}: {resolved['error']}")
            elif resolved["kind"] == "section":
                rel = os.path.relpath(resolved["path"], project.root)
                out.append(f'- {route}: read {rel} (common guidance and section "## {resolved["section"]}")')
            else:
                leaf = os.path.relpath(resolved["path"], project.root)
                if resolved.get("router"):
                    router = os.path.relpath(resolved["router"], project.root)
                    out.append(f"- {route}: read {router} then {leaf}")
                else:
                    out.append(f"- {route}: read {leaf}")
    if c.remaps:
        out.append("\nReferences resolved to the record in effect: " +
                   ", ".join(f"{a} → {b}" for a, b in sorted(c.remaps.items())))
    task_index = len(out)
    out.append(f"\n## Task (full)\n{task.raw.strip()}")
    # Always check the full standalone size, even if a plan printed this record earlier.
    repeats = {}
    for heading, ids in (("Must follow", must), ("Contracts you implement", contracts)):
        if ids:
            out.append(f"\n## {heading} (full text)")
        for key in ids:
            record = project.get(key)
            if shown is not None and key in shown:
                repeats[len(out)] = f"- {key} (full text above under {shown[key]})"
            out.append(f"\n### {key} — {record.path}\n{record.raw.strip()}")
    mandatory = "\n".join(out)
    budget = max_chars or project.policy.max_chars
    if len(mandatory) > budget:
        lines = [f"CONTEXT OVERFLOW: mandatory content is {len(mandatory)} characters; budget is {budget}.",
                 "Nothing was cut. Split the task, or rerun with a larger --max-chars. Mandatory records:"]
        lines += [f"- {i}: {project.get(i).path}" for i in [task_id] + c.full]
        return "\n".join(lines) + "\n", 2
    extra = []
    if c.deps:
        extra.append("\n## Dependencies")
        extra += [f"- {d} [{project.get(d).status}]: {project.get(d).summary}" for d in c.deps if d in project.records]
    if c.background:
        extra.append("\n## Background (summaries; `show ID` for more)")
        extra += [f"- {b} ({project.get(b).type}): {project.get(b).summary}" for b in c.background]
    if c.refs:
        extra.append("\n## References")
        extra += [f"- {r}: {project.get(r).meta.get('title', '')}" for r in c.refs if r in project.records]
    if c.on_request:
        extra.append("\nOn request: " + ", ".join(c.on_request))
    if shown is not None:
        for key in c.full:
            shown.setdefault(key, task_id)
        for index, reference in repeats.items():
            out[index] = reference
    if submitted:
        # Only the submitter already has the exact task body. Preserve the mapping
        # and all normalized decisions. The independent brief always has the body.
        summary = [f"{task_id} · {task.meta['owner']} · " + ", ".join(task.links("owns"))]
        if isinstance(delivery := task.meta.get("delivery"), dict) and is_text(delivery.get("ref")):
            summary.append(f"Delivery reference: {delivery['ref']} (no permission granted)")
        if task.links("depends_on"):
            summary.append("after " + ", ".join(task.links("depends_on")))
        for c in task.meta["acceptance"]:
            detail = c.get("check") or "manual " + str(c.get("role", "verifier"))
            lines = ",".join(map(str, c.get("lines", [])))
            summary.append(f"{c['id']} [{lines}] {detail} · {c['expect']}")
        out[task_index] = "\n".join(summary)
    text = "\n".join(out) if submitted or repeats else mandatory
    dropped = 0
    for line in extra:
        if len(text) + len(line) + 1 > budget:
            dropped += 1
            continue
        text += "\n" + line
    if dropped:
        text += f"\n\n({dropped} optional lines omitted to fit the budget; nothing mandatory was cut.)"
    return text + "\n", 0
