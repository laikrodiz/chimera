"""Small action interface for the local workflow."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import (
    VERSION,
    contract,
    install,
    profiles,
    routes,
    selection,
    tasks,
    views,
    waves,
    workflow,
)
from .journal import locked, require, snapshot, valid_name
from .records import ChimeraError, Project, matches


def read():
    data = json.load(sys.stdin, object_pairs_hook=selection.strict)
    require(isinstance(data, dict), "pipe one JSON object")
    return data


def execute(args):
    root = args.root.resolve()
    op = args.action
    readonly = op in {
        "brief",
        "status",
        "history",
        "review",
        "finish",
        "evidence",
        "permit",
        "routes",
        "doctor",
    }
    if root.parts[-4:-1] == (".chimera", "local", "worktrees"):
        require(
            readonly, "Engineer worktree. Run workflow commands from the lead project"
        )
    if op != "start" and contract.host_intent() in contract.READ_ONLY:
        require(readonly and op != "permit", "host requested read-only work")
    if op == "init":
        return install.init(root, args.kind, args.upgrade, args.host_contract)
    if op == "doctor":
        return install.doctor(root)
    if op == "routes":
        return {
            "routes": {k: routes.describe(k, v) for k, v in routes.ROUTES.items()},
            "read_only": sorted(contract.READ_ONLY),
            "risks": routes.RISKS,
        }
    if op == "start":
        data = read()
        if (
            contract.host_intent() in contract.READ_ONLY
            or data.get("route") in contract.READ_ONLY
            or data.get("intent") in contract.READ_ONLY
        ):
            return dict(
                status="READ_ONLY",
                next="Explain findings without edits or task creation.",
            )
    project = Project(root)
    require(
        project.policy.workflow == "local",
        "GitHub mode requires its protected workflow",
    )
    require(
        project.policy.skills_root == ".agents/skills/chimera", "unsupported skill path"
    )
    require(not project.broken, f"broken project records: {project.broken}")
    if op == "prepare":
        return selection.prepare(
            project, contract.original({}), read(), snapshot(project)
        )
    if op != "start" and not (root / ".chimera/local/precision.sqlite").exists():
        if op == "brief":
            return views.brief(project, None, None, args.inspect)
        if op == "status":
            return dict(status="IDLE")
        if op == "history":
            return []
        raise ChimeraError("no current request")
    with locked(root, readonly) as j:
        job = j.job
        if op == "status" and not job:
            return dict(status="IDLE")
        if op == "history":
            return [
                {
                    "event": kind,
                    "id": item["id"],
                    "revision": item["revision"],
                    "status": item["status"],
                }
                for kind, raw in j.db.execute(
                    "SELECT kind,data FROM events ORDER BY seq"
                )
                for item in [json.loads(raw)]
            ]
        tree = snapshot(project)
        if op == "brief":
            return views.brief(project, tree, job, args.inspect)
        if op == "start":
            job = contract.start(project, j, data, tree)
            j.save("start", job)
        else:
            require(job, "no current request")
            if op in {
                "wave",
                "integrate",
                "step",
                "reopen",
                "permit",
                "challenge",
                "check",
                "decide",
                "witness",
                "review",
                "finish",
            }:
                selection.confirm(project, job)
            if op == "release":
                return waves.release(j, job, args.task)
            if job.get("workers"):
                require(
                    op not in {"amend", "reopen", "step", "permit", "check"},
                    "integrate or release outstanding workers first",
                )
            if op == "wave":
                return waves.launch(project, j, job, tree, args.tasks)
            if op == "integrate":
                return waves.integrate(project, j, job, tree, args.task)
            if op in {"decide", "witness", "permit"}:
                contract.guard(project, job, tree)
            if op in {"step", "check"} and job["status"] in {
                "BUILD",
                "REVIEW",
                "FAILED",
                "CHECKED",
                "UNKNOWN",
            }:
                if contract.escalate(project, j, job, tree):
                    return workflow.packet(job, tree)
            if op == "step":
                return tasks.advance(
                    project, j, job, tree, args.task, args.serial_reason
                )
            if op == "reopen":
                return tasks.reopen(j, job, tree, args.task)
            if op == "permit":
                path = valid_name(args.path)
                require(
                    contract.host_intent() not in contract.READ_ONLY
                    and job["status"] == "BUILD",
                    "write not allowed in this phase",
                )
                require(
                    (root / path).resolve() == root / path
                    and matches(path, job["owns"]),
                    "outside declared scope",
                )
                require(
                    not (
                        set(routes.inferred(project, [path]))
                        - set(job["risks"])
                        - {job["route"]}
                    ),
                    "new risk. Obtain review first",
                )
                tasks.permit(job, path)
                return dict(status="ALLOWED", path=path, revision=job["revision"])
            if op == "cancel":
                require(
                    job["status"] not in {"VERIFIED", "AUTO_VERIFIED", "CANCELLED"}
                    and args.reason.strip(),
                    "need active work and reason",
                )
                job["status"] = "CANCELLED"
                job["reason"] = args.reason
                j.save("cancel", job)
                return dict(status="CANCELLED")
            if op == "challenge":
                workflow.challenge(j, job, tree, args.reason)
            elif op == "amend":
                contract.amend(project, j, job, read(), tree)
                j.save("amend", job)
            elif op == "check":
                workflow.check(project, j, job, tree)
            elif op == "decide":
                workflow.decide(j, job, tree, read())
            elif op == "review":
                require(
                    job["status"] in ("PLAN", "REVIEW", "CHECKED")
                    and not selection.checked(job)
                    and contract.current(job, tree),
                    "no current review",
                )
                contract.guard(project, job, tree)
                packet = workflow.packet(job, tree, True)
                if args.inspect:
                    return views.inspect_review(packet, project, tree, j, job)
                return packet
            elif op == "witness":
                return workflow.witness(
                    project,
                    j,
                    job,
                    tree,
                    args.by,
                    None if args.check else sys.stdin.read(),
                    args.check,
                )
            elif op == "finish":
                require(
                    (
                        job["status"] in {"VERIFIED", "AUTO_VERIFIED"}
                        or selection.checked(job)
                    )
                    and contract.current(job, tree),
                    "not verified. Run status",
                )
                contract.guard(project, job, tree)
            elif op == "evidence":
                return dict(
                    verification=job.get("verification"),
                    shadow=job.get("shadow", []),
                    dispute=job.get("dispute"),
                    proof=job["proof"],
                    failure=job.get("failure"),
                    decisions=job["decisions"],
                    witnesses=job["witnesses"],
                    steps=job.get("steps", {}),
                    step_failure=job.get("step_failure"),
                    current=contract.current(job, tree),
                )
        packet = workflow.packet(job, tree)
        if op == "finish":
            packet.pop("next", None)
        if op in ("start", "amend") and args.short:
            packet.pop("playbooks")
            return packet
        return views.receipt(packet) if getattr(args, "short", False) else packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--kind", choices=profiles.KINDS, default="software")
    init.add_argument("--upgrade", action="store_true")
    init.add_argument("--host-contract")
    sub.add_parser("prepare")
    for action in (
        "routes",
        "doctor",
        "brief",
        "start",
        "review",
        "decide",
        "check",
        "finish",
        "status",
        "amend",
        "history",
        "evidence",
    ):
        action_parser = sub.add_parser(action)
        if action in ("brief", "review"):
            action_parser.add_argument(
                "--inspect",
                action="store_true",
                help="Include bounded text inputs with explicit omissions.",
            )
        if action in ("start", "amend", "check", "finish", "decide"):
            action_parser.add_argument(
                "--short",
                action="store_true",
                help="Compact receipt. Does not change verification.",
            )
    sub.add_parser("wave").add_argument("tasks", nargs="*")
    step = sub.add_parser("step")
    step.add_argument("task")
    step.add_argument("--serial-reason", help="Why parallel execution is unavailable")
    for name in ("reopen", "integrate", "release"):
        sub.add_parser(name).add_argument("task")
    sub.add_parser("permit").add_argument("path")
    witness = sub.add_parser("witness")
    witness.add_argument("by")
    witness.add_argument("--check")
    sub.add_parser("challenge").add_argument("reason")
    sub.add_parser("cancel").add_argument("reason")
    args = parser.parse_args()
    try:
        result = execute(args)
    except (
        OSError,
        ValueError,
        TypeError,
        SyntaxError,
        KeyError,
        OverflowError,
        sqlite3.Error,
        ChimeraError,
    ) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return int(
        (
            isinstance(result, dict)
            and result.get("status") == "ESCALATED"
            and args.action in {"check", "step"}
        )
        or (args.action in {"step", "integrate"} and "error" in result)
        or (args.action == "check" and result["status"] == "FAILED")
        or (args.action == "witness" and result["state"] != "passing")
    )
