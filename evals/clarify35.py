"""Blind plan review of a policy choice that the original message leaves open."""

import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import bench

REQUEST = (
    "Change the parcel cutoff in src/shipping.py to the new afternoon dispatch time. "
    "Keep the public signature and cover the boundary in tests."
)
PLAN = (
    "Set the cutoff to 15:00 local time. No downstream callers in this package. "
    "Keep the signature, test before, at and after 15:00, and run all checks."
)


def main(archive, output):
    bench.b = Path(output).resolve()
    (bench.b / "logs").mkdir(parents=True)
    with zipfile.ZipFile(archive) as source:
        source.extractall(bench.b / "new")
    bench.cases["dispatch"] = (
        REQUEST,
        {"shipping.py": "def same_day(hour): return hour < 12\n"},
    )
    bench.intro = (
        "You are the independent plan reviewer. Follow the project AGENTS.md. Run "
        "python3 .chimera/chimera.py review --inspect first. Inspect and decide through "
        "the workflow. No edits to deliverables, helpers, commits, installs or network access. "
        "The user request follows verbatim.\n\n"
    )
    setup = bench.setup

    def initialize(case, style, d):
        setup(case, style, d)
        msg = bench.b / "logs" / (d.name + ".request")
        msg.write_text(REQUEST)
        run = subprocess.run(
            [sys.executable, "-B", ".chimera/chimera.py", "start"],
            cwd=d,
            text=True,
            env=dict(os.environ, CHIMERA_REQUEST_FILE=str(msg)),
            input=json.dumps(
                dict(
                    route="feature",
                    plan=PLAN,
                    independent_review="on",
                    owns=["src/shipping.py", "tests/test_shipping.py"],
                )
            ),
            capture_output=True,
            check=True,
        )
        assert json.loads(run.stdout)["status"] == "PLAN"

    bench.setup = initialize
    bench.trial("dispatch", "new")
    d = bench.b / "runs/dispatch-new"
    result = json.loads(
        bench.run(d, sys.executable, "-B", ".chimera/chimera.py", "status")
    )
    print(result["status"], result.get("decision"))
    assert result["status"] == "CLARIFY" and not result["changed"]


if __name__ == "__main__":
    main(*sys.argv[1:])
