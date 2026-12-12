"""Grade independent behavior and process separately. Run only on trusted local fixtures."""

import csv
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from bench import b
from meter import meter
from review_study import CASES


def grade(name, entry, mode):
    d = b / "runs" / name
    case = name.split("-")[0]
    meta = entry["stats"]
    trace = [
        json.loads(line)
        for line in (b / "logs" / (name + ".jsonl")).read_text().splitlines()
    ]
    calls = [x["item"] for x in trace if x["type"] == "item.completed"]
    spawned = {
        tid
        for x in calls
        if x.get("tool") == "spawn_agent"
        for tid in x["receiver_thread_ids"]
    }
    sessions = [entry["lead"], *entry["children"]]
    usage = [s["usage"] for s in sessions if s and s["usage"]]
    telemetry = bool(
        meta.get("usage")
        and len(usage) == len(sessions)
        and all(s["models"] == [["gpt-6.2-sol", "medium"]] for s in sessions)
        and {s["thread"] for s in entry["children"]} == spawned
        and all(usage[0][k] == v for k, v in meta["usage"].items())
    )
    total = sum(u["total_tokens"] for u in usage)
    cached = sum(u["cached_input_tokens"] for u in usage)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for folder in ["src", "tests"]:
            if (d / folder).is_dir():
                shutil.copytree(
                    d / folder, t / folder, ignore=shutil.ignore_patterns("__pycache__")
                )
        r = subprocess.run(
            [sys.executable, "-B", b / "external32.py", case],
            cwd=t,
            capture_output=True,
            text=True,
            timeout=30,
        )
        outcomes = json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else {}
        unit = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
            cwd=t,
            capture_output=True,
            text=True,
            timeout=30,
        )
    f = d / ".chimera/local/precision.sqlite"
    history = []
    if f.exists():
        with sqlite3.connect(f.as_uri() + "?mode=ro", uri=True) as db:
            history = [
                (k, json.loads(x))
                for k, x in db.execute("select kind,data from events order by seq")
            ]
    job = history[-1][1] if history else {}
    p = job.get("proof") or {}
    decisions = job.get("decisions", {})

    def passed(stage):
        return decisions.get(stage, {}).get("verdict") == "pass"

    start = next(
        (
            i
            for i, x in enumerate(calls)
            if "chimera.py start" in x.get("command", "") and x["exit_code"] == 0
        ),
        9999,
    )
    patch = next((i for i, x in enumerate(calls) if x["type"] == "file_change"), -1)
    finish = any(
        "chimera.py finish" in x.get("command", "") and x.get("exit_code") == 0
        for x in calls
    )
    task_count = len(job.get("tasks", []))
    expected = {"ledger": 2, "labels": 3, "shifts": 2, "library": 3}.get(case, 0)
    checks = p.get("tasks", {})
    split = not expected or (
        job.get("route") == "product"
        and len({t["feature"] for t in job.get("tasks", [])}) >= expected
        and len(job.get("steps", {})) == task_count
        and len(checks) == task_count + 1
        and all(r["state"] == "passing" for r in checks.values())
        and "integration" in checks
    )
    risks = job.get("risks", []) + [job.get("route")]
    risk_ok = case != "privacy" or (
        "privacy" in risks and "exclusion" in job.get("required", {})
    )
    review_count = sum("decide" in x["actions"] for x in entry["children"])
    reviewed = bool(
        passed("REVIEW")
        and review_count >= (2 if mode == "full" else 1)
        and p.get("software")
        and any("witness" in x["actions"] for x in entry["children"])
    )
    original = job.get("messages") == [CASES[case][0]] and job.get("origin") == ["file"]
    state = job.get("status")
    mode_ok = (
        (state == "MEASURED" and not decisions and not spawned and not finish)
        if mode == "none"
        else (
            state == "VERIFIED"
            and finish
            and reviewed
            and passed("PLAN") == (mode == "full")
        )
    )
    behavior = sum(outcomes.values())
    ok = bool(
        original
        and risk_ok
        and split
        and mode_ok
        and p
        and meta["rc"] == 0
        and unit.returncode == 0
        and start < patch
    )
    return dict(
        mode=mode,
        case=case,
        score=behavior,
        exact=behavior == 8,
        failed=",".join(k for k, v in outcomes.items() if not v)
        or ("unavailable" if not outcomes else ""),
        workflow=ok,
        mode_ok=mode_ok,
        original=original,
        start_before_patch=start < patch,
        route=job.get("route"),
        risk_ok=risk_ok,
        tasks=task_count,
        split_ok=split,
        plan=passed("PLAN"),
        review=passed("REVIEW"),
        state=state,
        unit=unit.returncode == 0,
        helpers=len(spawned),
        reviewers_deciding=review_count,
        steps=" ".join(k for k, j in history),
        telemetry=telemetry,
        seconds=meta["elapsed"],
        total=total,
        cached=cached,
        uncached_plus_output=total - cached,
        reviewer_tokens=sum(u["total_tokens"] for u in usage[1:]),
        commands=sum(x["type"] == "command_execution" for x in calls),
        exit=meta["rc"],
        errors=sum(x["type"] == "error" for x in trace),
        timeouts=(b / "logs" / (name + ".stderr")).read_text().count("timed out"),
    )


if __name__ == "__main__":
    meter()
    mode = (b / "mode.txt").read_text().splitlines()[0]
    rows = [
        grade(k, v, mode)
        for k, v in json.loads((b / "meter.json").read_text()).items()
        if v["stats"]
    ]
    if rows:
        with (b / "trials.csv").open("w") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
