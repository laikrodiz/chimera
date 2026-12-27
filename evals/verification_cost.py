"""Measure an unchanged combined finish in a disposable project. Needs PyYAML and tiktoken.

Run this script in each checkout being measured. The test fixture supplies both review decisions.
The counters observe file listings, full scans and actual checks. They do not change their results.
"""

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import yaml
from workflow_cost import Gates, encode, workflow

OBSERVE = """
import json,sys
sys.path.insert(0,'.chimera')
from chimera_engine import cli,local_work,records,verify
counts = dict(listings=0,scans=0,executed=0)
def count(key, fn):
    def call(*args, **kw):
        counts[key]+=1
        return fn(*args, **kw)
    return call
records.WorkTree.files = count('listings', records.WorkTree.files)
local_work.working_files = cli.working_files = count('scans', local_work.working_files)
verify.Item.run = count('executed', verify.Item.run)
rc = cli.main(['finish','T-A','T-B','T-C','T-D','T-E'])
print(json.dumps(counts))
raise SystemExit(rc)
"""


def measure(g, args):
    root = g.root.resolve()
    if args.git:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    for i in range(args.files):
        g.put(f"assets/set{i // 100:02d}/ref{i:04d}.txt", str(i) + " reference\n" + "-" * 1000)
    with (root / "assets/texture.bin").open("wb") as stream:
        for _ in range(args.asset_mib):
            stream.write(b"A" * (1024 * 1024))
    cfg = yaml.safe_load((root / "chimera.yml").read_text())
    path = "assets/set00/ref0000.txt"
    check = f"from pathlib import Path;assert Path({path!r}).read_text().startswith('0 reference')"
    cfg["always"].append("read-reference")
    cfg["checks"]["read-reference"] = dict(command=[sys.executable, "-c", check], covers=[path], reusable=True)
    g.change("chimera.yml", always=cfg["always"], checks=cfg["checks"])
    result = workflow(g)
    local = root / ".chimera/local"
    starts = list(local.glob("work/*/start.json")) + list(local.glob("baselines/*.json"))
    result["start_bytes"] = sum(p.stat().st_size for p in starts)
    result["local_bytes"] = sum(p.stat().st_size for p in local.rglob("*") if p.is_file())
    seconds = []
    for _ in range(args.runs):
        start = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, "-B", "-c", OBSERVE], cwd=root, capture_output=True, text=True, timeout=180
        )
        seconds.append(time.perf_counter() - start)
        assert not proc.returncode, (proc.stderr, proc.stdout)
        output, counts = proc.stdout.rstrip().rsplit("\n", 1)
        assert "REQUEST VERIFIED" in output and "0 run · 3 reused" in output
        counts = json.loads(counts)
        assert counts["executed"] == 0
        assert result.setdefault("repeat", counts) == counts
        result["repeat_tokens"] = len(encode(output + "\n"))
    result.update(seconds=seconds, median_seconds=statistics.median(seconds), options=vars(args))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", type=int, default=1000)
    parser.add_argument("--asset-mib", type=int, default=32)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--git", action="store_true")
    args = parser.parse_args()
    if min(args.runs, args.files) < 1 or args.asset_mib < 0:
        parser.error("Use positive run and file counts and a nonnegative asset size")
    if not (Path.cwd() / "tests/test_v160.py").is_file():
        parser.error("Run from the root of the checkout being measured")
    trial = Gates()
    trial.setUp()
    try:
        print(json.dumps(measure(trial, args), indent=2))
    finally:
        trial.doCleanups()
