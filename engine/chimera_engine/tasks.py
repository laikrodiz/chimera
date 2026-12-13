"""Product increments with optional parallel assignments. One plan and one combined result review per request."""

import os
import re

from . import evidence
from .journal import changes, require, snapshot, valid_name
from .records import digest, is_text, matches
from .verify import run_check


def scope(job):
    """Include explicit task files when resolving policies for a broad request."""
    items = job.get("tasks", [])
    require(isinstance(items, list), "tasks must be a list")
    files = []
    for task in items:
        require(
            isinstance(task, dict) and isinstance(task.get("owns"), list),
            "each task needs an owns list",
        )
        files.extend(valid_name(name) for name in task["owns"])
    return list(dict.fromkeys(job["owns"] + files))


def configure(project, job, tree, required):
    items = job.get("tasks", [])
    mandatory = (
        "product" in job.get("work", [job["route"]])
        or job.get("require_tasks")
        or os.getenv("CHIMERA_REQUIRE_TASKS") == "1"
    )
    require(isinstance(items, list), "tasks must be a list")
    if not items and not mandatory and job.get("integration") is None:
        return
    require(job["route"] != "direct", "direct cannot contain multiple tasks")
    require(
        len(items) >= 2,
        "Supply at least two tasks and integration. Read references/tasks.md.",
    )
    integration = job.get("integration")
    require(
        isinstance(integration, dict)
        and set(integration) - {"covers"} == {"check", "expect"},
        "integration needs check and expect",
    )
    ids = set()
    features = set()
    owners = {}
    ancestors = {}
    checks = set()
    expectations = set()
    quotes = set()
    for task in items:
        require(
            isinstance(task, dict)
            and set(task) - {"covers"}
            == {"id", "feature", "quote", "owns", "expect", "after", "check"},
            "each task needs id, feature, quote, owns, expect, after, check",
        )
        name = task["id"]
        require(
            is_text(name)
            and re.fullmatch(r"[a-zA-Z0-9_-]+", name)
            and name != "integration"
            and name not in ids,
            "invalid or duplicate task id",
        )
        needs = task["after"]
        require(
            isinstance(needs, list)
            and all(is_text(d) and d in ids for d in needs)
            and len(needs) == len(set(needs)),
            f"{name} must depend only on distinct earlier tasks",
        )
        ancestors[name] = set(needs).union(*(ancestors[d] for d in needs))
        ids.add(name)
        require(is_text(task["feature"]), "name the capability")
        features.add(" ".join(task["feature"].casefold().split()))
        quote = task["quote"]
        require(
            is_text(quote) and any(quote in msg for msg in job["messages"]),
            "quote an exact part of the original request",
        )
        quotes.add(quote)
        paths = task["owns"]
        require(isinstance(paths, list) and paths, "declare task files")
        for path in paths:
            valid_name(path)
            require(
                not any(c in path for c in "*?[") and matches(path, job["owns"]),
                "task owns literal files inside request scope",
            )
            require(
                path not in owners or owners[path] in ancestors[name],
                f"{path} is shared. Declare its earlier owner as a dependency",
            )
            owners[path] = name
    if "product" in job.get("work", [job["route"]]):
        require(len(features) >= 2, "product needs distinct capabilities")
    available = {
        f"R{i}"
        for i, item in enumerate(job["requirements"], 1)
        if "superseded_by" not in item
    }
    covered = set()
    for entry in [*items, integration]:
        refs = entry.get("covers", [])
        require(
            isinstance(refs, list)
            and all(is_text(r) and r in available for r in refs)
            and len(set(refs)) == len(refs),
            "covers must list distinct current requirement IDs",
        )
        covered.update(refs)
    for i, item in enumerate(job["requirements"], 1):
        if (
            "superseded_by" not in item
            and item["quote"] != job["messages"][item["message"] - 1]
        ):
            require(
                item["quote"] in quotes or f"R{i}" in covered,
                f"Map R{i} with covers on its task or integration. The full request is R1, extra requirements start at R2.",
            )
    for task in [*items, integration]:
        key = "task/" + task["id"] if "id" in task else "integration"
        expect = task["expect"]
        require(
            is_text(expect) and expect.strip().casefold() not in expectations,
            "give each task and integration a distinct observable outcome",
        )
        expectations.add(expect.strip().casefold())
        check = task["check"]
        require(
            is_text(check) and check not in checks,
            "each task and integration need a distinct check",
        )
        checks.add(check)
        if check not in project.policy.checks:
            require(
                check in task.get("owns", owners)
                and check.startswith("tests/")
                and check.endswith(".py"),
                f"{check} must be a configured check or an owned tests/*.py assertion file",
            )
            require(
                owners[check] == task.get("id", items[-1]["id"]),
                "write each assertion file once in its task, integration in the last task",
            )
        required[key] = expect
    require(
        set(changes(job["before"], tree)) <= set(owners),
        "amendment would orphan previously changed files",
    )
    job["require_tasks"] = True
    job.pop("step_failure", None)
    job["replay"] = sorted(set(job.get("steps", {})) | set(job.get("replay", [])))
    job["steps"] = {}
    job["checkpoint"] = tree


def available(job):
    return unblocked(job) if job["status"] == "BUILD" else []


def unblocked(job):
    """Dependency order only. A preview never authorizes a write."""
    return [
        t["id"]
        for t in job["tasks"]
        if t["id"] not in job["steps"]
        and t["id"] not in job.get("workers", {})
        and set(t["after"]) <= job["steps"].keys()
    ]


def active(job):
    return next((t for t in job["tasks"] if t["id"] not in job["steps"]), None)


def permit(job, path):
    if job.get("tasks"):
        t = active(job)
        require(t and path in t["owns"], "outside active task")


def measure(project, tree, task):
    name = task["check"]
    if name in project.policy.checks:
        result = run_check(project.root, name, project.policy.checks[name]).as_dict()
        require(snapshot(project) == tree, "task check changed inputs")
    else:
        require(name in tree, f"missing assertion file {name}")
        data = (project.root / name).read_bytes()
        require(digest(data) == tree[name][0], "test changed during inspection")
        source = data.decode("utf-8")
        result = evidence.witness(project, tree, source)["report"]
        result["check"] = name
    return result


def diagnosis(report):
    if report["state"] == "invalid":
        return f"{report['check']} must execute a Python assertion on an actual result and return normally. Avoid unittest.main() and early exits."
    tail = report["attempts"][-1]["tail"].strip().splitlines()
    return f"{report['check']} {report['state']}: " + (
        tail[-1][-300:] if tail else "see evidence"
    )


def advance(project, j, job, tree, name, serial_reason=None):
    from .contract import guard

    require(
        job.get("tasks") and job["status"] == "BUILD", "approved task plan required"
    )
    guard(project, job, tree)
    t = active(job)
    require(t and t["id"] == name, "complete the active task first")
    if job.get("parallelism", "off") != "off" and len(available(job)) > 1:
        require(
            is_text(serial_reason),
            "Multiple tasks ready. Use step ID --serial-reason for sequential work or run wave before editing.",
        )
    changed = changes(job["checkpoint"], tree)
    require(
        set(changed) <= set(t["owns"]),
        "changes outside active task. Restore them before continuing",
    )
    require(changed or name in job["replay"], "task has no changes")
    return record(
        j, job, tree, name, changed, test_step(project, job, tree, name), serial_reason
    )


def test_step(project, job, tree, name):
    t = next(x for x in job["tasks"] if x["id"] == name)
    distinct(
        project,
        tree,
        [x for x in job["tasks"] if x["id"] in job["steps"] or x["id"] == name],
    )
    return measure(project, tree, t)


def record(j, job, tree, name, changed, result, serial_reason=None):
    if result["state"] != "passing":
        job["step_failure"] = dict(task=name, tree=digest(tree), report=result)
        j.save("failed-step/" + name, job)
        return dict(progress(job), error=diagnosis(result))
    job.pop("step_failure", None)
    job["steps"][name] = dict(tree=digest(tree), changed=changed, report=result)
    if serial_reason:
        job["steps"][name]["serial_reason"] = serial_reason
    job["checkpoint"] = tree
    j.save("step/" + name, job)
    return progress(job)


def reopen(j, job, tree, name):
    require(
        job.get("tasks")
        and name in job["steps"]
        and job["status"] not in {"CANCELLED", "PLAN", "ESCALATED", "CLARIFY"},
        "reopen a completed task",
    )
    require(tree == job["checkpoint"], "restore edits since last step before reopening")
    if job["status"] in {"FAILED", "UNKNOWN"} and not job.get("failure"):
        job["rejected_tree"] = digest(tree)
    job["replay"] = sorted(set(job["steps"]) | set(job["replay"]))
    for t in reversed(job["tasks"]):
        job["steps"].pop(t["id"], None)
        if t["id"] == name:
            break
    job.pop("step_failure", None)
    job.update(status="BUILD", proof=None, witnesses={}, failure=None)
    job["decisions"].pop("REVIEW", None)
    job["revision"] = digest([job["contract"], j.seq + 1])
    j.save("reopen/" + name, job)
    return progress(job)


def wave_instruction(mode, first):
    if mode == "on":
        return "Run wave (python3 .chimera/chimera.py wave) for ready tasks. A read-only .git works. If unavailable, use step ID --serial-reason with the reason."
    return (
        f"Prefer sequential work. Edit only {first} and run step {first} --serial-reason with a short reason. "
        "Only if substantial independent work with stable interfaces clearly saves more time than "
        "coordination, setup and integration cost, run python3 .chimera/chimera.py wave before editing. "
        "A read-only .git works."
    )


def progress(job):
    t = active(job)
    workers = {n: w["root"] for n, w in job.get("workers", {}).items()}
    ready = available(job)
    mode = job.get("parallelism", "off")
    choice = len(ready) > 1 and mode != "off"
    if workers:
        action = "Run integrate ID as each Engineer finishes."
        if ready:
            action += (
                " Dispatch newly ready tasks with wave."
                if mode == "on"
                else " Add a worker with wave only if the remaining overlap justifies coordination."
            )
    elif choice:
        action = wave_instruction(mode, ready[0])
    elif t:
        action = (
            f"Edit only {t['owns']}. Run python3 .chimera/chimera.py step {t['id']}."
        )
    else:
        action = "Run python3 .chimera/chimera.py check --short for all tasks and integration."
    return dict(
        parallelism=mode,
        status=job["status"],
        ready=ready,
        workers=workers,
        completed=[v["id"] for v in job["tasks"] if v["id"] in job["steps"]],
        active=t["id"] if t and ready and not workers and not choice else None,
        next=action,
    )


def ready(job, tree):
    require(not active(job), "unfinished tasks. Use step ID before check")
    require(
        job["checkpoint"] == tree,
        "unrecorded edits. Restore edits and reopen the affected task",
    )
    require(
        job.get("rejected_tree") != digest(tree),
        "correct the rejected work before resubmitting",
    )


def distinct(project, tree, items):
    seen = set()
    for t in items:
        name = t["check"]
        if name in project.policy.checks:
            spec = project.policy.checks[name]
            key = digest(spec["command"] if "command" in spec else spec)
        else:
            require(name in tree, f"missing assertion file {name}")
            key = tree[name][0]
        require(key not in seen, f"duplicate task or integration check: {name}")
        seen.add(key)


def combined(project, job, tree, results):
    distinct(project, tree, [*job["tasks"], job["integration"]])
    reports = {}
    for task in [*job["tasks"], job["integration"]]:
        name = task["check"]
        if name not in results["checks"]:
            report = measure(project, tree, task)
        else:
            report = results["checks"][name]
        require(report["state"] == "passing", diagnosis(report))
        reports[task.get("id", "integration")] = report
    results["tasks"] = reports


def describe(job, out):
    info = progress(job)
    out.update(
        tasks=job["tasks"],
        integration=job["integration"],
        active=info["active"],
        completed=info["completed"],
        ready=info["ready"],
        parallelism=info["parallelism"],
        workers=info["workers"],
    )
    # The Verifier gets the BUILD receipt. The Lead needs the next action before delegation.
    if out["status"] == "PLAN" and "verifier" in out and info["parallelism"] != "off":
        pending = unblocked(job)
        if len(pending) > 1:
            out["after_approval"] = pending
            out["next"] += (
                " After approval, the Lead must choose how to build. "
                + wave_instruction(info["parallelism"], pending[0])
            )
    reasons = {
        key: step["serial_reason"]
        for key, step in job["steps"].items()
        if "serial_reason" in step
    }
    if (
        out["status"] == "PLAN"
        and "verifier" not in out
        and info["parallelism"] != "off"
    ):
        out["next"] = (
            "Check dependencies. A final combined test alone does not require sequential work. "
            "Waves support a read-only .git via a private registry. " + out["next"]
        )
    if reasons:
        out["serial_reasons"] = reasons
        if out["status"] == "REVIEW" and "verifier" not in out:
            out["next"] = (
                "Check serial reasons against the policy and actual work. Waves support a read-only .git. "
                + out["next"]
            )
    if job["proof"]:
        out["task_checks"] = {k: v["state"] for k, v in job["proof"]["tasks"].items()}
    if out["status"] == "BUILD":
        out["next"] = info["next"]
    if out["status"] in {"PLAN", "REVIEW"} and "decide --short" in out["next"]:
        out["next"] = (
            "Check that tasks cover every requested capability, their order, and a real combined scenario. Reject omissions or superficial checks. "
            + out["next"]
        )
