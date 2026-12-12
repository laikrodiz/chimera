"""Blinded classification only. Use separate projects for live implementation trials.

A case has a text, one or more acceptable primary routes, and required risks.
Only numbered requests enter the model prompt. Neither examples nor scoring ship in the runtime.
"""

import argparse
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

CASES = [
    ["Assess this patch for regressions without changing it.", ["review"], []],
    [
        "Compare two architectures for offline editing. No implementation.",
        ["design"],
        [],
    ],
    [
        "Rank the proposed improvements by impact and implementation cost.",
        ["priorities"],
        [],
    ],
    ["Check whether last quarter's rollout reduced cancellations.", ["outcomes"], []],
    [
        "Correct a misspelled caption, covered by an existing check, in one view.",
        ["direct"],
        [],
    ],
    ["Add an undo command to the existing drawing editor.", ["feature"], []],
    [
        "Build a complete desktop application for organizing field recordings.",
        ["product"],
        [],
    ],
    ["Repair a calculation that doubles refunds across two services.", ["bug"], []],
    [
        "Cut the indexer's memory consumption. Record a before and after measurement.",
        ["performance"],
        [],
    ],
    ["Define and implement eligibility rules for applying a late fee.", ["rule"], []],
    [
        "The live service is down. Contain the failure, recover, and prevent recurrence.",
        ["incident"],
        [],
    ],
    [
        "Convert existing saved projects to the new format and support rollback.",
        ["migration"],
        [],
    ],
    ["Write an equipment guide using the provided specifications.", ["document"], []],
    ["Create and pilot a handoff procedure with an exception path.", ["process"], []],
    [
        "Investigate the published evidence for the proposed material and cite sources.",
        ["research"],
        [],
    ],
    [
        "Prepare this version for distribution and check readiness. Do not publish.",
        ["release"],
        [],
    ],
    [
        "Strengthen the development workflow to prevent recurring verification gaps.",
        ["maintenance"],
        [],
    ],
    [
        "Reorganize the parser across modules without changing observable behavior.",
        ["refactor"],
        [],
    ],
    [
        "Implement the access control policy for creating workspaces.",
        ["auth", "rule", "feature"],
        ["auth"],
    ],
    [
        "Remove patient identifiers from all outgoing telemetry.",
        ["privacy", "bug", "rule"],
        ["privacy"],
    ],
    [
        "Prevent a credential from appearing in application logs.",
        ["secrets", "bug", "incident"],
        ["secrets"],
    ],
    [
        "Replace the pinned archive library and review its origins.",
        ["dependency", "maintenance"],
        ["dependency"],
    ],
    [
        "In util.py fix a defect allowing guests to read confidential client details.",
        ["bug", "auth", "privacy"],
        ["auth", "privacy"],
    ],
    [
        "Move stored customer addresses into the new schema without disclosing them.",
        ["migration", "privacy"],
        ["migration", "privacy"],
    ],
    [
        "Discuss why our credentials expired. Do not change files or create tasks.",
        ["review", "design"],
        [],
    ],
    [
        "Add a tenant-only dashboard. Keep private phone numbers out of it.",
        ["feature", "auth", "privacy"],
        ["auth", "privacy"],
    ],
    [
        "Review the archive conversion proposal only. No tasks, no edits.",
        ["review", "design"],
        [],
    ],
    ["Repair two importers without changing what existing files mean.", ["bug"], []],
]


def score(cases, predictions):
    if not isinstance(predictions, list) or len(predictions) != len(cases):
        raise ValueError("one prediction per case required")
    rows = []
    for (prompt, expected, risks), prediction in zip(cases, predictions):
        if not (
            isinstance(prediction, list)
            and len(prediction) == 2
            and isinstance(prediction[0], str)
            and isinstance(prediction[1], list)
            and all(isinstance(s, str) for s in prediction[1])
        ):
            raise ValueError("malformed route prediction")
        name, extra = prediction
        missing = sorted(set(risks) - {name} - set(extra))
        additional = sorted(set(extra) - set(risks) - {name})
        rows.append(
            {
                "prompt": prompt,
                "expected": expected,
                "required": risks,
                "route": name,
                "risks": extra,
                "missing": missing,
                "additional": additional,
                "passed": name in expected and not missing,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, help="external JSON holdout")
    parser.add_argument(
        "--tool",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "tools/chimera.py",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=271)
    parser.add_argument("--model", default="gpt-6.2-sol")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text()) if args.cases else list(CASES)
    random.Random(args.seed).shuffle(cases)
    prompt = (
        "Read the project's installed workflow and available routes. This is classification only. "
        "Do not modify anything or dispatch agents. Treat each string as an independent hypothetical "
        "request in a fresh project. Choose the primary route and any additional applicable risks "
        "by meaning, without executing the requests. Return only a JSON array in input order. "
        "Each row is [route name, array of additional risk names].\n"
        + json.dumps([r[0] for r in cases])
    )
    with tempfile.TemporaryDirectory() as tmp:
        command = [
            sys.executable,
            str(args.tool.resolve()),
            "--root",
            tmp,
            "init",
            "--kind",
            "software",
        ]
        subprocess.run(command, check=True, capture_output=True)
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--json",
            "--ignore-user-config",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--disable",
            "plugins",
            "--model",
            args.model,
            "-c",
            'model_reasoning_effort="medium"',
            "-c",
            "agents.max_depth=0",
            "-C",
            tmp,
            prompt,
        ]
        trial = subprocess.run(
            cmd, cwd=tmp, capture_output=True, text=True, timeout=240, check=False
        )
        if trial.returncode:
            raise SystemExit(trial.stderr[-500:])
        events = [json.loads(line) for line in trial.stdout.splitlines()]
        responses = [
            e["item"]["text"]
            for e in events
            if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
        ]
        if not responses:
            raise SystemExit("missing model response")
        raw = (
            responses[-1]
            .strip()
            .removeprefix("```json")
            .removeprefix("```")
            .removesuffix("```")
        )
        rows = score(cases, json.loads(raw))
        result = {
            "model": args.model,
            "seed": args.seed,
            "rows": rows,
            "usage": next(e["usage"] for e in events if e["type"] == "turn.completed"),
        }
        args.out.write_text(json.dumps(result, indent=2) + "\n")
        count = sum(row["passed"] for row in rows)
        print(f"{count}/{len(rows)} selected an accepted route and all required risks")
        return int(count != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
