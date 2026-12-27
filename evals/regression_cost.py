"""Measure real CLI runs in disposable projects. Optional Chrome uses offline local HTML."""

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml


def write(root, path, text):
    dst = root / path
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_text(text, encoding="utf-8")


CHECK = r'''
import json, subprocess, sys, tempfile
from pathlib import Path
src = sorted(Path('src').glob('*.json'))
values = [json.loads(p.read_text()) for p in src]
with open(sys.argv[1], 'a') as log:
    print(' '.join(str(v) for v in values), file=log)
if len(sys.argv) > 2:
    with tempfile.TemporaryDirectory() as d:
        page = Path(d) / 'page.html'
        page.write_text('<body><script>document.body.innerText = JSON.stringify(' +
                        json.dumps(values) + '.map(x => x * 2))</script></body>')
        html = subprocess.check_output([sys.argv[2], '--headless', '--disable-gpu', '--no-first-run',
            '--disable-extensions', '--disable-background-networking', '--user-data-dir=' + d,
            '--dump-dom',page.as_uri()], text=True, timeout=30)
        values = json.loads(html.split('<body>')[1].split('</body>')[0])
else:
    values = [v*2 for v in values]
if any(v != 14 for v in values):
    print('CHIMERA_REGRESSION AC-1')
    raise SystemExit(1)
'''


def sample(package, count, chrome):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root = base / "demo"
        root.mkdir()
        log = base / "runs.txt"

        def run(*cmd, request=""):
            proc = subprocess.run([sys.executable, "-B", *cmd], cwd=root, input=request,
                                  capture_output=True, text=True, timeout=240)
            if proc.returncode:
                raise RuntimeError(proc.stderr + proc.stdout)
            return proc.stdout

        run(package / "tools/chimera.py", "--root", root, "init", "--kind", "software")
        cli = ".chimera/chimera.py"
        cfg = yaml.safe_load((root / "chimera.yml").read_text())
        cmd = [sys.executable, "-B", "tests/check.py", str(log)]
        if chrome:
            cmd.append(str(chrome))
        cfg.update(always=["doubled"], checks={"doubled": dict(command=cmd, covers=["src/**"], reusable=False)})
        write(root, "chimera.yml", yaml.safe_dump(cfg))
        write(root, "tests/check.py", CHECK)
        for i in range(count):
            write(root, f"src/n{i:03}.json", "6")
        req = "Correct each input so that doubling returns fourteen."
        for tid, kind, status, extra in [
            ("F-1", "feature", "active", {}),
            ("T-1", "task", "ready", dict(outcome=req, mode="standard", owns=["src/**"],
                acceptance=[dict(id="AC-1", source=["F-1"], method="automated", lines=[1],
                                 check="doubled", expect=req, proves=["reproduction", "cause", "regression"])])),
        ]:
            record = dict(id=tid, type=kind, status=status, title=req, summary=req, owner="team", **extra)
            write(root, "knowledge/" + tid + ".md", "---\n" + yaml.safe_dump(record) + "---\n")
        run(cli, "plan", "bug", "T-1", request=req)
        run(cli, "start", "T-1")
        for i in range(count):
            write(root, f"src/n{i:03}.json", "7")
        start = time.monotonic()
        result = run(cli, "finish", "T-1")
        seconds = time.monotonic() - start
        assert "REQUEST VERIFIED" in result
        evidence = json.loads((root / ".chimera/local/work/T-1/finish.json").read_text())
        assert len(evidence["restored"]) == count
        rows = [r.split() for r in log.read_text().splitlines()]
        changed = [r.index("6") for r in rows if r.count("6") == 1]
        assert sorted(changed) == list(range(count))
        clean = sum(r == ["7"] * count for r in rows)
        assert clean + count == len(rows)
        return dict(version=run(cli, "--version").strip(), files=count, calls=len(rows),
                    clean=clean, restored=len(changed), seconds=round(seconds, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--chrome", type=Path)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--files", type=int, nargs="+", default=[1, 8])
    args = parser.parse_args()
    packages = [Path(__file__).resolve().parents[1]]
    if args.baseline:
        packages.insert(0, args.baseline.resolve())
    if args.runs < 1 or min(args.files) < 1:
        parser.error("Use positive counts")
    for n in args.files:
        durations = {}
        for repeat in range(args.runs):
            for package in (reversed(packages) if repeat % 2 else packages):
                row = sample(package, n, args.chrome.resolve() if args.chrome else None)
                print(json.dumps(row), flush=True)
                durations.setdefault(row["version"], []).append(row["seconds"])
        print(json.dumps({"files": n, "median_seconds": {k: statistics.median(v) for k, v in durations.items()}}),
              flush=True)
