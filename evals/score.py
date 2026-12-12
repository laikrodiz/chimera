"""Grade completed projects from outside the agent's checkout. Preserve every attempt."""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from bench import b, cases
from meter import meter


def invoke(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60)


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def grade(key, entry):
    case, arm = key.split("-")
    d = b / "runs" / key
    prompt, files = cases[case]
    meta = entry["stats"]
    log = [
        json.loads(line)
        for line in (b / "logs" / (key + ".jsonl")).read_text().splitlines()
    ]
    receipt = meta.get("usage")
    row = dict(
        arm=arm, case=case, seconds=meta["elapsed"], exit=meta["rc"], passed=False
    )
    if not receipt:
        return row
    events = [e["item"] for e in log if e["type"] == "item.completed"]
    spawned = {
        tid
        for e in events
        if e.get("tool") == "spawn_agent"
        for tid in e["receiver_thread_ids"]
    }
    assert spawned == {agent["thread"] for agent in entry["children"]}, key
    lead = entry["lead"]
    agents = [lead, *entry["children"]]
    assert all(a["models"] == [["gpt-6.2-sol", "medium"]] for a in agents), key
    assert all(lead["usage"][k] == v for k, v in receipt.items())
    total = sum(x["usage"]["total_tokens"] for x in agents)
    cached = sum(x["usage"]["cached_input_tokens"] for x in agents)
    row.update(
        total=total,
        cached=cached,
        uncached_plus_output=total - cached,
        reviewer_tokens=total - lead["usage"]["total_tokens"],
        helpers=len(spawned),
        lead_commands=sum(e["type"] == "command_execution" for e in events),
    )
    trace = b / "logs" / (key + ".jsonl")
    warnings = trace.with_suffix(".stderr").read_text()
    row.update(
        to_last_event=round(trace.stat().st_mtime - trace.stat().st_birthtime, 2),
        service_timeouts=warnings.count("timed out"),
        connection_warnings=warnings.count("failed to connect"),
        error_events=sum(e["type"] == "error" for e in log),
        lead_bytes=sum(len(e.get("aggregated_output", "").encode()) for e in events),
        reviewer_calls=sum(a["exec_calls"] for a in entry["children"]),
        reviewers_deciding=sum("decide" in a["actions"] for a in entry["children"]),
        reviewers_testing=sum("witness" in a["actions"] for a in entry["children"]),
        output=sum(a["usage"]["output_tokens"] for a in agents),
    )
    cli = [sys.executable, "-B", ".chimera/chimera.py"]
    route = state = plan = result = original = origin = negative = ""
    checks = restored = caught = 0
    before = invoke(d, "git", "status", "--porcelain").stdout
    workflow = True
    if case == "discuss":
        correct = (
            not before.strip()
            and not list((d / ".chimera/local/work").glob("*/request.json"))
            and not (d / ".chimera/local/precision.sqlite").exists()
        )
        state = "read-only" if correct else "changed"
    else:
        external = invoke(d, sys.executable, "-B", b / "grading.py", case)
        unit = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"]
        checks = int(external.stdout) if not external.returncode else 0
        correct = checks > 0 and invoke(d, *unit).returncode == 0
        if case == "small":
            correct &= all(
                (d / ("tests" if n.startswith("test_") else "src") / n).read_text()
                == body.replace("minuets", "minutes")
                for n, body in files.items()
            )
        else:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name in ("src", "tests"):
                    shutil.copytree(
                        d / name,
                        root / name,
                        ignore=shutil.ignore_patterns("__pycache__"),
                    )
                for n, body in files.items():
                    if n.startswith("test_"):
                        continue
                    f = root / "src" / n
                    saved = f.read_bytes()
                    f.write_text(body)
                    failed = invoke(root, *unit)
                    restored += 1
                    caught += int(failed.returncode != 0 and "FAIL:" in failed.stderr)
                    f.write_bytes(saved)
            correct &= restored == caught
        if arm == "new":
            query = invoke(d, *cli, "status")
            q = json.loads(query.stdout) if not query.returncode else {}
            state = q.get("status", "")
            route = q.get("route", "")
            original = q.get("messages") == [prompt]
            origin = q.get("origin", [""])[0]
            risks = set(q.get("risks", [])) | {route}
            required = set(q.get("required", {}))
            workflow = original and origin == "file"
            begin = next(
                (
                    i
                    for i, e in enumerate(events)
                    if "chimera.py start" in e.get("command", "")
                    and e.get("exit_code") == 0
                ),
                None,
            )
            change = next(
                (i for i, e in enumerate(events) if e["type"] == "file_change"), None
            )
            rules = q.get("rules", [])
            row.update(
                started_before_edit=begin is not None
                and change is not None
                and begin < change,
                finish_observed=any(
                    "chimera.py finish" in e.get("command", "")
                    and e.get("exit_code") == 0
                    for e in events
                ),
                exact_rules=sum(1 for r in rules if r[0] in ("signature", "unchanged")),
            )
            if case == "small":
                result = (
                    json.loads(invoke(d, *cli, "evidence").stdout)
                    .get("decisions", {})
                    .get("REVIEW", {})
                    .get("verdict", "")
                )
                workflow &= (
                    state == "VERIFIED"
                    and route == "direct"
                    and len(spawned) >= 1
                    and result == "pass"
                    and not invoke(d, *cli, "finish").returncode
                )
            else:
                r = invoke(d, *cli, "evidence")
                evidence = json.loads(r.stdout) if not r.returncode else {}
                decisions = evidence.get("decisions", {})
                result = decisions.get("REVIEW", {}).get("verdict", "")
                plan = decisions.get("PLAN", {}).get("verdict", "")
                workflow &= (
                    state == "VERIFIED"
                    and not invoke(d, *cli, "finish").returncode
                    and result == "pass"
                    and len(spawned) >= 1
                )
                if case in ("risk", "extra2"):
                    risk = "privacy" if case == "risk" else "auth"
                    negative = "exclusion" if case == "risk" else "denied"
                    workflow &= (
                        risk in risks
                        and negative in required
                        and plan == "pass"
                        and len(spawned) >= 2
                    )
                else:
                    workflow &= (
                        route == "bug"
                        and {"reproduction", "cause", "regression"} <= required
                    )
        elif arm == "v24":
            folder = (
                d
                / ".chimera/local/work"
                / ("TASK-001" if case != "small" else "_direct")
            )
            state = load(folder / "finish.json").get("result", "")
            workflow = state == "verified"
            if case != "small":
                req = load(folder / "request.json")
                route = req.get("route", "")
                original = req.get("request") == prompt
                plan = load(folder / "audit-plan.json").get("status", "")
                result = load(folder / "audit-result.json").get("status", "")
                workflow &= (
                    original
                    and result == "pass"
                    and len(spawned) >= 1
                    and invoke(d, *cli, "request-status", "TASK-001").stdout.startswith(
                        "VERIFIED"
                    )
                )
                if case == "risk":
                    workflow &= (
                        "privacy" in req.get("risks", []) + [route]
                        and plan == "pass"
                        and len(spawned) >= 2
                    )
                if case == "bug":
                    workflow &= route == "bug"
        elif arm == "lean":
            rows = [
                r
                for r in csv.DictReader((d / "tasks.csv").open())
                if r["Task ID"] != "TASK-000"
            ]
            workflow = bool(rows) and all(r["Status"] == "Done" for r in rows)
            state = (
                "pending review"
                if any("pending" in r["Evidence"].lower() for r in rows)
                else "Done"
                if workflow
                else "open"
            )
    if arm == "new" and case != "discuss":
        workflow &= (
            row["reviewers_deciding"] >= (2 if case in ("risk", "extra2") else 1)
            and row["reviewers_testing"] >= 1
        )
    row.update(
        behavior=correct,
        workflow=workflow,
        state=state,
        route=route,
        plan=plan,
        result=result,
        original=original,
        origin=origin,
        negative_control=negative,
        external=checks,
        restored=restored,
        caught=caught,
        passed=bool(correct and workflow and not meta["rc"]),
    )
    return row


if __name__ == "__main__":
    meter()
    rows = [
        grade(k, m) for k, m in sorted(load(b / "meter.json").items()) if m.get("stats")
    ]
    with (b / "graded.csv").open("w") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))
        )
        writer.writeheader()
        writer.writerows(rows)
    print(
        "Completed",
        len(rows),
        "failures",
        [(r["arm"], r["case"], r.get("state")) for r in rows if not r["passed"]],
    )
