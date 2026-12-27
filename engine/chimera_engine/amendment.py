"""Revise a local request in place. Preserve original deliverables and their baselines."""

from __future__ import annotations

from contextlib import ExitStack, nullcontext

import yaml

from . import local_work as work, parallel_run, planning, review, submission
from .fingerprint import request_checks, task_checks
from .context import closure
from .records import FRONT, ChimeraError, Project, digest, is_text, parse, patterns_overlap, replace_field


def _lines(old, numbers, correction):
    """Replacement lines occupy the original slots. Only new obligations append."""
    lines = old["request"].copy()
    new = [s for s in correction.splitlines() if s.strip()]
    if (
        len(numbers) != len(set(numbers))
        or len(new) < len(numbers)
        or any(i < 1 or i > len(lines) for i in numbers)
    ):
        raise ChimeraError("supply one correction per distinct current --supersede line, then any additions")
    for number, text in zip(numbers, new):
        if lines[number - 1].strip() == text.strip():
            raise ChimeraError(f"line {number} is unchanged")
        lines[number - 1] = text
    return lines + new[len(numbers) :]


def _record(task, meta):
    """Update edited YAML fields while preserving unrelated metadata and the Markdown body."""
    front = FRONT.match(task.raw)
    header = front.group(1)
    changes = {k: v for k, v in meta.items() if v != task.meta.get(k)}
    document = yaml.compose(header, Loader=yaml.SafeLoader)
    if document.flow_style:
        raise ChimeraError(f"{task.id}: use block YAML for task front matter")
    for key, value in reversed(document.value):
        name = key.value
        if name in changes:
            text = yaml.safe_dump({name: changes.pop(name)}, sort_keys=False, allow_unicode=True).rstrip()
            end = len(header[: value.end_mark.index].rstrip())
            header = header[: key.start_mark.index] + text + header[end:]
    if changes:
        header += "\n" + yaml.safe_dump(changes, sort_keys=False, allow_unicode=True).rstrip()
    revised = parse(task.path, task.raw[: front.start(1)] + header + task.raw[front.end(1) :])
    if revised.meta != meta or revised.body != task.body:
        raise ChimeraError(f"{task.id}: could not preserve the task's other fields")
    return revised


def _revise(task, item, numbers, changed_lines):
    """Patch criteria by ID. Omitted criteria, obligations and task metadata survive."""
    patch = submission.fields(
        item,
        (submission.TASK_FIELDS - {"owner", "owns", "out_of_scope", "depends_on"})
        | submission.CRITERION_FIELDS
        | {"id"},
        task.id,
    )
    previous = task.meta
    if "acceptance" in item and not item["acceptance"]:
        raise ChimeraError(f"{task.id}: provide a nonempty criterion patch")
    for name in ("skills", "implements", "constrained_by", "governed_by", "chimera_actions", "chimera_resources"):
        if name in patch and (
            not isinstance(patch[name], list) or not all(k in patch[name] for k in task.links(name))
        ):
            raise ChimeraError(f"{task.id}: retain existing {name}")
    criteria = {c["id"]: c for c in previous["acceptance"]}
    short = {k: patch.pop(k) for k in list(patch) if k in submission.CRITERION_FIELDS}
    if short and ("acceptance" in patch or len(criteria) != 1):
        raise ChimeraError(f"{task.id}: use acceptance with explicit criterion IDs")
    edits = patch.pop("acceptance", [short] if short else [])
    if not isinstance(edits, list):
        raise ChimeraError(f"{task.id}: acceptance must be a list")
    seen = set()
    for change in edits:
        c = submission.fields(change, submission.CRITERION_FIELDS | {"id"}, task.id)
        key = c.get("id", next(iter(criteria)) if len(criteria) == 1 else None)
        if not is_text(key) or key in seen or not c.keys() - {"id"}:
            raise ChimeraError(f"{task.id}: provide distinct criterion IDs")
        seen.add(key)
        before = criteria.get(key, {})
        updated = {"id": key, "method": "automated", **before, **c}
        for field in ("lines", "proves", "source", "evidence", "covers"):
            values = updated.get(field, [])
            valid = (lambda n: type(n) is int) if field == "lines" else is_text
            if (
                not isinstance(values, list)
                or not all(map(valid, values))
                or not all(v in values for v in before.get(field, []))
            ):
                raise ChimeraError(f"{task.id}/{key}: supply a list and retain existing {field}")
        if (
            before
            and not changed_lines.intersection(updated.get("lines", []))
            and any(updated.get(k) != before.get(k) for k in ("expect", "check", "sensitivity"))
        ):
            raise ChimeraError(f"{task.id}/{key}: preserve unrelated criteria or map the changed line")
        if updated["method"] == "manual" and ("check" in c or "sensitivity" in c):
            raise ChimeraError(f"{task.id}/{key}: separate manual observations from automated checks")
        if before and (
            updated["method"] != before["method"]
            or updated.get("role") != before.get("role")
            or (before.get("sensitivity") and not updated.get("sensitivity"))
        ):
            raise ChimeraError(f"{task.id}/{key}: retain the verification method, authority and sensitivity")
        criteria[key] = updated
    if "outcome" in patch:
        for field in ("summary", "title"):
            if previous.get(field) == previous["outcome"]:
                patch.setdefault(field, patch["outcome"])
        if len(criteria) == 1:
            c = next(iter(criteria.values()))
            if c["expect"] == previous["outcome"] and changed_lines.intersection(c.get("lines", [])):
                criteria[c["id"]] = dict(c, expect=patch["outcome"])
    for number in numbers:
        owners = [c for c in previous["acceptance"] if number in c.get("lines", [])]
        if owners and all(criteria[c["id"]]["expect"] == c["expect"] for c in owners):
            raise ChimeraError(f"{task.id}: update expect for the correction on line {number}")
    if previous.get("mode") == "rigorous" and patch.get("mode", "rigorous") != "rigorous":
        raise ChimeraError(f"{task.id}: cannot lower rigor")
    meta = dict(previous, **patch, acceptance=list(criteria.values()))
    revised = _record(task, meta)
    if revised.contract() == task.contract() and revised.links("skills") == task.links("skills"):
        raise ChimeraError(f"{task.id}: revise the actual outcome or acceptance criteria")
    return revised


def _affected(project, ids, direct):
    """Expand through dependents, shared interfaces and overlapping evidence boundaries."""
    writes, reads, related, resources = {}, {}, {}, {}
    for tid in ids:
        task = project.task(tid)
        writes[tid] = task.links("owns") + work._task_extra_patterns(task)
        reads[tid] = list(writes[tid])
        for name in task_checks(task):
            reads[tid].extend(project.policy.checks.get(name, {}).get("covers") or [])
        related[tid] = set(task.links("related_to") + task.links("supports"))
        resources[tid] = set(task.links("chimera_resources"))
        for ref in closure(project, tid).full:
            rec = project.get(ref)
            if rec.type in {"component", "process"}:
                reads[tid].extend(rec.links("paths"))
    affected = set(direct)
    queue = list(direct)
    while queue:
        changed = queue.pop()
        for tid in ids:
            if tid in affected:
                continue
            if (
                changed in project.task(tid).links("depends_on")
                or changed in related[tid]
                or tid in related[changed]
                or resources[tid] & resources[changed]
                or patterns_overlap(writes[changed], reads[tid])
            ):
                affected.add(tid)
                queue.append(tid)
    return affected


def reviewable(project, data):
    """Existing starts may predate the new plan. No early edits to its affected scope."""
    decision = review.location(project, data, "plan")
    previous = work.load(decision) if decision.exists() else {}
    if previous.get("approved") and previous.get("revision") == digest(data):
        raise ChimeraError("plan review closed when work started")
    files = work.working_files(project)
    for tid, expected in data["continuation"].items():
        if digest(planning.scope(project, project.task(tid), files)) != expected:
            raise ChimeraError(f"{tid} changed while awaiting plan review. Restore the amendment inputs.")
    if planning.review_inputs(project, files) != data["review_inputs"]:
        raise ChimeraError("tests changed while awaiting plan review. Restore the amendment inputs.")


def describe(entry):
    if entry.get("upgraded"):
        print("Recheck after a verified Chimera upgrade: " + " ".join(entry["upgraded"]))
    for label, field in (("Revise", "revised"), ("Add", "added"), ("Recheck", "recheck"), ("Keep", "kept")):
        if entry[field]:
            print(f"{label}: " + " ".join(entry[field]))
    if entry["kept"]:
        print("Kept work stays in place. Checks that can read changed records will run again.")


def _publish(project, tasks, data, old, affected, starts, files):
    """Move superseded metadata into history. Roll back each write if publication fails."""
    archive = work.state_dir(project).parent / "amendments" / min(old["tasks"]) / digest(old)
    lead = planning.path(project, min(old["tasks"])).parent
    if work.working_files(project) != files:
        raise ChimeraError("project changed during amendment. Check the current inputs and retry")
    if archive.resolve() != archive:
        raise ChimeraError("refusing a redirected amendment archive")
    revision = digest(data)
    with ExitStack() as undo:

        def preserve(path):
            if path.resolve() != path:
                raise ChimeraError(f"refusing a redirected amendment path: {path}")
            if path.exists():
                dest = archive / path.relative_to(project.root)
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() or dest.resolve() != dest:
                    raise ChimeraError(f"prior amendment archive already exists: {dest}")
                path.rename(dest)
                undo.callback(dest.replace, path)
            else:
                undo.callback(path.unlink, missing_ok=True)

        for name in ("request.json", "review-plan.json", "review-result.json", "witness.json"):
            preserve(lead / name)
        for task in tasks:
            tid = task.id
            path = planning.path(project, tid)
            folder = path.parent
            record = project.root / task.path
            new = tid not in old["tasks"]
            if new and (record.exists() or path.exists()):
                raise ChimeraError(f"{tid}: task already exists")
            if new or record.read_text(encoding="utf-8") != task.raw:
                record.parent.mkdir(parents=True, exist_ok=True)
                preserve(record)
                with record.open("x", encoding="utf-8") as handle:
                    handle.write(task.raw)
            if tid in affected:
                for name in (
                    "finish.json",
                    "observations",
                    "reasons.json",
                    "verifier-brief.json",
                    "wave.json",
                    "workspace.json",
                    "engineer",
                ):
                    preserve(folder / name)
            if tid in starts:
                saved = starts[tid]
                if tid in affected:
                    # Do not adopt current deliverables as the original files or regression fixture.
                    current = work.baseline(project, task, files)
                    for key in ("contract", "records", "checks", "tests"):
                        saved[key] = current[key]
                saved["plan"] = revision
                preserve(folder / "start.json")
                work.save_start(folder / "start.json", saved, first=True)
            preserve(path)
            work.save(path, data, first=True)
        visible = Project(project.root, today=project.today)
        for task in tasks:
            if visible.task(task.id).raw != task.raw:
                raise ChimeraError(f"{task.id}: task is not visible after amendment")
        planning.checked(visible, tasks[0].id, together=[t.id for t in tasks[1:]], inspecting=True)
        undo.pop_all()
    print("Prior records and any retired worker copies: " + archive.relative_to(project.root).as_posix())


def submit(project, args, text):
    from .cli import _id_lock

    if args.ids or not is_text(args.reason) or project.policy.workflow != "local":
        raise ChimeraError("amend --submit needs local mode, a reason and only the current plan ID")
    correction, edits = submission.payload(text)
    with nullcontext() if args.dry_run else _id_lock(project.root):
        _apply(Project(project.root, today=project.today), args, correction, edits)


def _apply(project, args, correction, edits):
    old = planning.saved_plan(planning.path(project, project.task(args.previous).id))
    ids = list(old["tasks"])
    governing = set()
    planning.checked(project, args.previous, together=ids, inspecting=True, governing=governing)
    lines = _lines(old, args.supersede, correction)
    files = work.working_files(project)
    run = parallel_run.load_run(project.root)
    if run and run.get("status") != "landed" and set(ids).intersection(run.get("tasks", {})):
        raise ChimeraError("resolve the staged integration before amending")
    pending = set(governing)
    if "continuation" in old and old["review"]:
        decision = review.location(project, old, "plan")
        previous = work.load(decision) if decision.exists() else {}
        if not previous.get("approved") or previous.get("revision") != digest(old):
            reviewable(project, old)
            pending.update(old["continuation"])
    previous_tests = old.get("review_inputs", {})
    revised = {p for p, h in previous_tests.items() if files.get(p) != h}
    if revised != set(args.revise_test) or revised - files.keys():
        raise ChimeraError(
            "restore changed tests or explicitly name each edited test with --revise-test PATH: "
            + ", ".join(sorted(revised))
        )
    from . import install

    checker = work._checker_files(project, files)
    upgraded = set()
    starts, owners = {}, set()
    issues = project.issues()
    numbers = set(args.supersede)
    for tid in ids:
        task = project.task(tid)
        if task.status in {"cancelled", "delivered"}:
            raise ChimeraError(f"{tid}: cannot amend closed work")
        if any(numbers.intersection(c.get("lines", [])) for c in task.meta["acceptance"]):
            owners.add(tid)
        path = planning.path(project, tid).with_name("start.json")
        if path.exists():
            starts[tid] = work.load(path)
            saved = starts[tid]
            frozen = saved.get("checker_files")
            if frozen is None:
                frozen = work._checker_files(project, saved["files"])
            if frozen.get(install.MANIFEST) != checker.get(install.MANIFEST):
                if (
                    task.status != "accepted"
                    or not planning.has_receipt(project, old)
                    or not install.verified_upgrade(project.root, frozen, checker)
                ):
                    raise ChimeraError(
                        f"{tid}: cannot match checker changes to a completed upgrade. "
                        "Check doctor and the upgrade backup before amending."
                    )
                saved["checker_files"] = checker
                upgraded.add(tid)
            tests = {p: h for p, h in saved["tests"].items() if p not in revised}
            records = saved["records"].copy()
            if tid in governing:
                for key, raw in saved["records"].items():
                    if project.get(key).raw == raw and project.resolve(key) != key:
                        del records[key]  # The unchanged source is still available through its successor.
            errors = work.compare_start(
                dict(saved, tests=tests, records=records), work.baseline(project, task, files)
            )
            if errors:
                raise ChimeraError(f"{tid}: " + "\n".join(errors))
            if task.status == "accepted" and not work.finish_status(project, task, files=files, issues=issues)[1]:
                pending.add(tid)
        elif task.status in {"proposed", "ready"}:
            planning.check_unstarted(project, tid, old, files)
        else:
            raise ChimeraError(f"{tid}: missing original start")
    # checked() validated the original definitions. An inherited command can be
    # locked without a reuse decision on plans from before 2.11.1.
    locked_checks = request_checks(project.policy, (project.task(tid) for tid in ids), old["integration"])
    changes, additions = set(), []
    changed_lines = numbers.union(range(len(old["request"]) + 1, len(lines) + 1))
    for item in edits:
        if not isinstance(item, dict):
            raise ChimeraError("each changed task must be a mapping")
        if "id" not in item:
            additions.append(item)
            continue
        tid = item["id"]
        if not is_text(tid) or tid not in ids or tid in changes:
            raise ChimeraError("give each changed task ID once, from the current plan")
        project.records[tid] = _revise(project.task(tid), item, numbers, changed_lines)
        if issues := project.record_issues(project.task(tid)):
            raise ChimeraError(f"{tid}: " + ", ".join(issues))
        changes.add(tid)
    if not owners <= changes:
        raise ChimeraError("revise the criteria for each affected task: " + ", ".join(sorted(owners - changes)))
    added = submission.create_tasks(project, additions, False) if additions else []
    args.ids = ids + added
    args.route = "product" if added else old["routes"][0]
    args.also = [*old.get("explicit_routes", old["routes"]), *args.also]
    args.review = args.review or old["review"] or bool(revised or governing)
    args.integration = args.integration or old["integration"]
    for tid in added:
        if issues := project.record_issues(project.task(tid)):
            raise ChimeraError(f"{tid}: " + ", ".join(issues))
    affected = _affected(project, args.ids, changes.union(added, pending, upgraded))
    if (
        revised
        or (old["integration"] and args.integration != old["integration"])
        or set(args.also) - set(old.get("explicit_routes", [])) - {args.route}
    ):
        affected.update(ids)
    for tid in affected & starts.keys():
        task = project.task(tid)
        if task.status != "active":
            project.records[tid] = parse(task.path, replace_field(task.path, task.raw, "status", "active"))
    history = planning.history(project, old, args, correction)
    entry = history[-1]
    entry.update(
        revised=sorted(changes),
        added=added,
        tests=sorted(revised),
        upgraded=sorted(upgraded),
        governing=sorted(governing),
        recheck=sorted(affected - changes - set(added)),
        kept=sorted(set(ids) - affected),
    )

    def publish(project, tasks, data):
        if "bug" in data["routes"] and project.policy.code_requires_command_check:
            for tid, saved in starts.items():
                if not saved.get("regression") and any(
                    "regression" in c.get("proves", []) for c in project.task(tid).meta["acceptance"]
                ):
                    raise ChimeraError(f"{tid}: no original regression inputs. Plan the repair as a new task.")
        data["continuation"] = {tid: digest(data["before"][tid]) for tid in affected}
        data["before"].update(old["before"])
        for key, doc in old.get("documents", {}).items():
            if key not in data["documents"]:
                if key not in project.records or project.resolve(key) not in data["documents"]:
                    data["documents"][key] = doc
            elif not any(patterns_overlap(doc["paths"], project.task(tid).links("owns")) for tid in affected):
                data["documents"][key] = doc
            else:
                current = data["documents"][key]
                current["paths"] = sorted(set(current["paths"]) | set(doc["paths"]))
        describe(entry)
        if args.dry_run:
            print("Preview only. Stop affected workers before applying.")
            return
        _publish(project, tasks, data, old, affected, starts, files)

    planning.plan(project, args, "\n".join(lines), retain=old, amendments=history, continuing=ids,
                  locked_checks=locked_checks, publish=publish)
