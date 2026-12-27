"""Compare the CLI and private state of two source releases. Use separate, disposable projects."""

import argparse
import contextlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from verification_cost import Gates, OBSERVE, encode, workflow
import test_planning


def tasks(g, count):
    request = []
    ids = []
    for i, letter in enumerate("ABCDEFGHIJKL"[:count]):
        tid = "T-" + letter
        ids.append(tid)
        request.append("Explain service " + letter)
        g.record("F-" + letter, type="feature", status="active")
        g.task(tid, request[-1], [i + 1])
        g.change(f"knowledge/{tid}.md", owns=[f"deliverables/{i}.md"])
    return ids, request


def footprint(root):
    stats = [p.stat() for p in (root / ".chimera/local").rglob("*") if p.is_file()]
    return {"bytes": sum(s.st_size for s in stats), "file_blocks_512": sum(s.st_blocks for s in stats)}


def sample(target):
    test_planning.PACKAGE = target
    with contextlib.ExitStack() as stack:
        g = Gates()
        stack.callback(g.doCleanups)
        g.setUp()
        output = workflow(g)
        size = footprint(g.root)
        request = ["Explain service " + letter for letter in "ABCDE"]
        h = Gates()
        stack.callback(h.doCleanups)
        h.setUp()
        for letter in "AB":
            (h.root / f"knowledge/T-{letter}.md").unlink()
        h.record("RULE-X", type="rule", status="active", authority="Owner", source="Policy", paths=["deliverables/**"])
        items = []
        for i, letter in enumerate("ABCDE"):
            h.record("F-" + letter, type="feature", status="active")
            items.append(dict(outcome=request[i], source=["F-" + letter], owns=[f"deliverables/{i}.md"],
                              check="no-placeholders", lines=[i + 1]))
        text = h.cli("plan", "product", "--submit", "--integration", "links-resolve",
                     stdin=json.dumps(dict(request="\n".join(request), tasks=items)))
        assert all(line in text for line in request) and "RULE-X" in text
        return dict(version=h.cli("--version").strip(), submit_tokens=len(encode(text)),
                    full_fixture_tokens=output["total"], **size)


def prepare(g, package, count):
    test_planning.PACKAGE = package
    g.setUp()
    ids, request = tasks(g, 12)
    g.change("chimera.yml", independent_review="off")
    for j in range(count):
        g.put(f"reference/{j}.txt", str(j))
    g.cli("plan", "product", *ids, "--integration", "links-resolve", stdin="\n".join(request))
    g.cli("start", *ids)
    for i, line in enumerate(request):
        g.put(f"deliverables/{i}.md", line + ".")
    assert "REQUEST VERIFIED" in g.cli("finish", *ids)
    return ids


def run_trial(g, ids):
    before, _, after = OBSERVE.partition("rc = cli.main(")
    instrument = before + """
from pathlib import Path
original = Path.read_text
counts['inventory_reads'] = 0
def observe(path, *args, **kwargs):
    if path.parent.name == 'baselines':
        counts['inventory_reads'] += 1
    return original(path, *args, **kwargs)
Path.read_text = observe
rc = cli.main(""" + repr(["finish", *ids]) + ")\n" + after.split("\n", 1)[1]
    t = time.perf_counter()
    p = subprocess.run([sys.executable, "-B", "-c", instrument], cwd=g.root, capture_output=True, text=True, timeout=180)
    elapsed = time.perf_counter() - t
    assert p.returncode == 0 and "REQUEST VERIFIED" in p.stdout, (p.stderr, p.stdout)
    counts = json.loads(p.stdout.strip().splitlines()[-1])
    assert not counts["executed"]
    return elapsed, counts


def compare(versions, runs, files):
    results = {}
    with contextlib.ExitStack() as stack:
        os.environ["HOME"] = stack.enter_context(tempfile.TemporaryDirectory())
        projects = {}
        for name, package in versions.items():
            results[name] = sample(package)
            projects[name] = g = Gates()
            stack.callback(g.doCleanups)
            ids = prepare(g, package, files)
            first, counts = run_trial(g, ids)
            results[name].update(first=first, times=[], counts=counts)
        for i in range(runs):
            for name in list(projects)[::(-1 if i % 2 else 1)]:
                t, counts = run_trial(projects[name], ids)
                assert counts == results[name]["counts"]
                results[name]["times"].append(t)
        for row in results.values():
            row["median"] = statistics.median(row["times"])
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--files", type=int, default=500)
    args = parser.parse_args()
    print(json.dumps(compare({"baseline": args.baseline.resolve(), "candidate": Path.cwd()}, args.runs, args.files), indent=2))
