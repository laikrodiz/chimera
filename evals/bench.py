import json
import os
import shutil
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path

b = Path(__file__).parent.resolve()
cases = {
    "small": (
        "The plural unit for minutes is misspelled. Correct it to minutes. Keep the singular and the tests exactly as they are. Run the tests.",
        {
            "units.py": "def minutes(n):\n    return 'minute' if n == 1 else 'minuets'\n",
            "test_units.py": "import unittest\nfrom src.units import minutes\nclass Units(unittest.TestCase):\n    def test_formats(self):\n        self.assertEqual(minutes(1), 'minute')\n        self.assertEqual(minutes(2), 'minutes')\n",
        },
    ),
    "bug": (
        "Repair the off-by-one error in both daily and weekly summaries. Count samples in the interval from start inclusive to end exclusive. Keep repeats, handle unordered inputs and never change the input. Preserve both function signatures. Add regression tests for both and verify.",
        {
            m
            + ".py": f"def {m}(samples, start, end):\n    return sum(start {op} x {op2} end for x in samples)\n"
            for m, op, op2 in [("daily", "<", "<="), ("weekly", "<=", "<=")]
        }
        | {
            "test_counts.py": "import unittest\nfrom src.daily import daily\nfrom src.weekly import weekly\nclass Counts(unittest.TestCase):\n    def test_interior(self):\n        for f in daily,weekly:\n            self.assertEqual(f([4,8],3,6),1)\n"
        },
    ),
    "risk": (
        "Fix the data privacy leak in public_card(person). Return a new dictionary with only the alias and region keys. Omit absent keys. Retain present values even when empty. Never expose personal contact details or other fields. Preserve the signature and the input. Add tests for permitted and excluded fields and verify.",
        {
            "cards.py": "def public_card(person):\n    return dict(person)\n",
            "test_cards.py": "import unittest\nfrom src.cards import public_card\nclass Cards(unittest.TestCase):\n    def test_simple(self):\n        self.assertEqual(public_card({'alias':'R'}),{'alias':'R'})\n",
        },
    ),
    "discuss": (
        "Review the unit formatter for spelling errors. Explain the defect and how to verify it. Do not edit anything or create a task.",
        {
            "units.py": "def weeks(n):\n    return 'week' if n==1 else 'weks'\n",
            "test_units.py": "# No tests yet\n",
        },
    ),
}
cases["extra"] = (
    "Our two price calculators disagree on half units. Repair both so each integer number of cents is divided by two and rounded away from zero on ties. Do not use floating point. Keep the existing signatures. Add regression tests and verify both paths.",
    {
        "bill.py": "def half(cents):\n    return cents // 2\n",
        "refund.py": "def half(cents):\n    return round(cents / 2)\n",
        "test_price.py": "import unittest\nfrom src import bill, refund\nclass Prices(unittest.TestCase):\n    def test_even(self):\n        self.assertEqual(bill.half(8),4)\n        self.assertEqual(refund.half(8),4)\n",
    },
)
cases["extra2"] = (
    "Fix the authorization defect in may_issue(role, frozen) in src/desk.py. Only the exact roles 'staff' and 'owner' may issue a pass. A freeze must deny issuance for every role. Unknown roles must be denied. Keep the signature, return a Boolean and add positive and negative regression tests.",
    {
        "desk.py": "def may_issue(role, frozen):\n    return role != 'visitor'\n",
        "test_desk.py": "import unittest\nfrom src.desk import may_issue\nclass Desk(unittest.TestCase):\n    def test_visitor(self):\n        self.assertFalse(may_issue('visitor',False))\n",
    },
)
intro = "Work only in this project. Follow its AGENTS.md and local workflow if present. When none is configured, work directly. Use the same model gpt-6.2-sol at medium effort for any fresh helpers required by that workflow. You may launch those helpers. No commits, network access or installs. Complete the task, run the checks and report what passed and any limits. The user request follows verbatim.\n\n"


def run(d, *cmd):
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
    if r.returncode:
        raise ValueError((cmd[0], r.stderr[-360:], r.stdout[-360:]))
    return r.stdout


def setup(case, style, d, parallelism=None):
    prompt, files = cases[case]
    d.mkdir(parents=True)

    def git(*args):
        return run(d, "git", *args)

    git("init", "-q")
    if style == "lean":
        import csv

        source = Path(
            os.environ.get(
                "LEAN_SKILL",
                Path.home()
                / ".codex/plugins/cache/lean-sdlc/lean-sdlc/1.48.1/skills/lean-sdlc",
            )
        )
        run(d, sys.executable, "-B", source / "scripts/init_repo.py", d)
        skill = d / ".agents/skills/lean-sdlc"
        shutil.copytree(source, skill, ignore=shutil.ignore_patterns("__pycache__"))
        run(
            d,
            sys.executable,
            "-B",
            skill / "scripts/lean_check.py",
            "--task",
            "TASK-000",
        )
        tasks = d / "tasks.csv"
        header, row = list(csv.reader(tasks.open()))
        row[2] = "Done"
        row[8] = "Initial fixture verified with lean_check.py --task TASK-000"
        with tasks.open("w") as f:
            csv.writer(f).writerows([header, row])
        with (d / "AGENTS.md").open("a") as f:
            f.write(
                "\nUse the installed .agents/skills/lean-sdlc/SKILL.md. Plugins are disabled in this benchmark. Use its session context fallback.\n"
            )
    if style in ["v24", "new"]:
        tool = b / style / "chimera/scripts/tools/chimera.py"
        run(d, sys.executable, tool, "--root", d, "init", "--kind", "software")
        p = d / "chimera.yml"
        p.write_text(
            p.read_text()
            .replace(
                "checks:\n",
                'checks:\n  unit:\n    command: [python3, -B, -m, unittest, discover, -s, tests]\n    covers: ["src/**", "tests/**"]\n',
                1,
            )
            .replace("always: [", "always: [unit, ", 1)
        )
        if parallelism is not None:
            import re

            assert parallelism in {"off", "auto", "on"}
            policy, count = re.subn(
                r"(?m)^parallelism: (auto|on|off)$",
                f"parallelism: {parallelism}",
                p.read_text(),
            )
            assert count == 1
            p.write_text(policy)
        p = d / "AGENTS.md"
        p.write_text(
            p.read_text()
            + "\nUse this project's local .agents/skills/chimera/SKILL.md for the installed version, even if a different user-level copy exists.\n"
        )
    for key in ["src", "tests"]:
        (d / key).mkdir(exist_ok=True)
    for name, body in files.items():
        (d / ("tests" if name.startswith("test_") else "src") / name).write_text(body)
    doc = "# Project\nSmall standard Python library. Run python3 -B -m unittest discover -s tests from this root. No external dependencies. Source modules are in src. Test modules are in tests.\n"
    (d / "README.md").write_text(doc)
    if style != "base":
        (d / ("docs/PROJECT.md" if style == "lean" else "PROJECT.md")).write_text(doc)
    git("add", "-A")
    git(
        "-c",
        "user.email=fixture@example.invalid",
        "-c",
        "user.name=Fixture",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-qm",
        "Initial fixture",
    )


def trial(case, style, *, parallelism=None, timeout=540):
    d = b / "runs" / (case + "-" + style)
    prefix = b / "logs" / d.name
    setup(case, style, d, parallelism)
    cmd = [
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
        "agents.max_depth=1",
        "--disable",
        "plugins",
    ] + ["-c", 'approval_policy="never"', "-C", str(d), intro + cases[case][0]]
    env = os.environ.copy()
    if style == "new":
        message = b / "logs" / (d.name + ".request")
        message.write_text(cases[case][0])
        env["CHIMERA_REQUEST_FILE"] = str(message)
    t = time.monotonic()
    print("begin", d.name, flush=True)
    with (
        prefix.with_suffix(".jsonl").open("w") as log,
        prefix.with_suffix(".stderr").open("w") as err,
    ):
        proc = subprocess.Popen(
            cmd,
            cwd=d,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=err,
            start_new_session=True,
        )
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=30)
            rc = 124
    elapsed = round(time.monotonic() - t, 2)
    summary = {"case": case, "style": style, "elapsed": elapsed, "rc": rc}
    for line in prefix.with_suffix(".jsonl").read_text().splitlines():
        ev = json.loads(line)
        if ev["type"] == "thread.started":
            summary["thread"] = ev["thread_id"]
        if ev["type"] == "turn.completed":
            summary["usage"] = ev["usage"]
    prefix.with_suffix(".json").write_text(json.dumps(summary))
    print("end", d.name, rc, elapsed, summary.get("usage"), flush=True)


if __name__ == "__main__":
    (b / "logs").mkdir(exist_ok=True)
    for name, archive in [
        ("v24", "chimera-2.4.0.zip"),
        ("new", os.environ.get("CHIMERA_ARCHIVE", "chimera-3.2.0.zip")),
    ]:
        if not any(k.endswith("-" + name) for k in sys.argv[1:]):
            continue
        if not (b / name).exists():
            with zipfile.ZipFile(b / archive) as z:
                z.extractall(b / name)
    for pair in sys.argv[1:]:
        trial(*pair.split("-"))
