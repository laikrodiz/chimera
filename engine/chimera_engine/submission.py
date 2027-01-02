"""Expand a local submission into ordinary task records. The normal planner owns validation."""
from pathlib import Path

import yaml

from . import planning, local_work as work
from .records import ChimeraError, Project, is_text, load_yaml, parse, record_folder

TASK_FIELDS = {"outcome", "title", "summary", "owner", "owns", "out_of_scope", "depends_on", "mode", "acceptance",
         "implements", "constrained_by", "governed_by", "belongs_to", "related_to", "supports", "skills",
         "chimera_actions", "chimera_resources"}
CRITERION_FIELDS = {"source", "check", "lines", "expect", "proves", "sensitivity", "method", "role", "evidence", "covers", "improve"}


def fields(value, allowed, where):
    if not isinstance(value, dict):
        raise ChimeraError(f"{where} must be a mapping")
    if extra := value.keys() - allowed:
        raise ChimeraError(f"{where}: unknown or conflicting fields: " + ", ".join(sorted(map(str, extra))))
    return dict(value)


def expand(item, tid, ids, one_line):
    # Only new tasks can declare a target here. The planner validates all
    # destinations, including those in existing task records.
    allowed = TASK_FIELDS | {"delivery"}
    task = fields(item, allowed | CRITERION_FIELDS, tid)
    outcome = task.get("outcome")
    if not is_text(outcome):
        raise ChimeraError(f"{tid}: provide an observable outcome")
    if not is_text(task.get("owner", "Lead")):
        raise ChimeraError(f"{tid}: provide an owner")
    if "depends_on" in task:
        deps = task["depends_on"]
        if not isinstance(deps, list):
            raise ChimeraError(f"{tid}: depends_on needs a list of IDs or task numbers")
        task["depends_on"] = deps = list(deps)
        for i, value in enumerate(deps):
            if type(value) is int and 1 <= value <= len(ids):
                deps[i] = ids[value - 1]
            elif not is_text(value):
                raise ChimeraError(f"{tid}: invalid dependency {value!r}")
    if "out_of_scope" in task and (not isinstance(task["out_of_scope"], list)
                                   or not all(is_text(v) for v in task["out_of_scope"])):
        raise ChimeraError(f"{tid}: out_of_scope must be a list of exclusions")
    source = task.pop("source", [])
    if "acceptance" in task:
        fields(task, allowed, tid)
        criteria = task.pop("acceptance")
        if not isinstance(criteria, list) or not criteria:
            raise ChimeraError(f"{tid}: acceptance needs at least one criterion")
    else:
        criteria = [{k: task.pop(k) for k in list(task) if k in CRITERION_FIELDS}]
    ac = []
    for i, raw in enumerate(criteria, 1):
        c = fields(raw, CRITERION_FIELDS | {"id"}, f"{tid}/AC-{i}")
        c.setdefault("source", source)
        c.setdefault("method", "automated")
        if c["method"] == "manual" and ("check" in c or "sensitivity" in c):
            raise ChimeraError(f"{tid}/AC-{i}: separate manual observations from automated checks")
        if len(criteria) == 1:
            c.setdefault("expect", outcome)
            if one_line and len(ids) == 1:
                c.setdefault("lines", [1])
        ac.append({"id": f"AC-{i}", **c})
    return {"id": tid, "type": "task", "title": outcome, "summary": outcome,
            "owner": "Lead", "status": "proposed", "mode": "standard", **task, "acceptance": ac}


def publish(project, tasks, data):
    """Exclusive creation only, after planning. Preserve any pre-existing work."""
    created = []
    try:
        for task in tasks:
            path = project.root / task.path
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as file:
                created.append(path)
                file.write(task.raw)
        # Reject ignored or unindexed records instead of leaving an unusable plan.
        visible = Project(project.root, today=project.today)
        for task in tasks:
            if task.id not in visible.records or visible.get(task.id).raw != task.raw:
                raise ChimeraError(f"task not visible at {task.path}. Check knowledge_dirs and ignore rules")
            path = planning.path(project, task.id)
            work.save(path, data, first=True)
            created.append(path)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def check_request_text(text):
    # YAML normally folds physical lines. Each request line is a separate obligation.
    for key, node in yaml.compose(text, Loader=yaml.SafeLoader).value:
        if key.value == "request" and node.style != "|" and node.start_mark.line != node.end_mark.line:
            raise ChimeraError("use a literal block (request: |) for multiline requests to preserve each line")
    if "#" not in text:
        return
    # The scanner skips comments except on block headers. Preserve quoted and literal #.
    end = 0
    for token in yaml.scan(text):
        start = token.start_mark.index
        header = ""
        if isinstance(token, yaml.tokens.ScalarToken) and token.style in ("|", ">"):
            header = text[start:token.end_mark.index].splitlines()[0]
        if "#" in text[end:start] or "#" in header:
            raise ChimeraError("submission contains a YAML comment. Quote text containing # or use a literal block.")
        end = token.end_mark.index


def payload(text):
    spec = fields(load_yaml(text, "submission"), {"request", "tasks"}, "submission")
    request, tasks = spec.get("request"), spec.get("tasks")
    if not is_text(request) or not isinstance(tasks, list) or not tasks:
        raise ChimeraError("provide request text and a nonempty tasks list. See plan --help")
    check_request_text(text)
    return request, tasks


def create_tasks(project, tasks, one_line):
    from .cli import _slugify, new_id

    folder = Path(record_folder("task", project.policy))
    target = project.root / folder
    if target.resolve() != target:
        raise ChimeraError("refusing a redirected task directory")
    taken = set(project.records)
    taken.update(p.name for p in work.state_dir(project).glob("TASK-*"))
    ids = []
    for _ in tasks:
        tid = new_id("task", taken, project.root, folder)
        taken.add(tid)
        ids.append(tid)
    for tid, item in zip(ids, tasks):
        meta = expand(item, tid, ids, one_line)
        if not is_text(meta["title"]):
            raise ChimeraError(f"{tid}: provide a title")
        slug = _slugify(meta["title"])
        path = folder / (f"{tid}-{slug}.md" if slug else f"{tid}.md")
        raw = "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n"
        project.records[tid] = parse(path.as_posix(), raw)
    return ids


def submit(project, args, text):
    from .cli import _id_lock

    if args.ids or project.policy.workflow != "local":
        raise ChimeraError("plan --submit requires local mode and no existing task IDs")
    request, tasks = payload(text)
    one_line = sum(bool(line.strip()) for line in request.splitlines()) == 1
    with _id_lock(project.root):
        project = Project(project.root, today=project.today)
        args.ids = create_tasks(project, tasks, one_line)
        planning.plan(project, args, request, publish=publish)
