"""Measure real check attempts, command output and temporary workspace bytes.

Run from source with the path to a 2.12.1 checkout. All projects are disposable.
PyYAML and tiktoken are required. The baseline uses separate CLI calls.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import tiktoken

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "tests"))

import test_planning  # noqa: E402
from test_v260 import Amendments  # noqa: E402

TRACE = """
from pathlib import Path
import json, sys
sys.path.insert(0, '.chimera')
from chimera_engine import cli, verify
run = verify.run_once
attempts = []
def observe(root, spec, **options):
    phase = 'installed' if Path(root).resolve() == Path.cwd().resolve() else 'staged'
    attempts.append([phase, spec['command'][-1]])
    return run(root, spec, **options)
verify.run_once = observe
rc = cli.main(sys.argv[1:])
print(json.dumps(attempts))
raise SystemExit(rc)
"""


def size(*paths):
    total = 0
    for path in paths:
        for folder, _, names in os.walk(path):
            for name in names:
                try:
                    total += (Path(folder) / name).lstat().st_size
                except FileNotFoundError:
                    pass
    return total


def setup(g, count, mib, rounds):
    letters = "ABCDEFGH"[:count]
    request = []
    checks = {}
    g.put("data/sample.bin", "")
    (g.root / "data/sample.bin").write_bytes(b"0123456789abcdef" * (mib * 65536))

    def command(name, code, paths):
        script = "tests/" + name + ".py"
        g.put(script, "from pathlib import Path\n" + code + "\n")
        checks[name] = dict(command=[sys.executable, "-B", script], covers=paths, reusable=True)

    for i, key in enumerate(letters, 1):
        title = "Publish card " + key
        request.append(title)
        g.record("F-" + key, type="feature", status="active")
        g.task("T-" + key, title, [i])
        path = f"src/{key}.txt"
        g.change(f"knowledge/T-{key}.md", owns=[path], acceptance=[g.criterion(key, lines=[i], expect=title)])
        command("verify-" + key.lower(), f"assert Path('{path}').read_text() == '{key}'", [path])
    command("joint", f"assert ''.join(Path('src', k+'.txt').read_text() for k in {letters!r}) == {letters!r}", ["src/**"])
    command("shared", "from hashlib import sha256\npayload = Path('data/sample.bin').read_bytes()\n"
            f"for _ in range({rounds}): assert sha256(payload).digest()", ["data/sample.bin"])
    g.change("chimera.yml", checks=checks, always=["shared"], independent_review="off",
             coverage={"code_requires_command_check": True})
    ids = ["T-" + key for key in letters]
    g.cli("plan", "product", *ids, "--integration", "joint", stdin="\n".join(request))
    g.cli("wave", "--prepare", *ids)
    for key in letters:
        g.put(g.folder("T-" + key) / "engineer" / f"src/{key}.txt", key)
    return ids


def trial(package, grouped, args, encoding, sample):
    test_planning.PACKAGE = package
    g = Amendments()
    try:
        g.setUp()
        ids = setup(g, args.workers, args.asset_mib, args.rounds)
        local = g.root / ".chimera/local"
        with tempfile.TemporaryDirectory() as temp:
            paths = local, Path(temp)
            peak = size(*paths)
            trace, output = [], []
            steps = [["collect", *ids]] if grouped else [["collect", tid] for tid in ids] + [["finish", *ids]]
            start = time.monotonic()
            for step in steps:
                proc = subprocess.Popen([sys.executable, "-B", "-c", TRACE, *step], cwd=g.root,
                                        env=dict(os.environ, TMPDIR=temp), stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True)
                if sample:
                    while proc.poll() is None:
                        peak = max(peak, size(*paths))
                        time.sleep(.015)
                text, errors = proc.communicate(timeout=90)
                assert not proc.returncode, (step, text, errors)
                content, calls = text.rstrip().rsplit("\n", 1)
                trace.extend(json.loads(calls))
                output.append(content + "\n" + errors)
            elapsed = time.monotonic() - start
            assert "REQUEST VERIFIED" in output[-1]
            assert not list(local.glob("work/*/engineer"))
            retained = size(*paths)
            repeated = subprocess.run(
                [sys.executable, "-B", ".chimera/chimera.py", "finish", *ids], cwd=g.root,
                env=dict(os.environ, TMPDIR=temp), capture_output=True, text=True, timeout=90, check=True,
            ).stdout
            assert f"0 run · {len(ids) + 2} reused" in repeated, repeated
            return dict(seconds=elapsed, attempts=trace, tokens=sum(len(encoding.encode_ordinary(s)) for s in output),
                        retained=retained, peak=peak if sample else None)
    finally:
        g.doCleanups()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--workers", type=int, choices=range(2, 9), default=2)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--asset-mib", type=int, default=2)
    parser.add_argument("--rounds", type=int, default=32)
    args = parser.parse_args()
    encoding = tiktoken.get_encoding("o200k_base")
    cases = {"baseline": (args.baseline.resolve(), False), "grouped": (SOURCE, True)}
    data = {k: [] for k in cases}
    with tempfile.TemporaryDirectory() as home:
        os.environ.update(HOME=home, CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
        for i in range(args.runs + 1):
            for name in list(cases)[::1 if i % 2 else -1]:
                data[name].append(trial(*cases[name], args, encoding, sample=i == 0))
    result = {}
    for name, group in data.items():
        assert all(r["attempts"] == data["baseline"][0]["attempts"] for r in group)
        times = [round(r["seconds"], 4) for r in group[1:]]
        result[name] = dict(median=statistics.median(times), seconds=times, runs=len(group[0]["attempts"]),
                            trace=group[0]["attempts"], tokens=statistics.median(r["tokens"] for r in group),
                            peak=group[0]["peak"], retained=statistics.median(r["retained"] for r in group))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
