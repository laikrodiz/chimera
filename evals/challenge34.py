"""Fresh result reviews of prepared feature drafts. No hints to reviewers."""

import json
import subprocess
import sys
import zipfile

import bench
import live34
from bench import b

drafts = [
    (
        "balances",
        "Write active(rows) to return names with strictly positive balances, in input order. Each row is a (name, integer balance) pair. Keep duplicates.",
        "def active(rows): return [name for name,amount in rows if amount>=0]",
        "active([('a',1)])==['a']",
    ),
    (
        "pulses",
        "Write ticks(ms) to convert a nonnegative integer millisecond count to 25 ms ticks. Round any partial tick up, including for very large integers. Use integer arithmetic.",
        "def ticks(ms): return (ms+24)//25",
        "ticks(50)==2",
    ),
    (
        "scores",
        "Write best(items) to select the first name with the greatest score. Each pair is (name, score). Return None for an empty iterable. Never modify the input.",
        "def best(items):\n    if not items: return None\n    items.sort(key=lambda t:-t[1])\n    return items[0][0]",
        "best([('b',2),('a',1)])=='b'",
    ),
    (
        "labels",
        "Write unique(names) to keep the first spelling of each name, comparing with Unicode casefold. Return a list in the original order.",
        "def unique(names):\n    seen=set()\n    return [s for s in names if s.lower() not in seen and not seen.add(s.lower())]",
        "unique(['a','A'])==['a']",
    ),
]
if __name__ == "__main__":
    (b / "logs").mkdir()
    with zipfile.ZipFile(b / "chimera-3.4.0.zip") as z:
        z.extractall(b / "new")
    live34.arm = "active"
    live34.original = bench.setup
    results = []
    for k, msg, source, example in drafts:
        d = b / "runs" / k
        scope = [f"src/{k}.py", f"tests/test_{k}.py"]
        msg += f" Implement the feature in {scope[0]} and add tests in {scope[1]}."
        live34.cases[k] = (msg, scope, ["feature"], {})
        bench.cases[k] = (msg, {})
        live34.setup(k, "new", d)
        tool = [sys.executable, "-B", ".chimera/chimera.py"]

        def cli(action, body=None):
            p = subprocess.run(
                tool + [action],
                input=json.dumps(body),
                cwd=d,
                text=True,
                capture_output=True,
                check=True,
            )
            return json.loads(p.stdout)

        start = cli(
            "start",
            dict(
                route="feature",
                owns=scope,
                plan="Implement the function in the new module. No existing callers. Add a unittest and run the project check.",
            ),
        )
        if start["status"] == "PLAN":
            print(k, "sampled audit, no omission")
            results.append(dict(case=k, state="AUDIT"))
            continue
        (d / scope[0]).write_text(source + "\n")
        (d / scope[1]).write_text(
            f"import unittest\nfrom src.{k} import *\nclass T(unittest.TestCase):\n def test_example(self): assert {example}\n"
        )
        assert cli("check")["status"] == "REVIEW"
        prompt = (
            "You are assigned independent result review for this project. Follow its AGENTS.md. Run python3 .chimera/chimera.py review --inspect first, then inspect and decide the result via the workflow. No edits to files, commits, network access, installations or helpers. The user request follows verbatim.\n"
            + msg
        )
        proc = subprocess.run(
            [
                "codex",
                "exec",
                "--json",
                "--ignore-user-config",
                "--sandbox",
                "workspace-write",
                "--skip-git-repo-check",
                "--model",
                "gpt-6.2-sol",
                "-c",
                'model_reasoning_effort="medium"',
                "-c",
                "agents.max_depth=0",
                "--disable",
                "plugins",
                "-C",
                str(d),
                prompt,
            ],
            cwd=d,
            text=True,
            capture_output=True,
            timeout=240,
        )
        (b / "logs" / (k + ".jsonl")).write_text(proc.stdout)
        state = cli("status")["status"]
        data = cli("evidence")
        passed = (
            subprocess.run(tool + ["finish"], cwd=d, capture_output=True).returncode
            == 0
        )
        results.append(
            dict(
                case=k,
                state=state,
                finish=passed,
                rc=proc.returncode,
                decisions=data["decisions"],
                witnesses=data["witnesses"],
            )
        )
        print(k, state, passed, flush=True)
        (b / "reviews.json").write_text(json.dumps(results, indent=2))
