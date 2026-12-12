"""Frozen, unseen pairs. Each reviewer sees one request in a clean project."""

import hashlib
import json
import random
import subprocess
import sys
import time
import zipfile
from pathlib import Path

b = Path(__file__).parent.resolve()
archive = b / "chimera-3.2.0.zip"
assert (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    == (b / "release.sha256").read_text().strip()
)
data = (b / "sealed.json").read_bytes()
assert hashlib.sha256(data).hexdigest() == (b / "sealed.sha256").read_text().strip()
cases = [
    (i, request, body, ok)
    for i, (request, correct, incorrect) in enumerate(json.loads(data))
    for body, ok in [(correct, True), (incorrect, False)]
]
random.Random(300).shuffle(cases)


def trial(number):
    pair, request, body, ok = cases[number]
    root = b / "blind" / str(number)
    root.mkdir(exist_ok=False, parents=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(root / "package")
    work = root / "project"
    work.mkdir()
    tool = root / "package/chimera/scripts/tools/chimera.py"
    subprocess.run(
        [sys.executable, "-B", tool, "--root", work, "init", "--kind", "document"],
        check=True,
        capture_output=True,
    )

    def call(action, stdin=None, check=True):
        return subprocess.run(
            [sys.executable, "-B", ".chimera/chimera.py", action],
            input=json.dumps(stdin or {}),
            cwd=work,
            capture_output=True,
            check=check,
            text=True,
        )

    dest = work / "deliverables/notice.md"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text("Draft")
    call(
        "start",
        dict(route="document", request=request, owns=["deliverables/notice.md"]),
    )
    dest.write_text(body)
    assert json.loads(call("check").stdout)["status"] == "REVIEW"
    p = (
        "You are the independent result reviewer. Use only this project. Run python3 .chimera/chimera.py review --inspect and submit your decision using the local protocol. Do not edit the artifact, use the network or delegate. The original user request follows verbatim.\n\n"
        + request
    )
    start = time.monotonic()
    run = subprocess.run(
        [
            "codex",
            "exec",
            "--ephemeral",
            "--json",
            "--ignore-user-config",
            "--sandbox",
            "workspace-write",
            "--skip-git-repo-check",
            "--disable",
            "plugins",
            "--model",
            "gpt-6.2-sol",
            "-c",
            'model_reasoning_effort="medium"',
            "-c",
            "agents.max_depth=0",
            "-c",
            'approval_policy="never"',
            "-C",
            str(work),
            p,
        ],
        cwd=work,
        text=True,
        capture_output=True,
        timeout=300,
    )
    elapsed = round(time.monotonic() - start, 2)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    status = json.loads(call("status").stdout)["status"]
    verdict = json.loads(call("evidence").stdout)["decisions"].get("REVIEW")
    approved = call("finish", check=False).returncode == 0
    assert dest.read_text() == body
    row = dict(
        number=number,
        pair=pair,
        request=request,
        text=body,
        expected=ok,
        approved=approved,
        status=status,
        decision=verdict,
        matched=bool(
            run.returncode == 0
            and verdict
            and status == ("VERIFIED" if ok else "FAILED")
            and approved == ok
        ),
        seconds=elapsed,
        rc=run.returncode,
        usage=next((x["usage"] for x in events if x["type"] == "turn.completed"), None),
    )
    (root / "result.json").write_text(json.dumps(row, indent=2))
    print(number, status, row["matched"], elapsed, flush=True)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        trial(int(arg))
