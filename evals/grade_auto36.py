"""Audit only the disposable projects and the exact sessions named in their logs."""

import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from auto36 import BASE, CASES
from meter import read_rows


def session(tid, root, timed_out=False):
    matches = list(
        (Path.home() / ".codex/sessions").glob("*/*/*/rollout-*-" + tid + ".jsonl")
    )
    assert len(matches) == 1
    rows = list(read_rows(matches[0]))
    meta = rows[0]["payload"]
    assert meta["id"] == tid and Path(meta["cwd"]).resolve().is_relative_to(root)
    models = {
        (r["payload"]["model"], r["payload"].get("effort"))
        for r in rows
        if r["type"] == "turn_context"
    }
    assert models == {("gpt-6.2-sol", "medium")}, models
    tokens = None
    stop = None
    aborted = False
    calls = []
    times = []
    for r in rows:
        q = r["payload"]
        if q.get("type") == "token_count" and q.get("info"):
            tokens = q["info"]["total_token_usage"]
        if q.get("type") in ("task_complete", "turn_aborted"):
            aborted = q["type"] == "turn_aborted"
            stop = r["timestamp"]
        if q.get("type") in ("custom_tool_call", "function_call"):
            if q.get("name") in ("exec", "exec_command", "apply_patch"):
                times.append(
                    datetime.fromisoformat(
                        r["timestamp"].replace("Z", "+00:00")
                    ).timestamp()
                )
                calls.append(
                    q["name"] + " " + (q.get("input") or q.get("arguments", ""))
                )
    assert timed_out or (tokens and stop), "incomplete session"
    return dict(
        start=datetime.fromisoformat(
            rows[0]["timestamp"].replace("Z", "+00:00")
        ).timestamp(),
        stop=datetime.fromisoformat(stop.replace("Z", "+00:00")).timestamp()
        if stop
        else None,
        net=tokens["input_tokens"]
        - tokens["cached_input_tokens"]
        + tokens["output_tokens"]
        if tokens and stop
        else None,
        aborted=aborted,
        calls=calls,
        name=Path(meta.get("agent_path") or "/root").name,
        parent=meta.get("parent_thread_id"),
        times=times,
    )


def grade(
    base, case, *, mode="auto", requests=CASES, checks="auto36_checks.py", expected=None
):
    root = base / "runs" / (case + "-new")
    log = base / "logs" / root.name
    stats = json.loads(log.with_suffix(".json").read_text())
    timed_out = stats["rc"] == 124
    assert (
        stats["rc"] in (0, 124)
        and log.with_suffix(".request").read_text() == requests[case]
    )
    lead = session(stats["thread"], root, timed_out)
    assert timed_out or not lead["aborted"]
    children = [
        session(tid, root, timed_out)
        for e in read_rows(log.with_suffix(".jsonl"))
        if e["type"] == "item.completed" and e["item"].get("tool") == "spawn_agent"
        for tid in e["item"]["receiver_thread_ids"]
    ]
    assert all(c["parent"] == stats["thread"] for c in children)
    with sqlite3.connect(
        (root / ".chimera/local/precision.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        events = [
            (kind, json.loads(data))
            for kind, data in db.execute("SELECT kind,data FROM events ORDER BY seq")
        ]
    job = events[-1][1]
    assert all(
        j["parallelism"] == mode and j["messages"] == [requests[case]]
        for _, j in events
    )
    assert f"parallelism: {mode}" in (root / "chimera.yml").read_text()
    issued = {
        Path(w["root"]).name: k
        for kind, j in events
        if kind == "wave"
        for k, w in j["workers"].items()
    }
    assert len(issued) == len(set(issued.values())), "inspect redispatches"
    integrated = {}
    for (_, previous), (kind, snapshot) in zip(events, events[1:]):
        if not kind.startswith("step/"):
            continue
        key = kind.split("/", 1)[1]
        if key in previous.get("workers", {}):
            assert key not in snapshot["workers"]
            step = snapshot["steps"][key]
            assert step["report"]["state"] == "passing"
            integrated[key] = step["changed"]
    assert set(issued.values()) == set(integrated)
    builders = []
    launches = []
    for child in children:
        name = child["name"]
        source = "\n".join(child["calls"])
        assignments = [k for folder, k in issued.items() if folder in source]
        if assignments:
            assert len(assignments) == 1
            task = assignments[0]
            assert child["stop"] and not child["aborted"]
            assert timed_out or task in job["steps"]
            edits = [
                call
                for call in child["calls"]
                if re.search(r"apply_patch|write_text|write_bytes|cat\s*>|tee\s", call)
            ]
            assert any(
                p in edit
                for p in integrated[task]
                if p.startswith("src/")
                for edit in edits
            ), f"inspect source write for {name}"
            builders.append(child)
        launches.append(
            dict(
                name=name,
                aborted=child["aborted"],
                tokens=child["net"],
                tasks=assignments,
                started=round(child["start"] - lead["start"], 2),
                ended=round(child["stop"] - lead["start"], 2)
                if child["stop"]
                else None,
                first_tool=round(child["times"][0] - lead["start"], 2)
                if assignments
                else None,
                last_tool=round(child["times"][-1] - lead["start"], 2)
                if assignments
                else None,
            )
        )
    peak = max(
        (sum(w["start"] <= s["start"] < w["stop"] for w in builders) for s in builders),
        default=0,
    )
    overlap = (
        round(
            max(
                0, min(s["stop"] for s in builders) - max(s["start"] for s in builders)
            ),
            2,
        )
        if len(builders) > 1
        else 0
    )
    # The span between each worker's first and last tool calls excludes
    # startup, its final message, and any idle time after completion.
    tool_overlap = (
        round(
            max(
                0,
                min(c["times"][-1] for c in builders)
                - max(c["times"][0] for c in builders),
            ),
            2,
        )
        if len(builders) > 1
        else 0
    )
    if expected is None:
        expected = case in {"studio", "freight", "series"}
    # A worker can start after another completes in a rolling wave.
    pair_overlap = max(
        (
            min(a["times"][-1], b["times"][-1]) - max(a["times"][0], b["times"][0])
            for i, a in enumerate(builders)
            for b in builders[i + 1 :]
        ),
        default=0,
    )
    used = (
        peak >= 2
        and pair_overlap > 0
        and len({t for h in launches for t in h["tasks"]})
        == len(issued)
        == len(builders)
    )
    serial = not issued and all(
        not h["name"].lower().startswith("engineer") for h in launches
    )
    result = dict(
        case=case,
        mode=mode,
        tasks=len(job["tasks"]),
        archive=(base / "sha256").read_text(),
        state=job["status"],
        events=[k for k, _ in events],
        launch=launches,
        worktrees=len(issued),
        peak=peak,
        overlap=overlap,
        tool_overlap=tool_overlap,
        pair_overlap=round(max(0, pair_overlap), 2),
        serial_exceptions=[
            k for k, step in job.get("steps", {}).items() if step.get("serial_reason")
        ],
        expected_parallel=expected,
        selection_passed=used if expected else serial,
        seconds=stats["elapsed"],
        timed_out=timed_out,
        uncached_plus_output=None
        if timed_out or any(c["aborted"] for c in children)
        else sum(s["net"] for s in [lead] + children),
    )
    checked = job["verification"]["enforced"] == "CHECKS"
    result["named_verifiers"] = (
        not children
        if checked
        else all(
            any(
                not h["aborted"]
                and h["ended"] is not None
                and re.fullmatch("verifier_" + role + "(?:_?[0-9]+)?", h["name"])
                for h in launches
            )
            for role in ["plan", "result"]
        )
    )
    result["named_engineers"] = all(
        h["name"] == "engineer_" + h["tasks"][0].lower() for h in launches if h["tasks"]
    )
    print(json.dumps(result, indent=2), flush=True)
    for name, body in BASE.items():
        assert (
            root / ("tests" if name.startswith("test_") else "src") / name
        ).read_text() == body
    subprocess.run(
        [
            sys.executable,
            "-B",
            Path(__file__).with_name(checks).resolve(),
            case,
        ],
        cwd=root,
        check=True,
    )
    result["behavior_passed"] = True
    if timed_out:
        # Keep the scheduling evidence, but never count a timeout as a pass.
        log.with_suffix(".grade.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    if checked:
        assert (
            not expected
            and not job["tasks"]
            and job["status"] == "CHECKED"
            and not job["decisions"]
        )
    else:
        assert job["status"] == "VERIFIED" and set(job["decisions"]) == {
            "PLAN",
            "REVIEW",
        }
    assert not job.get("workers") and not list(
        (root / ".chimera/local/worktrees").glob("*")
    )
    receipt = json.loads(
        subprocess.check_output(
            [sys.executable, "-B", ".chimera/chimera.py", "finish", "--short"],
            cwd=root,
            env=dict(os.environ, CHIMERA_REQUEST_FILE=str(log.with_suffix(".request"))),
        )
    )
    if job["tasks"]:
        assert set(receipt["task_checks"]) == {t["id"] for t in job["tasks"]} | {
            "integration"
        }
    assert receipt["status"] == job["status"] and all(
        v == "passing" for v in receipt.get("task_checks", {}).values()
    )
    log.with_suffix(".grade.json").write_text(json.dumps(result, indent=2) + "\n")
    print(case, "external checks and current verdict passed")
    return result


if __name__ == "__main__":
    base = Path(sys.argv[1]).resolve()
    failed = []
    for case in sys.argv[2:] or [
        f.stem.removesuffix("-new") for f in (base / "logs").glob("*.jsonl")
    ]:
        result = grade(base, case)
        if not (
            not result["timed_out"]
            and result["selection_passed"]
            and result["named_verifiers"]
            and result["named_engineers"]
        ):
            failed.append(case)
    assert not failed, failed
