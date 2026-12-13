"""Audit matched modes using only trial-local state and the recorded session IDs."""

import csv
import sys
from contextlib import redirect_stdout
from pathlib import Path

from grade_auto36 import grade
from live37 import REQUESTS


def measure(base, case):
    policy = base / "runs" / (case + "-new") / "chimera.yml"
    mode = next(
        line.split()[1]
        for line in policy.read_text().splitlines()
        if line.startswith("parallelism:")
    )
    assert base.name in (mode, "default")
    result = grade(
        base,
        case,
        mode=mode,
        requests=REQUESTS,
        checks="checks37.py",
        expected=mode == "on",
    )
    assert result["state"] == "VERIFIED" and not result["timed_out"]
    assert result["tasks"] >= (2 if case == "labels" else 4)
    assert result["named_verifiers"] and result["named_engineers"]
    if mode != "auto":
        assert result["selection_passed"], f"Expected {mode} execution for {case}"
    launches = result["launch"]
    plans = [h for h in launches if h["name"].startswith("verifier_plan")]
    reviews = [h for h in launches if h["name"].startswith("verifier_result")]
    review_time = sum(h["ended"] - h["started"] for h in plans + reviews)
    total = result["uncached_plus_output"]
    return dict(
        case=case,
        policy=base.name,
        mode=mode,
        status=result["state"],
        behavior=result["behavior_passed"],
        tasks=result["tasks"],
        peak=result["peak"],
        pair_overlap_s=result["pair_overlap"],
        elapsed_s=result["seconds"],
        build_to_first_review_s=round(
            min(h["started"] for h in reviews) - max(h["ended"] for h in plans), 2
        ),
        reviewer_session_s=round(review_time, 2),
        reopenings=sum(k.startswith("reopen/") for k in result["events"]),
        result_reviewers=len(reviews),
        uncached_input_plus_output=total,
        engineer_tokens=sum(h["tokens"] for h in launches if h["tasks"])
        if total
        else None,
        reviewer_tokens=sum(h["tokens"] for h in plans + reviews) if total else None,
        sha256=result["archive"],
    )


def main(dirs):
    results = []
    for folder in dirs:
        base = Path(folder).resolve()
        logs = sorted((base / "logs").glob("*-new.jsonl"))
        assert logs, f"No trials found in {base}"
        for log in logs:
            assert log.with_suffix(".json").exists(), f"Unfinished trial: {log.stem}"
            with redirect_stdout(sys.stderr):
                results.append(measure(base, log.stem.removesuffix("-new")))
    assert results

    w = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator="\n")
    w.writeheader()
    w.writerows(results)


if __name__ == "__main__":
    main(sys.argv[1:])
