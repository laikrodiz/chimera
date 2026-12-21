"""Bind one local request to existing task contracts and the 1.4 playbooks."""

from __future__ import annotations

from . import VERSION, documentation, local_work as work, review
from .context import closure, render
from .fingerprint import task_checks
from .records import (
    ChimeraError,
    digest,
    is_text,
    matches,
    matches_owns,
    patterns_overlap,
    normalize_own_pattern,
    set_field,
)

# Combine work and risk routes using existing playbook sections.
ROUTES = {
    "product": "product/intent product/business product/features product/experience design/explore design/contracts plan/decompose plan/acceptance build/implement verify/tests verify/runtime knowledge/maintain",
    "feature": "knowledge/retrieve product/features design/contracts plan/decompose plan/acceptance build/implement verify/tests knowledge/maintain",
    "bug": "knowledge/retrieve diagnose/root-cause build/implement verify/tests",
    "performance": "knowledge/retrieve diagnose/measure build/implement verify/tests",
    "rule": "knowledge/decisions design/rules plan/acceptance build/implement verify/tests",
    "security": "security/threat-model design/contracts build/implement verify/review",
    "migration": "design/state security/threat-model build/migrate verify/runtime deliver/release",
    "incident": "operate/incident diagnose/root-cause build/implement operate/postmortem improve/enforce",
    "document": "knowledge/retrieve plan/acceptance build/produce verify/review deliver/communicate",
    "process": "knowledge/retrieve design/processes plan/acceptance build/produce verify/review deliver/communicate",
    "research": "knowledge/retrieve plan/acceptance build/produce verify/review deliver/communicate",
    "privacy": "security/privacy verify/review",
    "secrets": "security/secrets verify/review",
    "release": "operate/readiness deliver/release operate/outcomes",
    "critical": "verify/review",
    "dependency": "security/supply-chain verify/tests",
    "refactor": "build/refactor verify/tests",
}
RIGOROUS = {"security", "migration", "incident"}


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
    names = set(project.policy.always)
    if integration:
        names.add(integration)
    for task in tasks:
        names.update(task_checks(task))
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
    rejected = {}
    for stage in ("plan", "result"):
        verdict = review.location(project, old, stage)
        if verdict.exists():
            decision = work.load(verdict)
            if decision.get("approved") is False:
                rejected[stage] = decision["findings"]
    if [text.strip() for text in updated] == [text.strip() for text in old["request"]]:
        repaired_checks = any(current.get(p) and current[p] != h for p, h in old.get("review_inputs", {}).items())
        if removed or is_text(request) or "result" not in rejected or not repaired_checks:
            raise ChimeraError("amend needs a changed request or repaired tests after a rejected result")
    args.route = old["routes"][0]
    args.also = [*old.get("explicit_routes", old["routes"]), *args.also]
    args.review = args.review or old.get("review", False)
    args.integration = args.integration or old["integration"]
    history = [
        *old.get("amendments", []),
        dict(
            reason=args.reason,
            rejected=rejected,
            previous=old["request"],
            tasks=list(old["tasks"]),
            superseded=sorted(removed),
            correction=request.splitlines(),
        ),
    ]
    plan(project, args, "\n".join([*lines, request]), amendments=history, retain=old["routes"])
    for task in tasks:
        set_field(project.root / task.path, "status", "cancelled")


def plan(project, args, request, *, amendments=None, retain=()):
    if project.policy.workflow != "local":
        raise ChimeraError("plan is local only. Use the protected GitHub readiness gate.")
    routes = list(dict.fromkeys([args.route, *args.also]))
    tasks = [project.task(tid) for tid in args.ids]
    lines = [line for line in request.splitlines() if line.strip()]
    if not lines:
        raise ChimeraError("pipe the complete request, one obligation per line, to plan")
    if len(set(args.ids)) != len(tasks):
        raise ChimeraError("use distinct task IDs")
    if "product" in routes and len(tasks) < 2:
        raise ChimeraError("a product needs at least two independently acceptable tasks")
    if (len(tasks) > 1 or args.integration is not None) and args.integration not in project.policy.checks:
        raise ChimeraError("supply --integration CHECK for combined behavior")
    errors, _ = project.issues()
    for task in tasks:
        if task.is_draft:
            errors.extend(project.record_issues(task))
    if errors:
        raise ChimeraError("\n".join(errors))
    explicit = set(routes)
    task_risks = {}
    skill_routes = {
        "security/privacy": "privacy", "security/threat-model": "security",
        "security/secrets": "secrets", "security/supply-chain": "dependency",
        "build/migrate": "migration", "operate/incident": "incident",
    }
    for task in tasks:
        skills = task.links("skills")
        if (project.policy.code_requires_command_check and explicit <= {"document", "process", "research"}
                and {"build/implement", "build/migrate", "build/refactor"}.intersection(skills)):
            raise ChimeraError(f"{task.id}: add an implementation route for software work. "
                               "Use bug for recorded repairs, even when updating records.")
        inferred = review.risks(project, task.links("owns"), [task])
        inferred.update(skill_routes[s] for s in skills if s in skill_routes)
        if inferred:
            task_risks[task.id] = sorted(inferred)
            routes.extend(sorted(inferred - set(routes)))
    # If an amendment no longer locates a prior risk, keep it request-wide.
    for route in retain:
        if route not in routes:
            routes.append(route)
            explicit.add(route)
    paths = [name for task in tasks for name in task.links("owns")]
    steps = list(dict.fromkeys(step for route in routes for step in ROUTES[route].split()))
    for step in steps:
        info = project.policy.resolve_skill(project.root, step)
        if info.get("error"):
            raise ChimeraError(info["error"])
    owners = {i: set() for i in range(1, len(lines) + 1)}
    outcomes, contexts, shown = set(), [], {}
    checks, features = {}, {}
    for task in tasks:
        if task.status not in {"proposed", "ready"} or path(project, task.id).with_name("start.json").exists():
            raise ChimeraError(f"{task.id}: plan only unstarted tasks")
        if not task.meta.get("owns") or not is_text(task.meta.get("outcome")):
            raise ChimeraError(f"{task.id}: specify owns and outcome")
        if task.meta.get("mode") == "lightweight":
            raise ChimeraError(f"{task.id}: recorded work requires standard or rigorous mode")
        outcome = " ".join(task.meta["outcome"].casefold().split())
        if outcome in outcomes:
            raise ChimeraError("tasks need distinct outcomes")
        outcomes.add(outcome)
        if RIGOROUS.intersection(explicit.union(task_risks.get(task.id, []))) and task.meta.get("mode") != "rigorous":
            raise ChimeraError(f"{task.id}: this route requires rigorous mode")
        criteria = task.meta.get("acceptance", [])
        sources = {project.resolve(i) for c in criteria for i in c["source"]}
        features[task.id] = {i for i in sources if project.get(i).type in {"feature", "process"}}
        implemented = {project.resolve(i) for i in task.links("implements") if project.get(i).type == "feature"}
        if ("feature" in routes or "product" in routes) and len(implemented) > 1:
            raise ChimeraError(f"{task.id}: split distinct feature implementations into product tasks")
        checks[task.id] = {c["check"] for c in criteria if c["method"] == "automated"}
        for c in criteria:
            refs = c.get("lines", [])
            if not isinstance(refs, list) or any(type(i) is not int or i not in owners for i in refs):
                raise ChimeraError(f"{task.id}/{c['id']}: lines must list valid request line numbers from 1")
            for i in refs:
                owners[i].add(task.id)
        text, code = render(project, task.id, args.max_chars, shown=shown)
        if code:
            raise ChimeraError(text)
        contexts.append(text)
    for i, ids in owners.items():
        if not ids:
            raise ChimeraError(f"request line {i} has no acceptance criterion")
    for task in tasks:
        others = set(args.ids) - {task.id}
        separate = features[task.id].difference(*(features[k] for k in others))
        # A short request may refer to a complete specification in the project.
        if {task.id} not in owners.values() and not (len(lines) == 1 and separate and task.id in owners[1]):
            raise ChimeraError(f"{task.id} needs a request outcome of its own. Split by useful behavior.")
        if others and "product" in routes and project.policy.code_requires_command_check:
            own = checks[task.id].difference({args.integration}, *(checks[k] for k in others))

            def commands(keys):
                return {
                    tuple(project.policy.checks[k]["command"])
                    for k in keys
                    if "command" in project.policy.checks[k]
                }

            other_commands = commands({args.integration}.union(*(checks[k] for k in others)))
            if not commands(own) - other_commands:
                raise ChimeraError(f"{task.id} needs an independent check for its behavior")
            if "command" not in project.policy.checks[args.integration]:
                raise ChimeraError("use a command to test the combined software behavior")

    # Shared files are fine in an ordered chain, including transitive dependencies.
    def ancestors(task):
        seen, todo = set(), task.links("depends_on")
        while todo:
            key = todo.pop()
            if key not in seen:
                seen.add(key)
                todo.extend(project.task(key).links("depends_on"))
        return seen

    deps = {t.id: ancestors(t) for t in tasks}
    for i, task in enumerate(tasks):
        for other in tasks[:i]:
            if (
                task.id not in deps[other.id]
                and other.id not in deps[task.id]
                and patterns_overlap(task.meta["owns"], other.meta["owns"])
            ):
                raise ChimeraError(f"{other.id} and {task.id} overlap. Order them with depends_on.")
    documents = documentation.snapshot(project, tasks)
    concrete = [p for p in paths if not any(c in normalize_own_pattern(p) for c in "*?[")]
    documentation.boundaries(tasks, routes, documents, documents, concrete)
    needs_review = review.requirements(project, tasks, routes, args.review, task_risks)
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
            for key, markers in checks.items():
                contexts.append(f"\n{task.id} · {key}: on the specific failure only, exit 1 with final line "
                                + " or ".join(sorted(markers)) + "\n")
    files = work.working_files(project)
    data = dict(
        documents=documents,
        routes=routes,
        review=needs_review,
        request=lines,
        tasks={t.id: signature(project, t) for t in tasks},
        integration=args.integration,
        checks=check_signature(project, tasks, args.integration),
        before={t.id: scope(project, t, files) for t in tasks},
    )
    data["review_inputs"] = review_inputs(project, files)
    data["task_risks"] = task_risks
    data["explicit_routes"] = sorted(explicit)
    replacements = {t.id: sorted(t.links("supersedes")) for t in tasks if t.links("supersedes")}
    if replacements:
        data["supersedes"] = replacements
    if amendments:
        data["amendments"] = amendments
    for task in tasks:
        old = path(project, task.id)
        if old.exists():
            previous = work.load(old)
            if set(previous["tasks"]) != set(args.ids) or previous["request"] != lines:
                raise ChimeraError("use new task IDs for a different request or task set")
            if any(not set(keys) <= set(replacements.get(tid, []))
                   for tid, keys in previous.get("supersedes", {}).items()):
                raise ChimeraError("replanning cannot remove supersedes links to roadmap tasks")
            if previous.get("amendments"):
                data["amendments"] = previous["amendments"]
            if not set(previous.get("explicit_routes", previous["routes"])) <= explicit:
                raise ChimeraError("replanning cannot narrow an explicit route")
            if not set(previous["routes"]) <= set(routes):
                raise ChimeraError("replanning cannot remove existing routes")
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
    for task in tasks:
        work.save(path(project, task.id), data)
    for key in sorted(replaced):
        if project.task(key).status != "cancelled":
            set_field(project.root / project.task(key).path, "status", "cancelled")
    from .health import breadth
    for task in tasks:
        if breadth(task):
            print(f"{task.id}: broad ownership. Check for separate useful outcomes before starting.")
    print("Read the relevant playbook sections before each step: " + " -> ".join(steps))
    for i, ids in owners.items():
        print(f"{i} [{', '.join(sorted(ids))}] {lines[i - 1]}")
    print("".join(contexts), end="")
    if data["review"]:
        print("Before start, dispatch a fresh Verifier to run review plan " + min(args.ids))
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


def checked(project, tid, *, starting=None, together=()):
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
    if check_signature(project, tasks, data["integration"]) != data["checks"]:
        raise ChimeraError("checks changed since plan")
    for keys in data.get("supersedes", {}).values():
        if any(project.task(key).status != "cancelled" for key in keys):
            raise ChimeraError("a replaced roadmap task is still open")
    for key, expected in data["tasks"].items():
        task = project.task(key)
        if (
            task.status == "cancelled"
            or signature(project, task) != expected
            or not path(project, key).exists()
            or work.load(path(project, key)) != data
        ):
            raise ChimeraError(
                f"{key}: stale plan. Restore the original contract or replace the plan before starting."
            )
    if starting is not None and not saved:
        if data.get("review") and any(starting.get(p) != h for p, h in data.get("review_inputs", {}).items()):
            raise ChimeraError("reviewed tests changed before start. Refresh the plan and repeat review.")
        task = project.task(tid)
        current = scope(project, task, starting)
        changed = work._changed_paths(data["before"][tid], current)
        if changed:
            # Sequential tasks can share files. Only verified predecessors may have edited them.
            siblings = [s for s in work._sibling_exemption_state(project, task) if s[0]]
            for name in changed:
                if not work._sibling_exempts(name, current, siblings):
                    raise ChimeraError(f"{name} changed before start. Restore the planned file first.")
    if starting is not None or saved:
        review.require(project, data, "plan")
    return data


def require_combined_finish(project, task, files):
    data = checked(project, task.id)
    review.require(project, data, "result")
    if not data or not data["integration"]:
        return
    for tid in data["tasks"]:
        member = project.task(tid)
        report, fresh = work.finish_status(project, member, files=files)
        check = "always/" + data["integration"]
        if (
            member.status not in {"accepted", "delivered"}
            or not fresh
            or not report
            or report.get("integration") != data["integration"]
            or report["result"] != "verified"
            or report["checks"].get(check, {}).get("state") != "passing"
        ):
            raise ChimeraError("verify the whole request before delivery: finish " + " ".join(data["tasks"]))


def review_step(project, task, files, statuses):
    """Resume hint only. Start and finish still validate the full revision."""
    if task.status not in {"proposed", "ready", "accepted"}:
        return None
    file = path(project, task.id)
    if not file.is_file():
        if task.status != "accepted" and project.policy.data.get("planning") == "required":
            return f"plan required for {task.id}"
        return None
    data = work.load(file)
    if not data.get("review"):
        return None
    stage = "result" if task.status == "accepted" else "plan"
    if stage == "result" and any(
        k not in project.records or project.get(k).status not in {"accepted", "delivered"}
        for k in data["tasks"]
    ):
        return None
    try:
        rev = review.revision(project, data, stage, files=files, statuses=statuses)
    except ChimeraError:
        return "finish " + " ".join(data["tasks"])
    verdict = review.location(project, data, stage)
    decision = work.load(verdict) if verdict.is_file() else {}
    action = f"review {stage} {min(data['tasks'])}"
    if decision.get("revision") != rev:
        return action
    if not decision.get("approved"):
        return f"{action} rejected — resolve findings"


def receipt(project, data):
    verdict = work.load(review.location(project, data, "result")) if data["review"] else None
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
    print("Request · " + " ".join(data["routes"]) + " · " + " ".join(data["request"])[:320])
    print(f"Full request: .chimera/local/work/{lead}/plan.json · evidence: <task>/finish.json")
    tasks = [project.task(i) for i in ids]
    for task in tasks:
        refs = {key for c in task.meta.get("acceptance", []) for key in c.get("source", [])}
        refs.update(task.links("supersedes") + task.links("related_to") + task.links("depends_on"))
        owner = task.meta.get("claimed_by") or task.meta.get("owner") or "unassigned"
        refs.update(closure(project, task.id).full)
        print(f"{task.id} [{task.status}] {owner} · {task.meta.get('outcome', '')[:110]} · "
              + ", ".join(sorted(refs)) + " · " + ", ".join(task.links("owns")[:3]))
    if data.get("amendments"):
        print("Replaces " + ", ".join(data["amendments"][-1]["tasks"]))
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
        if any(t.status in {"ready", "proposed"} for t in tasks):
            action = "ready " + " ".join(ids)
        elif all(t.status in {"accepted", "delivered"} for t in tasks):
            for task in tasks:
                report, fresh = work.finish_status(project, task, files=files)
                if (not fresh or not report or report["result"] != "verified"
                        or report.get("integration") != data["integration"]):
                    break
            else:
                review.require(project, data, "result")
                saved = path(project, lead).with_name("request.json")
                if saved.exists() and work.load(saved) == receipt(project, data):
                    basis = "independent reviews" if data["review"] else "task evidence only"
                    live = any("live" in c.get("proves", []) for t in tasks for c in t.meta["acceptance"])
                    print("REQUEST VERIFIED · " + basis + (" · live observations" if live else " · no live trial recorded"))
                    return 0
    except ChimeraError as exc:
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
            if data.get("review"):
                file = review.location(project, data, "result")
                if not file.exists() or not work.load(file).get("approved"):
                    return True
    return False
