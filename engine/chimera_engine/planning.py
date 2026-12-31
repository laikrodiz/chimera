"""Bind one local request to existing task contracts and the 1.4 playbooks."""

from __future__ import annotations

from . import VERSION, documentation, local_work as work, review
from .context import closure, render
from .fingerprint import request_checks, requirements
from .records import (
    ChimeraError,
    digest,
    is_text,
    matches,
    matches_owns,
    patterns_overlap,
    normalize_own_pattern,
    parse,
    replace_field,
    set_field,
)

from .routes import RIGOROUS, ROUTES, SKILL_ROUTES


def contract_key(task):
    """Distinguish a newly applicable rule from a direct edit to a locked task."""
    return digest([task.contract(), task.meta.get("skills")])


def signature(project, task):
    records = {
        key: project.get(key).raw
        for key in closure(project, task.id).full
        if project.get(key).type in {"feature", "rule", "decision", "policy"}
    }
    return digest([task.contract(), task.meta.get("skills"), records])


def scope(project, task, files):
    ignored = project.record_globs + project.policy.acceptance_tests + ["chimera.yml"]
    return {p: h for p, h in files.items() if not matches(p, ignored) and matches_owns(p, task.meta["owns"])}


def check_signature(project, tasks, integration):
    names = request_checks(project.policy, tasks, integration)
    return digest(
        [
            project.policy.always,
            project.policy.code_requires_command_check,
            *([project.policy.component_paths] if project.policy.component_paths else []),
            {name: project.policy.checks.get(name) for name in names},
        ]
    )


def review_inputs(project, files):
    scripts = {
        arg.removeprefix("./")
        for spec in project.policy.checks.values()
        for arg in spec.get("command", [])
        if isinstance(arg, str)
    }
    return {
        p: h
        for p, h in files.items()
        if p in scripts or p.startswith("tests/") or matches(p, project.policy.acceptance_tests)
    }


def path(project, tid):
    return work.state_dir(project) / tid / "plan.json"


def history(project, old, args, request):
    rejected = {}
    for stage in ("plan", "result"):
        verdict = review.location(project, old, stage)
        if verdict.exists():
            decision = work.load(verdict)
            if decision.get("approved") is False:
                rejected[stage] = decision["findings"]
    return [
        *old.get("amendments", []),
        dict(
            reason=args.reason,
            rejected=rejected,
            previous=old["request"],
            **({"original_request": old["original_request"]} if "original_request" in old else {}),
            tasks=list(old["tasks"]),
            superseded=list(args.supersede),
            correction=request.splitlines(),
        ),
    ]


def amend(project, args, request):
    """Validate a replacement before retiring the prior plan. No rebasing edited files."""
    project.task(args.previous)
    old = work.load(path(project, args.previous))
    removed = set(args.supersede)
    if not is_text(args.reason) or (removed and not is_text(request)):
        raise ChimeraError("give a reason and the exact correction for superseded lines")
    if len(removed) != len(args.supersede) or not removed <= set(range(1, len(old["request"]) + 1)):
        raise ChimeraError("supersede only distinct current line numbers")
    if set(args.ids).intersection(old["tasks"]) or any(
        path(project, project.task(i).id).exists() for i in args.ids
    ):
        raise ChimeraError("use fresh task IDs for the revised plan")
    current = work.working_files(project)
    tasks = [project.task(i) for i in old["tasks"]]
    for task in tasks:
        if task.status in {"cancelled", "delivered"} or work.load(path(project, task.id)) != old:
            raise ChimeraError("cannot amend a closed or inconsistent plan")
        if scope(project, task, current) != old["before"][task.id]:
            raise ChimeraError("preserve work separately and restore the old scoped files before amending")
    lines = [text for i, text in enumerate(old["request"], 1) if i not in removed]
    updated = lines + [text for text in request.splitlines() if text.strip()]
    changes = history(project, old, args, request)
    if [text.strip() for text in updated] == [text.strip() for text in old["request"]]:
        repaired_checks = any(current.get(p) and current[p] != h for p, h in old.get("review_inputs", {}).items())
        if removed or is_text(request) or "result" not in changes[-1]["rejected"] or not repaired_checks:
            raise ChimeraError("amend needs a changed request or repaired tests after a rejected result")
    args.route = old["routes"][0]
    args.also = [*old.get("explicit_routes", old["routes"]), *args.also]
    args.review = args.review or old.get("review", False)
    args.integration = args.integration or old["integration"]
    plan(project, args, "\n".join([*lines, request]), amendments=changes, retain=old)
    for task in tasks:
        set_field(project.root / task.path, "status", "cancelled")


def ancestors(project, task):
    seen, todo = set(), task.links("depends_on")
    while todo:
        key = todo.pop()
        if key not in seen:
            seen.add(key)
            todo.extend(project.task(key).links("depends_on"))
    return seen


def finish_order(project, ids):
    """Honor dependencies, even when the caller uses plan order after a failed run."""
    waiting = {tid: ancestors(project, project.task(tid)) for tid in ids}
    while waiting:
        for tid, dependencies in waiting.items():
            if dependencies.isdisjoint(waiting):
                break
        else:
            raise ChimeraError("cannot finish tasks with a dependency cycle")
        del waiting[tid]
        yield tid


def plan(project, args, request, *, amendments=None, retain=None, publish=None, continuing=(), locked_checks=()):
    if project.policy.workflow != "local":
        raise ChimeraError("plan is local only. Use the protected GitHub readiness gate.")
    routes = list(dict.fromkeys([args.route, *args.also]))
    tasks = [project.task(tid) for tid in args.ids]
    lines = [line for line in request.splitlines() if line.strip()]
    if not lines:
        raise ChimeraError("pipe the complete request to plan in the original line order")
    if len(set(args.ids)) != len(tasks):
        raise ChimeraError("use distinct task IDs")
    errors, _ = project.issues()
    destinations, artifacts = {}, {}
    if "product" in routes and len(tasks) < 2:
        errors.append("a product needs at least two independently acceptable tasks")
    for task in tasks:
        if "delivery" in task.meta:
            target = task.meta["delivery"]
            ref = target.get("ref") if isinstance(target, dict) else None
            if (not is_text(ref) or set(target) - {"ref", "artifact"}
                    or ref != ref.strip() or not ref.isprintable()):
                errors.append(f"{task.id}: delivery needs a nonempty single-line ref and optionally artifact")
            else:
                destinations[task.id] = ref
                if "artifact" in target:
                    from .delivery import valid_path
                    if not valid_path(task, target["artifact"]):
                        errors.append(f"{task.id}: delivery artifact must be a single owned project-relative file")
                    else:
                        artifacts[task.id] = target["artifact"]
        if task.is_draft:
            errors.extend(project.record_issues(task))
        if task.id not in continuing and (task.status not in {"proposed", "ready"}
                                           or path(project, task.id).with_name("start.json").exists()):
            errors.append(f"{task.id}: plan only unstarted tasks")
        if not task.meta.get("owns") or not is_text(task.meta.get("outcome")):
            errors.append(f"{task.id}: specify owns and outcome")
        if task.meta.get("mode") == "lightweight":
            errors.append(f"{task.id}: recorded work requires standard or rigorous mode")
    if errors:
        raise ChimeraError("\n".join(errors))
    if (len(tasks) > 1 or args.integration is not None) and args.integration not in project.policy.checks:
        errors.append("supply --integration CHECK for combined behavior")
    names = request_checks(project.policy, tasks, args.integration)
    if notice := project.policy.reuse_notice(names.difference(locked_checks)):
        errors.append(notice + " Update chimera.yml before planning.")
    explicit = set(routes)
    task_risks = {}
    for task in tasks:
        skills = task.links("skills")
        if (project.policy.code_requires_command_check and explicit <= {"document", "process", "research"}
                and {"build/implement", "build/migrate", "build/refactor"}.intersection(skills)):
            errors.append(f"{task.id}: add an implementation route for software work. "
                               "Use bug for recorded repairs, even when updating records.")
        inferred = review.risks(project, task.links("owns"), [task])
        inferred.update(SKILL_ROUTES[s] for s in skills if s in SKILL_ROUTES)
        if task.id in continuing:
            inferred.update(retain.get("task_risks", {}).get(task.id, []))
        if inferred:
            task_risks[task.id] = sorted(inferred)
            routes.extend(sorted(inferred - set(routes) - {"sequence"}))
    # If an amendment no longer locates a prior risk, keep it request-wide.
    for route in (retain or {}).get("routes", []):
        if route not in routes:
            routes.append(route)
            explicit.add(route)
    paths = [name for task in tasks for name in task.links("owns")]
    steps = list(dict.fromkeys(step for route in routes for step in ROUTES[route].split()))
    sequence = review.sequence_tasks(task_risks)
    if sequence and "design/state" not in steps:
        steps.append("design/state")
    if retain and review.sequence_tasks(retain.get("task_risks", {})) and not sequence:
        raise ChimeraError("amendment must retain sequence evidence on replacement work")
    for step in steps:
        info = project.policy.resolve_skill(project.root, step)
        if info.get("error"):
            raise ChimeraError(info["error"])
    owners = {i: set() for i in range(1, len(lines) + 1)}
    outcomes, contexts, shown = set(), [], {}
    checks, features, promotions = {}, {}, {}
    for task in tasks:
        outcome = " ".join(task.meta["outcome"].casefold().split())
        if outcome in outcomes:
            errors.append(f"{task.id}: tasks need distinct outcomes")
        outcomes.add(outcome)
        reasons = RIGOROUS.intersection(explicit.union(task_risks.get(task.id, [])))
        if reasons and task.meta.get("mode") != "rigorous":
            if task.status != "proposed" or path(project, task.id).exists():
                errors.append(f"{task.id}: this route requires rigorous mode")
            else:
                raw = replace_field(task.path, task.raw, "mode", "rigorous")
                updated = parse(task.path, raw)
                if updated.meta != dict(task.meta, mode="rigorous") or updated.body != task.body:
                    raise ChimeraError(f"{task.id}: set rigorous mode explicitly")
                task.raw, task.meta = raw, updated.meta
                promotions[task.id] = ", ".join(sorted(reasons))
        criteria = task.meta.get("acceptance", [])
        sources = {project.resolve(i) for c in criteria for i in c["source"]}
        features[task.id] = {i for i in sources if project.get(i).type in {"feature", "process"}}
        implemented = {project.resolve(i) for i in task.links("implements") if project.get(i).type == "feature"}
        if ("feature" in routes or "product" in routes) and len(implemented) > 1:
            errors.append(f"{task.id}: split distinct feature implementations into product tasks")
        checks[task.id] = {c["check"] for c in criteria if c["method"] == "automated"}
        for c in criteria:
            control = c.get("sensitivity")
            group = [x["id"] for x in criteria if x.get("sensitivity") == control]
            if control and c["id"] == group[0] and "command" in project.policy.checks.get(control, {}):
                contexts.append(f"{task.id} · {control}: only when all intended failures are detected, "
                                f"exit 1 with final line CHIMERA_SENSITIVITY {' '.join(group)}\n")
            refs = c.get("lines", [])
            if not isinstance(refs, list) or any(type(i) is not int or i not in owners for i in refs):
                errors.append(f"{task.id}/{c['id']}: lines must list valid request line numbers from 1 to {len(lines)}. Skip blank lines.")
                continue
            for i in refs:
                owners[i].add(task.id)
        kept = bool(continuing and task.id in amendments[-1]["kept"])
        text, code = render(project, task.id, args.max_chars, shown={} if kept else shown,
                            submitted=bool(publish and not amendments))
        if code:
            errors.append(text)
        if not kept:
            contexts.append(text)
    def software_task(task):
        # A mixed request can include a documentation-only deliverable.
        docs = (".md", ".rst", ".txt", ".adoc")
        return not all(p.lower().endswith(docs) or p in {"docs/**", "documentation/**"}
                       and all("builtin" in project.policy.checks.get(c.get("check"), {})
                               or c.get("method") == "manual" for c in task.meta["acceptance"])
                       for p in task.links("owns"))

    for i, ids in owners.items():
        if not ids:
            errors.append(f"request line {i} has no acceptance criterion")
    def commands(keys):
        return {tuple(project.policy.checks[k]["command"]) for k in keys
                if "command" in project.policy.checks[k]}

    split_sources = {}
    for task in tasks:
        others = set(args.ids) - {task.id}
        shared = {args.integration}.union(*(checks[k] for k in others))
        own = checks[task.id] - shared
        # A shared instruction can refer to several independently testable outcomes.
        if {task.id} not in owners.values():
            separate = features[task.id].difference(*(features[k] for k in others))
            if len(lines) > 1:
                # The wider exception must attach distinct evidence to the same source and line.
                cited = {project.resolve(k) for c in task.meta["acceptance"]
                         if c.get("check") in own and c.get("lines") for k in c["source"]}
                separate &= cited
                for key in separate:
                    source = project.get(key)
                    if not project.effective(source):
                        errors.append(f"{key} is not in effect for {task.id}")
                    split_sources[key] = digest(source.raw)
            if not separate or not any(task.id in ids for ids in owners.values()):
                errors.append(f"{task.id} needs a request outcome of its own. Split by useful behavior.")
        if (others and project.policy.code_requires_command_check
                and args.integration in project.policy.checks):
            actual = commands(own)
            if not own or (actual or software_task(task)) and not actual - commands(shared):
                errors.append(f"{task.id} needs an independent check for its behavior")
            if "command" not in project.policy.checks[args.integration]:
                errors.append("use a command to test the combined software behavior")

    # Shared files are fine in an ordered chain, including transitive dependencies.
    deps = {t.id: ancestors(project, t) for t in tasks}
    for i, task in enumerate(tasks):
        for other in tasks[:i]:
            if (
                task.id not in deps[other.id]
                and other.id not in deps[task.id]
                and patterns_overlap(task.meta["owns"], other.meta["owns"])
            ):
                errors.append(f"{other.id} and {task.id} overlap. Order them with depends_on.")
    needs_review = review.requirements(project, tasks, routes, args.review, task_risks, errors)
    if errors:
        errors.extend(f"{tid}: {why} requires rigorous mode (automatic on valid draft)"
                      for tid, why in promotions.items())
        raise ChimeraError("\n".join(dict.fromkeys(errors)))
    documents = documentation.snapshot(project, tasks)
    concrete = [p for p in paths if not any(c in normalize_own_pattern(p) for c in "*?[")]
    documentation.boundaries(tasks, routes, documents, documents, concrete)
    if (
        "feature" in routes
        and project.policy.independent_review == "auto"
        and not set(concrete) - work.test_paths(project.policy, concrete)
    ):
        needs_review = True
    if "bug" in routes and project.policy.code_requires_command_check:
        from . import regression
        for task in tasks:
            checks = regression.criteria(project, task)
            if not checks and software_task(task):
                errors.append(f"{task.id}: provide regression evidence for this repair")
            for key, markers in checks.items():
                contexts.append(f"\n{task.id} · {key}: on the specific failure only, exit 1 with final line "
                                + " or ".join(sorted(markers)) + "\n")
        if errors:
            raise ChimeraError("\n".join(errors))
    files = work.working_files(project)
    data = dict(
        policy=project.policy.guard(),
        documents=documents,
        routes=routes,
        review=needs_review or bool(split_sources),
        request=lines,
        tasks={t.id: signature(project, t) for t in tasks},
        contracts={t.id: contract_key(t) for t in tasks},
        integration=args.integration,
        checks=check_signature(project, tasks, args.integration),
        before={t.id: scope(project, t, files) for t in tasks},
    )
    if split_sources:
        data["split_sources"] = split_sources
    if request != "\n".join(lines):
        data["original_request"] = request
    if required := requirements(project.policy):
        data["environment"] = required
    data["review_inputs"] = review_inputs(project, files)
    data["task_risks"] = task_risks
    data["explicit_routes"] = sorted(explicit)
    # Bind predeclared targets to the reviewed plan. Older plans and tasks
    # whose delivery reference is only known at handoff retain their workflow.
    if destinations:
        data["destinations"] = destinations
    if artifacts:
        data["artifacts"] = artifacts
    replacements = {t.id: sorted(t.links("supersedes")) for t in tasks if t.links("supersedes")}
    if replacements:
        data["supersedes"] = replacements
    if amendments:
        data["amendments"] = amendments
    for task in tasks:
        if task.id in continuing:
            continue
        old = path(project, task.id)
        if old.exists():
            previous = work.load(old)
            if set(previous["tasks"]) != set(args.ids) or previous["request"] != lines:
                raise ChimeraError("use new task IDs for a different request or task set")
            if "original_request" in previous:
                data["original_request"] = previous["original_request"]
            else:
                data.pop("original_request", None)
            if any(not set(keys) <= set(replacements.get(tid, []))
                   for tid, keys in previous.get("supersedes", {}).items()):
                raise ChimeraError("replanning cannot remove supersedes links to roadmap tasks")
            if previous.get("amendments"):
                data["amendments"] = previous["amendments"]
            if not set(previous.get("explicit_routes", previous["routes"])) <= explicit:
                raise ChimeraError("replanning cannot narrow an explicit route")
            if not set(previous["routes"]) <= set(routes):
                raise ChimeraError("replanning cannot remove existing routes")
            if review.sequence_tasks(previous.get("task_risks", {})) - sequence:
                raise ChimeraError("replanning cannot remove sequence evidence from a task")
            if previous.get("review"):
                data["review"] = True
            if previous["before"] != data["before"]:
                raise ChimeraError("deliverables changed before start. Restore the planned files first.")
    # Roadmap proposals have no locked request. A signed plan can only change through amend.
    replaced = {key for keys in replacements.values() for key in keys}
    for key in replaced:
        prior = project.task(key)
        if (key in args.ids or path(project, key).exists() or path(project, key).with_name("start.json").exists()
                or prior.status not in {"proposed", "ready", "cancelled"}):
            raise ChimeraError(f"{key}: only replace unplanned proposals. Use amend for a locked request")
        if prior.status == "cancelled" and not any(
            path(project, tid).exists() and key in work.load(path(project, tid)).get("supersedes", {}).get(tid, [])
            for tid in replacements
        ):
            raise ChimeraError(f"{key}: already cancelled")
        if any(key in r.links("depends_on") and r.id not in replaced and project.is_current(r)
               for r in project.records.values() if r.type == "task"):
            raise ChimeraError(f"{key}: update open dependencies before replacement")
    if publish:
        publish(project, tasks, data)
        if getattr(args, "dry_run", False):
            return
    else:
        for task in tasks:
            if task.id in promotions:
                (project.root / task.path).write_text(task.raw, encoding="utf-8")
            work.save(path(project, task.id), data)
    for tid, why in promotions.items():
        print(f"{tid}: raised to rigorous mode for {why}")
    for key in sorted(replaced):
        if project.task(key).status != "cancelled":
            set_field(project.root / project.task(key).path, "status", "cancelled")
    from .health import breadth
    for task in tasks:
        if breadth(task):
            print(f"{task.id}: broad ownership. Check for separate useful outcomes before starting.")
    print("Routes: " + ", ".join(routes))
    if proof := review.controls(routes):
        print("Required evidence: " + ", ".join(proof))
    for tid, risks in task_risks.items():
        print(f"{tid} risks: " + ", ".join(risks))
    if sequence:
        print("Required: design/state · test adverse sequences and effects for " + ", ".join(sorted(sequence)))
    print("Guides as needed: " + " ".join(steps))
    for i, ids in owners.items():
        if not continuing or i > len(retain["request"]) or i in amendments[-1]["superseded"]:
            print(f"{i} [{', '.join(sorted(ids))}] {lines[i - 1]}")
    print("".join(contexts), end="")
    if data["review"]:
        decision = review.plan_decision(project, data)
        if decision.get("approved") is True:
            print("Plan approved. Run " + ("ready" if len(tasks) > 1 else "start " + tasks[0].id))
        elif decision:
            print("Plan rejected. Resolve findings before review: " + str(decision["findings"]))
            print("Before start, correct the task and replan with the same request if requirements are unchanged.")
        else:
            if review.rejections(path(project, min(args.ids)).parent, "plan"):
                print("Run review plan " + min(args.ids) +
                      ". Same independent Verifier for focused repairs, fresh Verifier for material changes.")
            else:
                print("Before start, dispatch a fresh Verifier to run review plan " + min(args.ids))
    elif getattr(args, "start", False):
        from .records import Project
        eligible = [t.id for t in tasks if not set(t.links("depends_on")).intersection(data["tasks"])]
        try:
            work.start_many(Project(project.root, today=project.today), eligible)
        except ChimeraError as exc:
            raise ChimeraError(f"Plan saved. Resolve the start blocker and run start {' '.join(eligible)}. {exc}") from exc
    elif continuing:
        print("Next: status " + min(args.ids) + " --handoff")
    elif len(tasks) == 1:
        print("Next: start " + tasks[0].id)
    else:
        print("Next: ready " + " ".join(args.ids))


def _bound_plan(project, tid):
    file = path(project, tid)
    start = file.with_name("start.json")
    saved = work.load(start) if start.exists() else {}
    if not file.exists():
        if saved.get("plan") or (not saved and project.policy.data.get("planning") == "required"):
            raise ChimeraError(f"{tid}: run plan before start. See plan --help.")
        return None, False
    data = work.load(file)
    if tid not in data["tasks"]:
        raise ChimeraError(f"{tid}: task missing from its plan")
    if saved and saved.get("plan") != digest(data):
        raise ChimeraError(f"{tid}: the plan changed after start")
    return data, bool(saved)


def _environment_gap(project, data):
    if data.get("environment", {}).items() <= requirements(project.policy).items():
        return None
    if any(path(project, key).with_name("start.json").exists() for key in data["tasks"]):
        return ("Restore the planned environment requirements while starting remaining tasks. "
                "For an intentional removal, then remove the declaration and run "
                "start --restart with a reason for each affected task.")
    return "An environment requirement changed or was removed. Restore it or replan before start."


def check_unstarted(project, tid, data, starting):
    task = project.task(tid)
    current = scope(project, task, starting)
    changed = work._changed_paths(data["before"][tid], current)
    if changed:
        # Sequential tasks can share files. Only verified predecessors may have edited them.
        siblings = [s for s in work._sibling_exemption_state(project, task) if s[0]]
        for name in changed:
            if not work._sibling_exempts(name, current, siblings):
                raise ChimeraError(f"{name} changed before start. Restore the planned file first.")


def checked(project, tid, *, starting=None, together=(), inspecting=False, governing=None):
    """Check individual start bindings, then validate the shared plan once."""
    data, saved = _bound_plan(project, tid)
    for member in together:
        other, started = _bound_plan(project, member)
        if other != data:
            raise ChimeraError("finish tasks from one plan at a time")
        saved |= started
    if data is None:
        return None
    tasks = [project.task(key) for key in data["tasks"]]
    if "review" in data and project.policy.independent_review == "on" and not data["review"]:
        raise ChimeraError("policy now requires independent review. Plan again.")
    # Once started, compare against the start record. A reasoned restart can update it.
    if not saved and (gap := _environment_gap(project, data)):
        raise ChimeraError(gap)
    if "policy" in data and data["policy"] != project.policy.guard():
        raise ChimeraError("verification policy or checks changed since plan. Restore the original policy before retrying.")
    if check_signature(project, tasks, data["integration"]) != data["checks"]:
        raise ChimeraError("checks changed since plan")
    for key, expected in data.get("split_sources", {}).items():
        source = project.get(key)
        if not project.effective(source) or (governing is None and digest(source.raw) != expected):
            raise ChimeraError(f"{key}: stale plan. Restore the source used to split this request.")
        if governing is not None and digest(source.raw) != expected:
            governing.update(t.id for t in tasks if any(project.resolve(k) == key
                             for c in t.meta["acceptance"] for k in c["source"]))
    for keys in data.get("supersedes", {}).values():
        if any(project.task(key).status != "cancelled" for key in keys):
            raise ChimeraError("a replaced roadmap task is still open")
    for key, expected in data["tasks"].items():
        task = project.task(key)
        target = data.get("destinations", {}).get(key)
        delivery = {"ref": target}
        if key in data.get("artifacts", {}):
            delivery["artifact"] = data["artifacts"][key]
        if target and task.meta.get("delivery") != delivery:
            raise ChimeraError(f"{key}: delivery destination changed. Restore it or plan the new destination.")
        changed = signature(project, task) != expected
        if changed and governing is not None and data.get("contracts", {}).get(key) == contract_key(task):
            governing.add(key)
            changed = False
        if (
            task.status == "cancelled"
            or changed
            or not path(project, key).exists()
            or work.load(path(project, key)) != data
        ):
            raise ChimeraError(
                f"{key}: stale plan. Restore the original contract or replace the plan before starting."
            )
    if starting is not None and not saved:
        if data.get("review") and any(starting.get(p) != h for p, h in data.get("review_inputs", {}).items()):
            raise ChimeraError("reviewed tests changed before start. Refresh the plan and repeat review.")
        check_unstarted(project, tid, data, starting)
    if not inspecting and (starting is not None or saved):
        review.require(project, data, "plan")
    return data


def has_receipt(project, data):
    if "task_risks" not in data:  # Plans predating request receipts.
        return True
    file = path(project, min(data["tasks"])).with_name("request.json")
    try:
        return work.load(file) == receipt(project, data)
    except (OSError, ValueError):
        return False


def require_complete(project, data, files, statuses=None, *, probes=None):
    if not data:
        return
    review.require(project, data, "result", files=files, statuses=statuses, probes=probes)
    if not has_receipt(project, data):
        raise ChimeraError("complete the request: finish " + " ".join(data["tasks"])
                           + "\nRun once if authorized. Use the reported checks and reviews. "
                             "Open saved evidence only for missing facts.")


def recovery_step(project, data):
    """Do not tell a returning engineer to finish a consumer that cannot start yet."""
    from .reuse import incomplete
    if incomplete(project, data).exists():
        started = [t for t in data["tasks"] if path(project, t).with_name("start.json").is_file()]
        return "Interrupted verification. Recover with finish " + " ".join(started)


def resume_collection(project, tasks):
    """A pending copy requires collection recovery before ordinary acceptance."""
    for task in tasks:
        if task.status == "active":
            intent = path(project, task.id).with_name("collecting.json")
            if intent.is_symlink() or intent.exists():
                return f"interrupted collection. Run collect {task.id}"


def review_step(project, task, files, statuses, requests=None):
    """Resume hint only. Start and finish still validate the full revision."""
    if task.status not in {"proposed", "ready", "accepted", "active"}:
        return None
    if step := resume_collection(project, [task]):
        return step
    file = path(project, task.id)
    if not file.is_file():
        if task.status != "accepted" and project.policy.data.get("planning") == "required":
            return f"plan required for {task.id}"
        return None
    data = work.load(file)
    if task.status == "active" and "continuation" not in data:
        return None
    if task.status != "accepted":
        if gap := _environment_gap(project, data):
            return gap
        if not data.get("review"):
            return None
    if (task.status == "accepted" and task.id in data.get("artifacts", {}) and has_receipt(project, data)
            and not statuses.get(task.id, (None, False))[1]):
        return f"for the approved file use status {task.id} --delivery before refreshing the workspace"
    stage = "result" if task.status == "accepted" else "plan"
    if "continuation" in data and data["review"]:
        decision = review.location(project, data, "plan")
        if not decision.exists() or not work.load(decision).get("approved"):
            stage = "plan"
    if requests is None:
        return _request_step(project, data, stage, files, statuses)
    key = (digest(data), stage)
    if key not in requests:
        requests[key] = _request_step(project, data, stage, files, statuses)
    return requests[key]


def _request_step(project, data, stage, files, statuses):
    if stage == "result" and any(
        k not in project.records or project.get(k).status not in {"accepted", "delivered"}
        for k in data["tasks"]
    ):
        return None
    try:
        review.require(project, data, "plan")
        if stage == "result":
            require_complete(project, data, files, statuses)
    except ChimeraError as exc:
        return str(exc).removeprefix("REQUEST PENDING: ").removeprefix("fresh Verifier required. Run ")


def receipt(project, data):
    verdict = work.load(review.location(project, data, "result")) if data.get("review") else None
    return {"plan": digest(data), "verdict": digest(verdict)}


def saved_plan(file):
    try:
        data = work.load(file)
        if (not isinstance(data["tasks"], dict) or file.parent.name not in data["tasks"]
                or not all(k in data for k in ("before", "routes", "request", "integration", "checks"))):
            raise ValueError()
        return data
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise ChimeraError(f"missing or invalid local plan: {file}") from exc


def handoff(project, tid):
    """Report one request from current evidence. This command never grants approval."""
    print(f"Chimera {VERSION} · {project.root}")
    if not tid:
        opened, latest = [], None
        for file in sorted(work.state_dir(project).glob("*/plan.json")):
            key = file.parent.name
            task = project.records.get(key)
            if not task or task.status == "cancelled":
                continue
            data = saved_plan(file)
            if key != min(data["tasks"]):
                continue
            completed = file.with_name("request.json")
            if completed.is_file():
                latest = max(latest or (0, ""), (completed.stat().st_mtime_ns, key))
            elif ("task_risks" not in data and task.status in {"accepted", "delivered"}
                  and (not data.get("review") or file.with_name("review-result.json").exists())):
                continue  # Historical work without a completion receipt needs an explicit ID.
            elif task.status != "delivered":
                opened.append(key)
        if len(opened) > 1:
            print("Multiple pending requests. Use status ID --handoff · " + ", ".join(opened))
            return 0
        if not opened and not latest:
            print("No local request found. Run status to see the task board.")
            return 0
        if opened and latest:
            print(f"Previous completion on record · {latest[1]}")
        tid = opened[0] if opened else latest[1]
    project.task(tid)
    data = saved_plan(path(project, tid))
    ids = list(data["tasks"])
    lead = min(ids)
    request = data.get("original_request", "\n".join(data["request"]))
    clipped = len(request) > 320
    print("Request · " + " ".join(data["routes"]) + " · " + repr(request[:320])
          + (" [TRUNCATED · read the full request before acting]" if clipped else ""))
    print(f"Full request: .chimera/local/work/{lead}/plan.json · evidence: <task>/finish.json")
    tasks = [project.task(i) for i in ids]
    names = sorted(str(k) for k in request_checks(project.policy, tasks, data.get("integration")) if k)
    checks = ", ".join(names[:8]) + (f" +{len(names) - 8} more" if len(names) > 8 else "")
    probes = " · tool versions not rechecked" if project.policy.environment.get("commands") else ""
    print(f"Configured checks: {checks or 'none'}{probes} · Confirm effects. Handoff grants no permission.")
    for task in tasks:
        refs = {key for c in task.meta.get("acceptance", []) for key in c.get("source", [])}
        refs.update(task.links("supersedes") + task.links("related_to") + task.links("depends_on"))
        owner = task.meta.get("claimed_by") or task.meta.get("owner") or "unassigned"
        refs.update(closure(project, task.id).full)
        print(f"{task.id} [{task.status}] {owner} · {task.meta.get('outcome', '')[:110]} · "
              + ", ".join(sorted(refs)) + " · " + ", ".join(task.links("owns")[:3]))
    if data.get("amendments"):
        last = data["amendments"][-1]
        if "revised" in last:
            print("Amendment · " + last["reason"][:160])
            from .amendment import describe
            describe(last)
        else:
            print("Replaces " + ", ".join(last["tasks"]))
    if any(t.status in {"active", "verified", "accepted", "delivered"} for t in tasks):
        files = work.working_files(project)
        changed = {"plan": set(), "verification": set()}
        for task in tasks:
            report = path(project, task.id).with_name("finish.json")
            verified = work.load(report).get("verified_files") if report.exists() else None
            if verified is None:
                changed["plan"].update(work._changed_paths(data["before"][task.id], scope(project, task, files)))
            else:
                owned = task.links("owns") + work._task_extra_patterns(task)
                current = {p: h for p, h in files.items() if matches_owns(p, owned)}
                changed["verification"].update(work._changed_paths(verified, current))
        for stage, names in changed.items():
            if names:
                print(f"Changed since {stage} ({len(names)}) · " + ", ".join(sorted(names)[:5]))
    action = "finish " + " ".join(ids)
    try:
        checked(project, tid, together=set(ids) - {tid})
        review.require(project, data, "plan")
        if step := resume_collection(project, tasks) or recovery_step(project, data):
            action = step
        elif any(t.status in {"ready", "proposed"} for t in tasks):
            action = _environment_gap(project, data) or "ready " + " ".join(ids)
        elif all(t.status in {"accepted", "delivered"} for t in tasks):
            if data.get("artifacts") and has_receipt(project, data):
                from .delivery import hint
                print("Prior version on record. Confirm the exact file and destination before any new work.")
                hint(project, data, files)
                return 0
            require_complete(project, data, files)
            basis = "independent reviews" if data.get("review") else "task evidence only"
            live = any("live" in c.get("proves", []) for t in tasks for c in t.meta["acceptance"])
            heading = ("Last verified · tool versions not rechecked" if project.policy.environment.get("commands")
                       else "REQUEST VERIFIED")
            if getattr(files, "nested", ()):
                report = work.load(path(project, lead).with_name("finish.json"))
                if report.get("external_inputs", {}).get("unavailable"):
                    heading = "Last verified · unrelated nested work unavailable or dirty. Run finish before delivery"
            print(heading + " · " + basis + (" · live observations" if live else " · no live trial recorded"))
            if data.get("destinations"):
                from .delivery import hint
                hint(project, data, files)
            return 0
    except ChimeraError as exc:
        if all(t.status == "delivered" for t in tasks) and has_receipt(project, data):
            print("Delivered · historical verification only. Current evidence does not establish a fresh result.")
            return 0
        action = str(exc).removeprefix("REQUEST PENDING: ")
    print("REQUEST PENDING · " + action)
    return 0


def pending(project):
    for file in work.state_dir(project).glob("*/plan.json"):
        task = project.records.get(file.parent.name)
        if not task or task.status not in {"accepted", "delivered", "cancelled"}:
            return True
        if task.status == "accepted":
            data = work.load(file)
            if not has_receipt(project, data):
                return True
            if data.get("review"):
                file = review.location(project, data, "result")
                if not file.exists() or not work.load(file).get("approved"):
                    return True
    return False
