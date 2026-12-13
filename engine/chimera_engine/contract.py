"""The original message is always an obligation. Extra duties can share any exact span."""

import os
from pathlib import Path

from . import evidence, routes, selection, tasks
from .journal import changes, require, valid_name
from .records import digest, is_text, matches, path_matching_rules

READ_ONLY = {
    "review",
    "design",
    "priorities",
    "outcomes",
    "discuss",
    "plan",
    "investigate",
}
FIELDS = {
    "request",
    "owns",
    "route",
    "also",
    "risks",
    "rules",
    "checks",
    "tasks",
    "integration",
    "requirements",
    "plan",
    "by",
    "intent",
    "independent_review",
    "parallelism",
}
PLANS = {"feature", "product"}
COMPLETED = {"VERIFIED", "AUTO_VERIFIED", "CANCELLED", "CHECKED"}


def host_intent():
    intent = os.environ.get("CHIMERA_INTENT", "implement")
    require(
        intent in READ_ONLY or intent in {"implement", "release"}, "unknown host intent"
    )
    return intent


def original(data):
    message = data.get("request")
    external = os.environ.get("CHIMERA_REQUEST_FILE")
    if external:
        text = Path(external).read_bytes().decode()
        require(message is None or message == text, "original request mismatch")
        message = text
    require(is_text(message), "provide verbatim request or CHIMERA_REQUEST_FILE")
    return message


def sequence(data, key):
    v = data.get(key, [])
    require(isinstance(v, list), f"{key} must be an array")
    return v


def add_sources(job, data):
    msg = original(data)
    job["messages"].append(msg)
    items = job["requirements"]
    items.append(dict(message=len(job["messages"]), quote=msg, expect=msg))
    for row in sequence(data, "requirements"):
        require(
            isinstance(row, dict)
            and set(row) == {"quote", "expect"}
            and is_text(row["quote"])
            and row["quote"] in msg
            and is_text(row["expect"]),
            "requirements need exact quote and observable expect",
        )
        items.append(dict(row, message=len(job["messages"])))
    job["origin"].append("file" if os.environ.get("CHIMERA_REQUEST_FILE") else "lead")


def configure(project, job, tree):
    name = job["route"]
    mode = job.setdefault("parallelism", project.policy.parallelism)
    require(mode in ("auto", "off", "on"), "parallelism must be off, auto or on")
    require(
        project.policy.parallelism != "off" or mode == "off",
        "project parallelism is off",
    )
    owns = job["owns"]
    require(owns and all(valid_name(x) for x in owns), "list owned paths")
    for pattern in owns:
        path = project.root / pattern
        require(path.resolve() == path, "do not follow symbolic links in owned paths")
    paths = tasks.scope(job)
    inferred = routes.inferred(project, paths, patterns=True)
    require(all(x in routes.RISKS for x in job["risks"]), "unknown risk")
    job["risks"] = sorted(set(job["risks"] + inferred))
    selection.collect(job)
    work = set(job["work"])
    spec = routes.combine(name, job["risks"], job["also"])
    require(
        name != "direct"
        or (
            len(owns) == 1
            and not job["risks"]
            and owns[0] in tree
            and not any(ch in owns[0] for ch in "*?[")
        ),
        "direct needs one existing, covered, low-risk file",
    )
    require(all(x in project.policy.checks for x in job["checks"]), "unknown check")
    evidence.validate(job["rules"], tree)
    controls = list(spec.controls)
    matched = [r for r, _ in path_matching_rules(project, paths, is_patterns=True)]
    matched.extend(
        r
        for r in project.records.values()
        if r.type in ("rule", "policy", "decision")
        and "global" in r.links("scope")
        and project.effective(r)
        and project.is_current(r)
    )
    if any(record.meta.get("critical") for record in matched):
        job["controlled"] = True
    review = "on" if job.get("review_requested") else project.policy.independent_review
    sensitive = bool(
        job.get("tasks") or job.get("controlled")
    ) or routes.requires_review(work, job["risks"], spec.mode)
    needs_plan = bool(
        review == "on" or sensitive or work & PLANS or job.get("plan_floor")
    )
    job["plan_floor"] = needs_plan
    if needs_plan:
        require(
            is_text(job["plan"]),
            "Include a nonempty plan string with the proposed change, affected callers and verification before edits.",
        )
    if work & PLANS:
        controls.extend(["outcomes", "compatibility", "acceptance"])
    if job["risks"] or name in routes.RISKS:
        controls.append("risk")
    if "release" in work:
        controls.append("authorization")
    job["policies"] = {r.id: r.path for r in matched}
    require(name != "direct" or not matched, "policy requires recorded review")
    for record in matched:
        for c in record.meta.get("acceptance", []):
            if c.get("method") == "automated":
                require(
                    c.get("check") in project.policy.checks, "undefined policy check"
                )
                if c["check"] not in job["checks"]:
                    job["checks"].append(c["check"])
            elif c.get("method") == "manual":
                require(c.get("evidence"), "missing policy evidence paths")
                for path in c["evidence"]:
                    if ["exists", path] not in job["rules"]:
                        job["rules"].append(["exists", valid_name(path)])
                require(
                    not record.meta.get("critical"),
                    "critical manual policy needs external human acceptance",
                )
    required = {f"R{i}": r["expect"] for i, r in enumerate(job["requirements"], 1)}
    required["scope"] = (
        "Check authority, rules, exclusions and preserved behavior. Reject missing work types, risks or capabilities."
    )
    required.update({c: c for c in controls})
    required.update({"policy/" + k: v for k, v in job["policies"].items()})
    tasks.configure(project, job, tree, required)
    if job.get("controlled"):
        required["impact"] = (
            "Resolve uncertainty and check controlled changes against their authority."
        )
    selection.select(project, job, needs_plan, review, sensitive)
    job["required"] = required
    job["playbooks"] = list(spec.skills)
    for skill in spec.skills:
        resolution = project.policy.resolve_skill(project.root, skill)
        require("error" not in resolution, resolution.get("error"))
    job["status"] = "PLAN" if job["verification"]["enforced"] == "V3" else "BUILD"
    job["plan_tree"] = digest(tree)
    job["contract"] = digest(
        {
            k: job[k]
            for k in (
                "id",
                "messages",
                "requirements",
                "owns",
                "risks",
                "route",
                "work",
                "host",
                "exact",
                "verification",
                "plan",
                "checks",
                "rules",
                "required",
                "generation",
                "plan_tree",
                "tasks",
                "integration",
                "parallelism",
            )
        }
    )
    job["revision"] = job["contract"]
    job["decisions"] = {}
    job["witnesses"] = {}
    job["proof"] = None
    job["failure"] = None


def start(project, journal, data, tree):
    require(not set(data) - FIELDS, "unknown start fields")
    require(
        data.get("independent_review", "on") == "on",
        "requests may only enable independent review",
    )
    name = data.get("route")
    require(
        name in routes.ROUTES and name not in READ_ONLY,
        "select an implementation route from routes",
    )
    require(
        data.get("intent", "implement") in {"implement", "release"}, "unknown intent"
    )
    require(
        not journal.job or journal.job["status"] in COMPLETED,
        "active request. Resume, amend or cancel first",
    )
    actor = os.environ.get("CHIMERA_ACTOR")
    by = data.get("by", actor or "lead")
    require(not actor or actor == by, "lead identity mismatch")
    require(is_text(by), "invalid lead")
    job = dict(
        id=f"W{journal.seq + 1}",
        generation=1,
        review_requested="independent_review" in data,
        parallelism=data.get("parallelism", project.policy.parallelism),
        route=name,
        also=sequence(data, "also"),
        lead=by.strip().casefold(),
        actor_bound=bool(actor),
        before=tree,
        origin=[],
        messages=[],
        requirements=[],
        plan=data.get("plan", ""),
        tasks=sequence(data, "tasks"),
        integration=data.get("integration"),
        **{k: sequence(data, k) for k in ("owns", "risks", "rules", "checks")},
    )
    add_sources(job, data)
    selection.bind(project, job)
    if data.get("intent") == "release":
        job["also"].append("release")
    configure(project, job, tree)
    journal.remember(
        project.root,
        tree,
        job["owns"] + [rule[1] for rule in job["rules"] if rule[0] == "signature"],
    )
    return job


def amend(project, journal, job, data, tree):
    require(
        not set(data) - (FIELDS - {"by", "intent", "route"} | {"reason", "supersede"}),
        "unknown amendment fields",
    )
    require(is_text(data.get("reason")), "give the reason for the amendment")
    require(job["status"] != "CANCELLED", "cancelled")
    if job["status"] == "CLARIFY":
        require(
            "request" in data
            and original(data).strip() not in {m.strip() for m in job["messages"]},
            "ask the user and amend with their new answer",
        )
    if "independent_review" in data:
        require(
            data["independent_review"] == "on",
            "requests may only enable independent review",
        )
        job["review_requested"] = True
    delta = guard(project, job, tree)
    if job.get("pending_risks"):
        require(not delta, "restore pre-plan inputs first")
        job["risks"] = sorted(set(job["risks"] + job.pop("pending_risks")))
    if "request" not in data:
        selection.confirm(project, job, amending=True)
    require(
        all(matches(x, job["owns"]) for x in delta),
        "restore out-of-scope changes before expanding scope",
    )
    require(
        "request" in data
        or job["status"] == "ESCALATED"
        or ("independent_review" in data and job["verification"]["enforced"] != "V3")
        or any(
            k in data and data[k] != job.get(k)
            for k in ("tasks", "integration", "parallelism")
        )
        or data.get("plan", job["plan"]) != job["plan"]
        or any(
            v not in job[k]
            for k in ("owns", "risks", "rules", "checks", "also")
            for v in sequence(data, k)
        ),
        "amendment must change the contract",
    )
    job["reason"] = data["reason"]
    job["generation"] += 1
    if "request" in data:
        require(
            job["origin"][-1] != "file" or os.environ.get("CHIMERA_REQUEST_FILE"),
            "host original required for corrections",
        )
        add_sources(job, data)
        selection.bind(project, job)
    else:
        require(
            not {"requirements", "supersede"} & set(data),
            "new obligations or corrections need the exact new message",
        )
    for rid in sequence(data, "supersede"):
        require(
            is_text(rid)
            and rid in job["required"]
            and rid.startswith("R")
            and rid[1:].isdigit(),
            "unknown superseded obligation",
        )
        original_item = job["requirements"][int(rid[1:]) - 1]
        original_item["superseded_by"] = len(job["messages"])
    if "parallelism" in data:
        job["parallelism"] = data["parallelism"]
    for key in ("plan", "tasks", "integration"):
        if key in data:
            job[key] = data[key]
        else:
            job.setdefault(key, [] if key == "tasks" else None)
    for k in ("owns", "risks", "rules", "checks", "also"):
        job[k] += sequence(data, k)
    previous_work = set(job["work"])
    configure(project, job, tree)
    if delta and job["status"] == "PLAN":
        require(
            not (set(job["work"]) - previous_work) and not job.get("controlled"),
            "restore inputs before expanding reviewed work",
        )
    for i, r in enumerate(job["requirements"], 1):
        if r.get("superseded_by"):
            job["required"][f"R{i}"] = (
                f"Verify only the correction in message {r['superseded_by']} supersedes the earlier instruction. Preserve unrelated duties."
            )
    require(
        not (job["status"] == "PLAN" and delta and not job.get("approved_scope")),
        "restore pre-plan inputs first",
    )
    for rule in sequence(data, "rules"):
        if rule[0] in ("signature", "unchanged"):
            require(
                rule[1] in job["before"]
                and tree.get(rule[1]) == job["before"][rule[1]],
                "restore the original before adding preservation rules",
            )
    journal.remember(
        project.root,
        tree,
        sequence(data, "owns")
        + [rule[1] for rule in sequence(data, "rules") if rule[0] == "signature"],
    )


def guard(project, job, tree):
    if job["status"] == "CLARIFY":
        require(
            current(job, tree) or tree == job["before"],
            "restore the reviewed inputs or original baseline before clarification",
        )
    changed = changes(job["before"], tree)
    for name in changed:
        valid_name(name)
        require(matches(name, job["owns"]), f"out of scope: {name}")
    require(
        not any(x in job["policies"].values() for x in changed),
        "cannot revise governing records inside their own scope",
    )
    new = set(routes.inferred(project, changed)) - set(job["risks"]) - {job["route"]}
    require(
        not new,
        f"new risks {sorted(new)}. Restore affected changes and amend before proceeding",
    )
    if job["status"] == "PLAN" or (
        job["status"] in {"FAILED", "UNKNOWN"}
        and job.get("outcome", {}).get("phase") == "PLAN"
    ):
        require(digest(tree) == job["plan_tree"], "work changed before plan approval")
    return changed


def current(job, tree):
    if job["status"] == "PLAN" or (job["status"] == "CLARIFY" and not job["proof"]):
        return digest(tree) == job["plan_tree"]
    if job.get("failure"):
        return digest(tree) == job["failure"]["tree"]
    if job["proof"]:
        return digest(tree) == job["proof"]["tree"]
    return True


def escalate(project, journal, job, tree):
    """Latch unforeseen risk at a write checkpoint, even if the edit is undone."""
    new = sorted(
        set(routes.inferred(project, changes(job["before"], tree))) - set(job["work"])
    )
    if not new:
        return False
    job.update(
        status="ESCALATED",
        pending_risks=new,
        proof=None,
        failure=None,
        witnesses={},
        decisions={},
        plan_floor=True,
    )
    job["verification"] = dict(
        candidate="V3", enforced="V3", reason="new risk", would_skip=[]
    )
    job["revision"] = digest([job["revision"], new, journal.seq])
    journal.save("escalate", job)
    return True
