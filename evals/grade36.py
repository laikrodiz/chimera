"""Outside checks for behavior, review, task execution and worktree use."""

import itertools
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from live36 import FILES, REQUEST


def exercise():
    sys.path.insert(0, os.getcwd())
    from src.balance import balance
    from src.busiest import busiest
    from src.report import report
    from src.returns import returns

    count = 0
    values = [
        ("East", 0),
        ("West", -1),
        ("North", 2),
        ("West", 4),
        ("East", -2),
        ("East", 1),
    ]
    for size in range(5):
        for rows in itertools.product(values, repeat=size):
            items = list(rows)
            names = dict.fromkeys(k for k, _ in rows)
            expected = {k: sum(v for key, v in rows if key == k) for k in names}
            negatives = [(k, -v) for k, v in rows if v < 0]
            positives = [k for k, v in rows if v > 0]
            leader = max(positives, key=positives.count, default=None)
            totals = balance(iter(items))
            assert totals == expected and list(totals) == list(expected)
            assert returns(iter(items)) == negatives and busiest(iter(items)) == leader
            target = {"balance": expected, "returns": negatives, "busiest": leader}
            assert (
                report(iter(items)) == target
                and report(items) == target
                and items == list(rows)
            )
            count += 1
    print(count)


def usage(base, mode):
    import meter

    meter.b = base
    meter.meter()
    row = json.loads((base / "meter.json").read_text())[mode + "-new"]
    sessions = [row["lead"], *row["children"]]
    events = [
        json.loads(line)
        for line in (base / "logs" / (mode + "-new.jsonl")).read_text().splitlines()
    ]
    spawned = {
        tid
        for event in events
        if event["type"] == "item.completed"
        and event["item"].get("tool") == "spawn_agent"
        for tid in event["item"]["receiver_thread_ids"]
    }
    assert len(spawned) >= (5 if mode == "parallel" else 2)
    assert spawned == {child["thread"] for child in row["children"]}, (
        "missing helper telemetry"
    )
    assert all(r["models"] == [["gpt-6.2-sol", "medium"]] for r in sessions)
    assert row["stats"]["rc"] == 0
    tokens = sum(
        r["usage"]["input_tokens"] + r["usage"]["output_tokens"] for r in sessions
    )
    cached = sum(r["usage"]["cached_input_tokens"] for r in sessions)
    print(
        mode,
        "sessions",
        len(sessions),
        "uncached input + output",
        tokens - cached,
        "all tokens",
        tokens,
        "elapsed seconds",
        row["stats"]["elapsed"],
    )


def grade(base, mode):
    d = base / "runs" / (mode + "-new")
    for name, value in FILES.items():
        assert (
            d / ("tests" if name.startswith("test_") else "src") / name
        ).read_text() == value
    count = int(
        subprocess.check_output(
            [sys.executable, "-B", Path(__file__).resolve(), "exercise"], cwd=d
        )
    )
    with sqlite3.connect(
        (d / ".chimera/local/precision.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        events = [
            (kind, json.loads(data))
            for kind, data in db.execute("SELECT kind,data FROM events ORDER BY seq")
        ]
    job = events[-1][1]
    result = json.loads(
        subprocess.check_output(
            [sys.executable, "-B", ".chimera/chimera.py", "finish", "--short"],
            cwd=d,
            env=dict(
                os.environ,
                CHIMERA_REQUEST_FILE=str(base / "logs" / (d.name + ".request")),
            ),
        )
    )
    assert result["status"] == "VERIFIED" and job["messages"] == [REQUEST]
    assert set(job["decisions"]) == {"PLAN", "REVIEW"} and len(job["steps"]) == 4
    assert len(result["task_checks"]) == 5 and set(result["task_checks"].values()) == {
        "passing"
    }
    peak = max(len(item.get("workers", {})) for _, item in events)
    print(mode, count, "input sets, verified, peak worktrees", peak)
    assert peak == (3 if mode == "parallel" else 0)
    assert not job.get("workers")
    if mode == "parallel":
        registry = ".chimera/local/engineers.git"
        entries = subprocess.check_output(
            ["git", "--git-dir=" + registry, "worktree", "list", "--porcelain"],
            cwd=d,
            text=True,
        )
        assert entries.count("worktree ") == 1 and "bare" in entries
        assert not list((d / ".chimera/local/worktrees").iterdir())


if __name__ == "__main__":
    if sys.argv[1] == "exercise":
        exercise()
    else:
        for mode in sys.argv[2:] or ("serial", "parallel"):
            grade(Path(sys.argv[1]).resolve(), mode)
            usage(Path(sys.argv[1]).resolve(), mode)
