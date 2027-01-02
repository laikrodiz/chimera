"""Local review of a complete plan and its measured result. Names are attribution, not authentication."""

from __future__ import annotations

import ast
import tempfile
import json
import re
import sys
from pathlib import Path, PurePosixPath

from .verify import critical_sources, redact, run_check
from .fingerprint import task_checks

from . import activity, board_reads, local_work as work
from .context import closure
from .records import LINKS, ChimeraError, digest, is_text, matches_owns, path_matching_rules, patterns_overlap, replace_field

from .routes import DECLARABLE, MANIFESTS, PATHS, RISKS, controls


def sequence_criteria(task):
    return [c for c in task.meta.get("acceptance", []) if isinstance(c, dict)
            and isinstance(c.get("proves"), list) and "sequence" in c["proves"]]


def risks(project, paths, tasks=()):
    found = set()
    for name in paths:
        path = PurePosixPath(name.replace("\\", "/").casefold())
        parts = set(path.parts) | {path.stem}
        found.update(k for k, cues in PATHS.items() if parts & cues)
        if path.name.startswith(".env."):
            found.add("secrets")
        if path.name in MANIFESTS or path.name.endswith(".lock"):
            found.add("dependency")
    ids = {r.id for r, _ in path_matching_rules(project, paths, is_patterns=bool(tasks))}
    for task in tasks:
        ids.update(closure(project, task.id).full)
        if project.policy.code_requires_command_check and (
            "design/state" in task.links("skills") or sequence_criteria(task)
        ):
            found.add("sequence")
    for r in project.records.values():
        if r.id not in ids and not ("global" in r.links("scope") and project.is_current(r)):
            continue
        if r.type not in {"rule", "policy", "decision"}:
            continue
        declared = r.meta.get("risks", [])
        if not isinstance(declared, list) or not all(is_text(k) and k in DECLARABLE | {"auth"} for k in declared):
            raise ChimeraError(f"{r.id}: unknown risk, use {sorted(DECLARABLE)}")
        found.update("security" if k == "auth" else k for k in declared)
        if "risk_paths" in r.meta:
            errors = project.record_issues(r)
            if errors:
                raise ChimeraError(f"{r.id}: " + ", ".join(errors))
            for risk, patterns in r.meta["risk_paths"].items():
                if (patterns_overlap(paths, patterns) if tasks else any(matches_owns(p, patterns) for p in paths)):
                    found.add(risk)
        if r.meta.get("critical"):
            found.add("critical")
    return found


def sequence_tasks(task_risks):
    return {tid for tid, risks in task_risks.items() if "sequence" in risks}


def sequence_error(project, task, required):
    if "sequence" not in required:
        return
    criteria = sequence_criteria(task)
    if not criteria:
        return f"{task.id}: add proves: [sequence] to the affected acceptance check"
    owned = set(task.links("owns")) - {"chimera.yml"}
    owned -= work.test_paths(project.policy, owned)
    covered = set()
    for c in criteria:
        prefix = f"{task.id}/{c.get('id')}: sequence needs "
        lines = c.get("lines")
        if not isinstance(lines, list) or not lines or any(type(i) is not int or i < 1 for i in lines):
            return prefix + "the applicable request lines"
        if not project.policy.code_requires_command_check:
            continue
        spec = project.policy.checks.get(c.get("check"), {})
        paths = {p for _, p in patterns_overlap(owned, spec.get("covers", []))}
        if c.get("method") != "automated" or not spec.get("command") or not paths:
            return prefix + "an automated command covering this task's implementation"
        covered.update(paths)
        if "critical" in required and not c.get("sensitivity"):
            return prefix + "a sensitivity check for the critical rule"
    if covered:
        for key in closure(project, task.id).full:
            scoped = project.get(key).meta.get("risk_paths", {}).get("sequence", [])
            for _, pattern in patterns_overlap(owned, scoped):
                if not patterns_overlap(covered, [pattern]):
                    return f"{task.id}: sequence check must cover {key} path {pattern}"


def requirements(project, tasks, routes, requested, task_risks, errors):
    covered = set()
    for task in tasks:
        local = set()
        for c in task.meta["acceptance"]:
            if c["method"] == "automated" and not c.get("sensitivity"):
                if critical := critical_sources(project, c):
                    errors.append(f"{task.id}/{c['id']}: add a sensitivity check for " + ", ".join(critical))
            keys = c.get("proves", [])
            if not isinstance(keys, list) or not all(is_text(k) for k in keys):
                errors.append(f"{task.id}: proves must list evidence names")
                continue
            if "live" in keys and (c["method"] != "manual" or not c.get("lines")):
                errors.append(f"{task.id}/{c['id']}: live trials require a manual criterion with request lines")
            if keys and c.get("lines"):
                local.update(keys)
        required = task_risks.get(task.id, [])
        if error := sequence_error(project, task, required):
            errors.append(error)
        missing = set(controls(required)) - local
        if missing:
            errors.append(f"{task.id}: map required evidence to lines and proves: " + ", ".join(sorted(missing)))
        covered.update(local)
    missing = set(controls(routes)) - covered
    if missing:
        errors.append(
            "map required evidence to acceptance criteria with lines and proves: " + ", ".join(sorted(missing))
        )
    setting = project.policy.independent_review
    sensitive = (
        len(tasks) > 1
        or any(t.meta.get("mode") == "rigorous" for t in tasks)
        or bool(set(routes) & (RISKS | {"critical", "product", "incident", "release"}))
    )
    return requested or setting == "on" or (setting == "auto" and sensitive)


def location(project, data, stage):
    return work.state_dir(project) / min(data["tasks"]) / ("review-" + stage + ".json")


def task_status_files(project, data, files, *, executing=False):
    """Keep every byte except a plan member's administrative progress field."""
    files = dict(files)
    for tid in data["tasks"]:
        task = project.task(tid)
        if (task.status == "delivered" or executing and task.status == "active") and task.path in files:
            raw = (project.root / task.path).read_bytes()
            mode, _, original = files[task.path].partition(":")
            if digest(raw) == original:
                normalized = replace_field(task.path, raw.decode("utf-8"), "status", "accepted").encode("utf-8")
                files[task.path] = mode + ":" + digest(normalized)
    return files


def review_files(project, data, files):
    """Keep unknown inputs. Skip only unrelated work records and excluded reports."""
    files = task_status_files(project, data, files)
    if "task_risks" not in data:  # Existing reviews bind the entire tree.
        return files
    needed = set(data["tasks"]) | set(data.get("documents", {}))
    checks = set(project.policy.always)
    if data["integration"]:
        checks.add(data["integration"])
    patterns = list(project.policy.environment.get("files") or []) + project.policy.acceptance_tests
    for tid in data["tasks"]:
        task = project.task(tid)
        needed.update(closure(project, tid).full)
        checks.update(task_checks(task))
        patterns.extend(task.links("owns") + work._task_extra_patterns(task))
    todo = list(needed)
    while todo:
        record = project.records.get(todo.pop())
        if record:
            for field in LINKS:
                for key in record.links(field):
                    if key not in needed:
                        needed.add(key)
                        todo.append(key)
    for name in checks:
        spec = project.policy.checks[name]
        patterns.extend(spec.get("covers", []))
        patterns.extend(spec.get("files", []))
        patterns.extend(spec.get("command", []))
    skip = {r.path for r in project.records.values() if r.type == "task" and r.id not in needed}
    # A command or a software witness can read undeclared inputs. Only narrow
    # administrative exclusions for plans with known, enumerable selectors.
    bounded = not project.policy.code_requires_command_check and all(
        "builtin" in project.policy.checks[key] for key in checks)
    skip.update(p for p in files
                if (p.startswith("evidence/") and p.endswith((".txt", ".md", ".csv", ".json"))
                    or (bounded and p == "README.md"))
                and matches_owns(p, project.policy.artifacts_exclude))
    skip -= work.test_paths(project.policy, skip)
    return {p: h for p, h in files.items() if p not in skip or matches_owns(p, patterns)}


def current_reports(project, data, files, statuses=None, *, probes=None):
    """A combined result needs every member and the actual passing integration check."""
    reports = {}
    integration = data["integration"]
    issues = None if statuses and data["tasks"].keys() <= statuses.keys() else project.issues()
    for tid in data["tasks"]:
        task = project.task(tid)
        report, fresh = (statuses or {}).get(tid) or work.finish_status(
            project, task, files=files, probes=probes, issues=issues
        )
        expected = {"always/" + integration: "passing"} if integration else {}
        if "sequence" in data.get("task_risks", {}).get(tid, []):
            for c in sequence_criteria(task):
                if c["method"] == "automated":
                    expected[c["check"]] = "passing"
                    if c.get("sensitivity"):
                        expected[c["sensitivity"] + " (sensitivity)"] = "sensitive"
        checks = (report or {}).get("checks", {})
        if (
            not fresh
            or not report
            or report.get("result") != "verified"
            or task.status not in {"accepted", "delivered"}
            or report.get("integration") != integration
            or not isinstance(checks, dict)
            or any(not isinstance(checks.get(k), dict) or checks[k].get("state") != v for k, v in expected.items())
        ):
            issue = (report or {}).get("environment_issue")
            reason = f"{tid}: {issue}. " if issue else ""
            raise ChimeraError(reason + "verify the whole request: finish " + " ".join(data["tasks"]))
        if tid in data.get("artifacts", {}):
            from .delivery import identity
            if identity(project, data, tid, files) != report.get("artifact_sha256"):
                raise ChimeraError("delivery artifact changed. Verify the whole request.")
        reports[tid] = report
    return reports


def revision(project, data, stage, *, files=None, reports=None, statuses=None, probes=None):
    if stage == "plan":
        return digest(data)
    files = work.working_files(project) if files is None else files
    # Share selectors across tasks, then confirm the listing even if finish
    # supplied it. Do not retain review decisions or accept a stale file list.
    reads = board_reads.active(project.root) or board_reads.BoardReads(project.root, names_only=True)
    with board_reads.reuse_reads(reads):
        current = current_reports(project, data, files, statuses, probes=probes)
    if not reads.valid_for_review():
        raise ChimeraError("files changed during review. Repeat on stable inputs.")
    if probes and files != work.working_files(project):
        raise ChimeraError("files changed during environment checks. Verify again before review.")
    if reports is not None:
        reports.update(current)
    observations = {}
    for tid, report in current.items():
        observations[tid] = report.get("observations")
        if report.get("unstable"):
            observations[tid] = [observations[tid], report["unstable"]]
        if report.get("failed_refreshes"):
            observations[tid] = [observations[tid], report["failed_refreshes"]]
        if report.get("documentation"):
            observations[tid] = [observations[tid], report["documentation"]]
        # Hidden wildcard matches can be generated logs. They force fresh
        # execution, but only stable declared inputs are part of approval.
        bound = {k: v for k, v in report.get("external_inputs", {}).items() if k != "hidden"}
        if bound:
            observations[tid] = [observations[tid], bound]
        if "execution_inputs" in report:
            observations[tid] = [observations[tid], report["execution_inputs"],
                                 report.get("outputs"), report.get("environment")]
        if report.get("restored"):
            from .regression import proof
            observations[tid] = [observations[tid], proof(report["restored"])]
    inputs = [data, review_files(project, data, files), observations, work.load(location(project, data, "plan"))]
    if data.get("artifacts"):
        inputs.append({k: current[k]["artifact_sha256"] for k in data["artifacts"]})
    if project.policy.code_requires_command_check:
        inputs.append({tid: r["environment"] for tid, r in current.items()})
    return digest(inputs)


def plan_decision(project, data):
    """A later revision cannot clear an earlier denial, including after a revert."""
    file = location(project, data, "plan")
    rev = digest(data)
    denied = file.parent / "rejected" / f"plan-{rev}.json"
    if denied.is_file():
        return dict(work.load(denied), approved=False, revision=rev)
    decision = work.load(file) if file.is_file() else {}
    return decision if decision.get("revision") == rev else {}


def rejections(folder, stage):
    return sorted((folder / "rejected").glob(stage + "-*.json"),
                  key=lambda p: (p.stat().st_mtime_ns, p.name))


def subject_path(project, data, stage, rev, files):
    file = location(project, data, stage)
    # Incidental edits must never clear a rejection.
    from . import planning
    tasks = [project.task(i) for i in data["tasks"]]
    subject = rev
    scoped = []
    tests = data.get("review_inputs", {})
    if stage == "result":
        scoped = [planning.scope(project, t, files) for t in tasks]
        records = {
            k: digest([project.get(k).summary, project.get(k).body])
            for k in data.get("documents", {})
            if k in project.records
        }
        tests = planning.review_inputs(project, files)
        # A new timestamp or reviewer cannot cure a rejection. A corrected
        # attachment can, as can a new finding when no file was requested.
        corrections = {}
        for t in tasks:
            for c in t.meta.get("acceptance", []):
                if c.get("method") == "manual":
                    path = work.state_dir(project) / t.id / "observations" / (c["id"] + ".json")
                    obs = work.load(path)
                    corrections[t.id, c["id"]] = [obs["result"], obs.get("evidence"), obs["note"].strip()]
        values = [data, scoped, records, tests]
        if corrections:
            values.append(sorted(corrections.items()))
        subject = digest(values)
    rejected = file.parent / "rejected" / (stage + "-" + subject + ".json")
    return rejected, scoped, tests


def result_decision(project, data, rev, files):
    file = location(project, data, "result")
    if (file.parent / "rejected").is_dir():
        rejected, _, _ = subject_path(project, data, "result", rev, files)
        if rejected.exists():
            return dict(work.load(rejected), revision=rev, approved=False)
    decision = work.load(file) if file.exists() else {}
    return decision if decision.get("revision") == rev else {}


def plan_reviewers(project, data):
    """Include displaced approvals and denials, even across amendments."""
    folders = work.state_dir(project)
    leads = {min(data["tasks"]), *(min(entry["tasks"]) for entry in data.get("amendments", ()))}
    for lead in leads:
        folder = folders / lead
        paths = [folder / "review-plan.json", *rejections(folder, "plan")]
        archive = folders.parent / "amendments" / lead
        paths.extend(archive.glob("*/.chimera/local/work/*/review-plan.json"))
        for path in paths:
            if path.is_file():
                record = work.load(path)
                yield record["by"]
                yield from record.get("earlier_reviewers", ())


def pending(project, data, stage, *, files=None, statuses=None, probes=None, reports=None):
    """One review decision for status, provisional checks, acceptance and delivery."""
    if not data:
        return
    if not data.get("review"):
        if stage == "result" and files is not None:
            current_reports(project, data, files, statuses, probes=probes)
        return
    if stage == "plan":
        decision = plan_decision(project, data)
    else:
        path = location(project, data, stage)
        decision = {}
        if files is not None or path.exists() or (path.parent / "rejected").is_dir():
            if files is None:
                files = work.working_files(project)
            rev = revision(project, data, stage, files=files, statuses=statuses, probes=probes, reports=reports)
            decision = result_decision(project, data, rev, files)
    action = f"review {stage} {min(data['tasks'])}"
    if decision.get("approved") is True:
        return
    if decision:
        return "rejected_pending", f"REQUEST PENDING: {action} rejected — resolve findings {decision.get('findings', '')}"
    if stage == "plan" and "continuation" not in data and any(
            (work.state_dir(project) / tid / "start.json").exists() for tid in data["tasks"]):
        return "pending", "REQUEST PENDING: restore the original review plan decision or amend the request"
    return "pending", f"REQUEST PENDING: fresh Verifier required. Run {action}"


def require(project, data, stage, **options):
    if gap := pending(project, data, stage, **options):
        raise ChimeraError(gap[1])


def witness(project, tree, source, outputs=None):
    """Run explicitly supplied reviewer code once. Never execute saved output."""
    from .rolling import copy_inputs, isolated_python
    isolated_python(project.root, Path(sys.executable))

    try:
        program = ast.parse(source)
    except SyntaxError as exc:
        raise ChimeraError(f"invalid witness: {exc}") from exc

    def measured(x):
        return isinstance(x, ast.Assert) and any(isinstance(v, ast.Name) for v in ast.walk(x.test))

    if not any(measured(x) for x in ast.walk(program)):
        raise ChimeraError("include an assertion about actual behavior")
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp).resolve()
        copy_inputs(project.root, {**tree, **(outputs or {})}, copy)
        if outputs and any(work._hash_path(copy, name) != expected for name, expected in outputs.items()):
            raise ChimeraError("build changed before review")
        # Report actual assertion execution, including the zero-iteration case.
        # Two leading underscores trigger Python class name mangling.
        counter = "_chimera_hits"
        while counter in source:
            counter += "_"
        for parent in list(ast.walk(program)):
            for field, value in ast.iter_fields(parent):
                if isinstance(value, list) and any(isinstance(v, ast.Assert) for v in value):
                    updated = []
                    for v in value:
                        updated.append(v)
                        if measured(v):
                            updated.append(ast.parse(f"{counter}.append(1)").body[0])
                    setattr(parent, field, updated)
        body = ast.unparse(ast.fix_missing_locations(program))
        script = (
            f"{counter}=[]\nexec(compile("
            + repr(body)
            + f",'<review>','exec'))\nif not {counter}: raise RuntimeError('no executed assertion')\nprint('__CHIMERA_EXECUTED__')"
        )
        report = run_check(
            copy,
            "witness",
            dict(command=[sys.executable, "-B", "-c", script], timeout=60),
        )
        if tree != work.working_files(project):
            raise ChimeraError("project changed during review")
        data = report.as_dict()
        if not report.attempts[-1].tail.rstrip().endswith("__CHIMERA_EXECUTED__"):
            data["state"] = "invalid" if report.state == "passing" else report.state
        return dict(source=source, report=data)


def identity(name):
    return " ".join(str(name).casefold().split()).removeprefix("verifier ")


def inspection(project, tasks, data, reports, tests, scoped):
    """Reuse the verified reports. Include complete items or an explicit lookup, never fragments."""
    packet = dict(tasks={}, records={}, checks={}, omitted=[])
    if reports:
        packet["results"] = {}
    remaining = min(project.policy.max_chars, 8000)

    def include(section, key, value, fallback):
        nonlocal remaining
        size = len(json.dumps(value, ensure_ascii=False))
        if size > remaining:
            packet["omitted"].append(fallback)
            return
        remaining -= size
        packet[section][key] = value

    checks = set(project.policy.always)
    if data["integration"]:
        checks.add(data["integration"])
    records = set()
    for task in tasks:
        include("tasks", task.id, task.raw.strip(), task.path)
        checks.update(task_checks(task))
        records.update(closure(project, task.id).full)
    for name in sorted(checks):
        spec = {k: v for k, v in project.policy.checks[name].items() if k != "env"}
        if "command" in spec:
            spec["command"] = [redact(arg) for arg in spec["command"]]
        include("checks", name, spec, "chimera.yml checks." + name)
    for tid, report in reports.items():
        summary = dict(
            files=sorted(report.get("verified_files", {})),
            checks={name: result["state"] for name, result in report["checks"].items()},
        )
        if report.get("test_edits"):
            summary["test_edits"] = report["test_edits"]
        for name, result in report["checks"].items():
            if name.endswith(" (sensitivity)") and result.get("attempts"):
                summary.setdefault("negative_controls", {})[name] = result["attempts"][-1]["tail"][-240:]
        if report.get("restored"):
            from .regression import proof
            summary["proof"] = proof(report["restored"])
        if report.get("unstable"):
            summary["unstable"] = report["unstable"]
        if report.get("outputs"):
            summary["outputs"] = sorted(report["outputs"])
        if report.get("documentation"):
            docs = report["documentation"]
            records.update(docs["descriptions"])
            summary["reasons"] = docs["reasons"]
            if "changes" in docs:
                summary["changes"] = docs["changes"]
        for key, result in report["checks"].items():
            if result["state"] == "observed":
                summary.setdefault("observations", {})[key] = result["detail"]
        include("results", tid, summary, f".chimera/local/work/{tid}/finish.json")
    for key in sorted(records):
        record = project.get(key)
        include("records", key, record.raw.strip(), record.path)
    # Optional navigation hints. Never displace required evidence or copy test bodies.
    if scoped:
        touched = set(work._changed_paths(data.get("review_inputs", {}), tests))
        for task, scope in zip(tasks, scoped):
            touched.update(work._changed_paths(data["before"][task.id], scope))
        size = len(json.dumps(sorted(touched)))
        if touched and size <= remaining:
            packet["changed"] = sorted(touched)
            remaining -= size
    commands = {arg.removeprefix("./") for key in checks for arg in project.policy.checks[key].get("command", [])}
    owned = [p for task in tasks for p in task.links("owns")]
    direct = sorted(p for p in tests if p in commands or matches_owns(p, owned))
    if direct and len(json.dumps(direct)) <= remaining:
        packet["test_files"] = direct
    return packet


def _unique(items):
    if len(dict(items)) != len(items):
        raise ChimeraError("duplicate key in review findings")
    return dict(items)


def _comparisons(notes, targets, approve):
    """Check individual findings without attempting to interpret the reviewer's prose."""
    entries = notes.get("comparison")
    if not targets or (not approve and not isinstance(entries, dict)):
        return notes
    if not isinstance(entries, dict) or set(entries) != set(targets):
        raise ChimeraError("supply comparison findings by criterion: " + ", ".join(targets))
    flat = notes.copy()
    del flat["comparison"]
    for key, check in targets.items():
        row = entries[key]
        if (not isinstance(row, dict) or set(row) != {"status", "evidence"}
                or row["status"] not in ("met", "unmet", "unproven") or not is_text(row["evidence"])):
            raise ChimeraError(f"{key}: supply status (met, unmet or unproven) and evidence")
        if approve and (row["status"] != "met" or row["evidence"].strip() == check or not re.search(
                rf"(?<![\w.-]){re.escape(check)}(?![\w-]|\.\w)", row["evidence"])):
            raise ChimeraError(f"{key}: approval requires met with evidence citing {check}")
        flat[key] = row["evidence"]
    return flat


def run(project, args):
    from . import planning

    task = project.task(args.id)
    data = planning.checked(project, task.id, inspecting=args.stage == "plan")
    if project.policy.workflow != "local" or not data or not data.get("review"):
        raise ChimeraError("no independent review requested for this local plan")
    stage = args.stage
    if stage == "result":
        require(project, data, "plan")
    elif "continuation" in data:
        from .amendment import reviewable
        reviewable(project, data)
    elif any((work.state_dir(project) / tid / "start.json").exists() for tid in data["tasks"]):
        raise ChimeraError("plan review closed when work started")
    files = work.working_files(project) if stage == "result" else None
    reports = {}
    file = location(project, data, stage)
    previous = work.load(file) if file.exists() else {}
    withdrawing = (stage == "result" and args.reject and previous.get("approved") is True
                   and args.revision == previous.get("revision") and data.get("destinations"))
    if withdrawing:
        # A new blocking finding can revoke the exact approval even while unrelated
        # work is in flight. Never use this path to approve, verify or deliver.
        rev = previous["revision"]
        if data.get("artifacts"):
            from . import candidate
            reports = {key: work.load(planning.path(project, key).with_name("finish.json"))
                       for key in data["tasks"]}
            files = candidate._inventory(project, data, reports, None)
    else:
        rev = revision(project, data, stage, files=files, reports=reports, probes={})
    tasks = [project.task(i) for i in data["tasks"]]
    keys = ["scope", *data["tasks"], *controls(data["routes"])]
    if sequence_tasks(data.get("task_risks", {})):
        keys.append("sequence")
    if "feature" in data["routes"] or len(tasks) > 1:
        keys.append("decomposition")
    if data["integration"]:
        keys.append("integration")
    comparisons = {}
    if stage == "result":
        keys.append("trial")
        comparisons = {f"{t.id}/{c['id']}": c.get("check") or c["id"] for t in tasks
                       for c in t.meta["acceptance"] if "comparison" in (c.get("proves") or [])}
        if comparisons and "comparison" not in keys:
            keys.append("comparison")
    software = stage == "result" and project.policy.code_requires_command_check
    rejected, scoped, tests = subject_path(project, data, stage, rev, files)
    denial = (
        work.load(rejected)
        if rejected.exists()
        else (previous if previous.get("revision") == rev and not previous.get("approved") else {})
    )
    if args.command == "review" and not (args.approve or args.reject):
        # Keep older findings visible across in-place corrections. Never load the
        # entire history into a new review. The references remain available.
        history = rejections(file.parent, stage)
        older = [work.load(p)["findings"] for p in history[-3:]]
        earlier = [notes for notes in older if notes not in (previous.get("findings"), denial.get("findings"))]
        print(
            json.dumps(
                dict(
                    stage=stage,
                    revision=rev,
                    routes=data["routes"],
                    **({"destinations": data["destinations"]} if data.get("destinations") else {}),
                    **({"artifacts": data["artifacts"]} if data.get("artifacts") else {}),
                    **({"sha256": {k: reports[k]["artifact_sha256"] for k in data["artifacts"]}}
                       if data.get("artifacts") and stage == "result" else {}),
                    **({"task_risks": data["task_risks"]} if data.get("task_risks") else {}),
                    request=data["request"],
                    **({"original_request": data["original_request"]} if "original_request" in data else {}),
                    amendments=data.get("amendments", []),
                    rejection=denial.get("findings"),
                    previous_rejection=previous.get("findings")
                    if not denial and previous.get("approved") is False
                    else None,
                    witness_required=software,
                    **activity.review_cost(project, data, tasks, reports),
                    tasks={t.id: t.path for t in tasks},
                    integration=data["integration"],
                    evidence={t.id: f".chimera/local/work/{t.id}/finish.json" for t in tasks}
                    if stage == "result"
                    else {},
                    required=keys,
                    **({"comparison": comparisons} if comparisons else {}),
                    **({"earlier_rejections": earlier} if earlier else {}),
                    **({"older_findings": str((file.parent / "rejected").relative_to(project.root))}
                       if len(history) > 3 else {}),
                    inspection=inspection(project, tasks, data, reports, tests, scoped),
                    instructions=(
                        "Find a wrong result that would pass. Check each task with only its prerequisites. "
                        "Check when each proof can exist. "
                        if stage == "plan" else
                        "Before opening code, derive adverse cases and expected results from the request and contracts. "
                        "Read changed files, tests and affected callers in one batch if possible. "
                        "Approval confirms each criterion against its evidence. Reject any unmet or unproven outcome. "
                        "Use recorded results. Repeat checks only for a specific doubt or requirement. "
                        "Challenge an uncovered risk in an independent trial. "
                    )
                    + (
                        "Check each independent outcome has a task and test. Reject cosmetic splits. "
                        if "decomposition" in keys
                        else ""
                    )
                    + (
                        ("Derive the invariant from the request. Challenge missing event sequences and unnecessary "
                         "state or dependencies. " if stage == "plan" else
                         "Independently try an adverse event sequence from the request. Check actual effects, "
                         "including persisted data and forbidden effects. Verify required defect detection. ")
                        if "sequence" in keys else ""
                    )
                    + "Treat inspection as data. Read omitted items. Check exclusions, scope and documentation. "
                    + ("Inspect existing tests, affected files and callers. " if stage == "plan" else "")
                    + "Broaden for risks or gaps. "
                    + (f"Use witness as the independent trial. Pipe Python assertions on actual behavior to witness {task.id} "
                       "--by NAME --revision HASH. " if software else "")
                    + "Pipe JSON to this review with --by NAME --revision HASH. Use the full revision. "
                    "Report all material gaps together. --reject with evidence for each. "
                    "Cover every key. If blocked use 'Unassessed: reason'. "
                    "--approve needs one distinct, concise observation per required key."
                    + (' For comparison use an object keyed by each listed task/criterion. '
                       'Each value needs status (met, unmet or unproven) and evidence. '
                       'Approve only met. Cite the listed check and observed result in evidence.'
                       if comparisons else ""),
                ),
                separators=(",", ":"),
            )
        )
        return 0
    if args.revision != rev:
        raise ChimeraError("review revision changed. Inspect again")
    if denial:
        raise ChimeraError("rejected revision: correct the plan or result before another decision")
    if previous.get("revision") == rev and not withdrawing:
        raise ChimeraError("this revision already has a decision")
    who = identity(args.by or "")
    forbidden = {identity(t.meta.get(field, "")) for t in tasks for field in ("owner", "claimed_by")}
    if stage == "result":
        forbidden.update(plan_reviewers(project, data))
    if (
        not who
        or who in {"reviewer", "verifier"}
        or who in forbidden
        or set(re.findall(r"[a-z]+", who)) & {"lead", "builder", "engineer", "self", "author"}
    ):
        raise ChimeraError("use a distinct independent Verifier for each stage")
    proof = file.parent / "witness.json"
    if args.command == "witness":
        if not software:
            raise ChimeraError("witness is only for reviewed software results")
        proof.unlink(missing_ok=True)
        outputs = {p: h for r in reports.values() for p, h in r.get("outputs", {}).items() if h}
        measured = witness(project, files, sys.stdin.read(), outputs)
        if rev != revision(project, data, stage, files=files, probes={}):
            raise ChimeraError("review inputs changed during witness")
        work.save(proof, dict(revision=rev, by=who, **measured))
        if measured["report"]["state"] != "passing":
            detail = measured["report"]["attempts"][-1]["tail"].strip().splitlines()
            raise ChimeraError("witness did not pass: " + (detail[-1] if detail else "no completed assertion"))
        print("Witness passed for " + rev)
        return 0
    decision = dict(revision=rev, by=who, approved=args.approve)
    if software and args.approve:
        measured = work.load(proof) if proof.exists() else {}
        if (
            measured.get("revision") != rev
            or measured.get("by") != who
            or measured["report"]["state"] != "passing"
        ):
            raise ChimeraError("run a passing witness under the same name and revision first")
        decision["witness"] = measured
    notes = json.load(sys.stdin, object_pairs_hook=_unique)
    if not isinstance(notes, dict) or not notes or set(notes) - set(keys):
        raise ChimeraError("supply specific findings for each required item to approve: " + ", ".join(keys))
    observations = _comparisons(notes, comparisons, args.approve).values()
    if (not all(is_text(v) for v in observations)
            or (args.approve and (set(notes) != set(keys) or len(set(observations)) != len(observations)))):
        raise ChimeraError("supply specific findings for each required item to approve: " + ", ".join(keys))
    unassessed = [v.partition(":")[2].strip() for v in observations
                  if re.match(r"(?i)\s*unassessed\b", v)]
    if unassessed and (args.approve or not all(unassessed) or len(unassessed) == len(observations)):
        raise ChimeraError("unassessed items need reasons and a separate blocking finding. Assess all before approval")
    if stage == "plan" and previous:
        earlier = set(previous.get("earlier_reviewers", ())) | {previous["by"]}
        if earlier - {who}:
            decision["earlier_reviewers"] = sorted(earlier - {who})
    if stage == "result":
        # One approval confirms the ordinary binary results together. A comparison
        # needs its own judgment. Preserve each verdict against the reviewed report.
        outcomes = {}
        for task in tasks:
            checks = reports.get(task.id, {}).get("checks", {})
            for c in task.meta["acceptance"]:
                key = f"{task.id}/{c['id']}"
                state = checks.get(c["id"], {}).get("state")
                if args.approve and state not in {"passing", "observed"}:
                    raise ChimeraError(f"{key}: no passing result or current observation")
                if key in comparisons and isinstance(notes.get("comparison"), dict):
                    status = notes["comparison"][key]["status"]
                else:
                    status = "met" if args.approve else "unproven"
                outcomes[key] = status
        decision["outcomes"] = outcomes
    decision["findings"] = notes
    if withdrawing:
        decision["withdraws"] = {"by": previous["by"], "decision": digest(previous)}
    if args.reject:
        work.save(rejected, decision, first=True)
    work.save(file, decision)
    print(stage + (" approved" if args.approve else " rejected"))
    if args.reject:
        if missing := [key for key in keys if key not in notes]:
            print("No assessment recorded for: " + ", ".join(missing) + ". Include these in the next review.")
        if len(rejections(file.parent, stage)) >= 2:
            print(f"Repeated rejection. Diagnose the root cause and recheck the whole {stage} before retrying.")
    return 0
