"""Measure only pinned artifacts. All defect trials run in separate directories."""

import ast
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

from .journal import require, snapshot, valid_name
from .records import digest, is_text, matches
from .verify import run_check

OPS = {
    "number": 5,
    "unchanged": 2,
    "signature": 3,
    "equals": 3,
    "contains": 3,
    "excludes": 3,
    "exists": 2,
}
CODE = {
    ".py",
    ".c",
    ".h",
    ".cc",
    ".cpp",
    ".hpp",
    ".rs",
    ".go",
    ".ts",
    ".tsx",
    ".jsx",
    ".js",
    ".java",
    ".swift",
    ".kt",
    ".rb",
    ".cs",
    ".php",
    ".sql",
    ".sh",
    ".vue",
    ".mjs",
}


def numeric(x):
    return type(x) in (float, int) and math.isfinite(x)


def validate(specs, tree):
    require(isinstance(specs, list), "rules must be a list")
    for row in specs:
        require(
            isinstance(row, list)
            and row
            and isinstance(row[0], str)
            and len(row) == OPS.get(row[0]),
            "invalid rule. See references/cli.md",
        )
        op, name, *args = row
        valid_name(name)
        if op in ("unchanged", "signature"):
            require(name in tree, f"missing original {name}")
        if args:
            require(is_text(args[0]), "missing rule argument")
        if op == "number":
            require(
                numeric(args[1]) and numeric(args[2]) and args[1] <= args[2],
                "invalid limits",
            )


def signature(data, name):
    nodes = [
        f
        for f in ast.parse(data).body
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name == name
    ]
    require(len(nodes) == 1, f"need one function {name}")
    f = nodes[0]
    return (
        type(f).__name__,
        ast.dump(f.args),
        ast.dump(f.returns) if f.returns else None,
    )


def measure(project, journal, job, tree):
    results = []
    for rule in job["rules"]:
        op, name, *args = rule
        require(name in tree, f"missing rule input {name}")
        data = (project.root / name).read_bytes()
        if op == "unchanged":
            ok = tree[name] == job["before"][name]
        elif op == "signature":
            orig = journal.restore(job["before"][name][0])
            ok = signature(data, args[0]) == signature(orig, args[0])
        elif op == "number":
            value = json.loads(data)[args[0]]
            ok = numeric(value) and args[1] <= value <= args[2]
        elif op == "exists":
            ok = True
        elif op == "equals":
            ok = data == args[0].encode()
        else:
            ok = (args[0].encode() in data) == (op == "contains")
        require(ok, f"failed {op} on {name}")
        results.append(rule)
    return results


def copy_inputs(root, tree, target):
    for name, (expected, _) in tree.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, dest)
        require(digest(dest.read_bytes()) == expected, "input changed during copy")


def is_test(name, policy):
    p = Path(name)
    return (
        matches(name, policy.acceptance_tests)
        or "tests" in p.parts
        or p.name.startswith("test_")
        or p.stem.endswith(("_test", ".test", ".spec"))
    )


def run(project, journal, job, tree, changed):
    policy = project.policy
    results = measure(project, journal, job, tree)
    active = set(policy.always) | set(job["checks"])
    for name, spec in policy.checks.items():
        if any(matches(f, spec.get("covers", [])) for f in changed):
            active.add(name)
    commands = [k for k in sorted(active) if "command" in policy.checks[k]]
    targets = [n for n in changed if not is_test(n, policy)]
    code = [n for n in targets if Path(n).suffix.lower() in CODE]
    for name in changed:
        if name in code or job["route"] == "direct":
            require(
                any(
                    matches(name, policy.checks[k].get("covers", [])) for k in commands
                ),
                f"no project command covers {name}",
            )
    reports = {}
    for key in sorted(active):
        result = run_check(project.root, key, policy.checks[key])
        require(
            result.state == "passing",
            f"{key} {result.state}: {result.attempts[-1].tail[-850:]}",
        )
        require(tree == snapshot(project), f"{key} changed project inputs")
        reports[key] = result.as_dict()
    caught = {}
    if "bug" in job.get("work", [job["route"]]):
        require(
            targets and commands, "bug needs a corrected target and regression command"
        )
        for name in targets:
            if name not in job["before"] and code and name not in code:
                continue
            if code and name not in code:
                continue
            for key in commands:
                if not matches(name, policy.checks[key].get("covers", [])):
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    copy = Path(tmp)
                    copy_inputs(project.root, tree, copy)
                    spec = policy.checks[key]
                    require(
                        run_check(copy, key, spec).state == "passing",
                        f"{key} needs a reproducible project copy",
                    )
                    path = copy / name
                    if name in job["before"]:
                        h, mode = job["before"][name]
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(journal.restore(h))
                        path.chmod(mode)
                    else:
                        path.unlink()
                    red = run_check(copy, key, spec)
                    if red.state == "failing" and all(
                        a.code == 1 for a in red.attempts
                    ):
                        caught[name] = red.as_dict()
                        break
            require(
                name in caught,
                f"restoring {name} did not fail a covering regression check",
            )
    require(tree == snapshot(project), "project changed during checks")
    return dict(checks=reports, rules=results, restored=caught, software=bool(code))


def witness(project, tree, source):
    """Run explicitly supplied reviewer code once. Never execute saved output."""
    require(is_text(source), "pipe an independent Python check")
    program = ast.parse(source)

    def measured(x):
        return isinstance(x, ast.Assert) and any(
            isinstance(v, ast.Name) for v in ast.walk(x.test)
        )

    require(
        any(measured(x) for x in ast.walk(program)),
        "include an assertion about actual behavior",
    )
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)
        copy_inputs(project.root, tree, copy)
        # Report actual assertion execution, including the zero-iteration case.
        # Two leading underscores trigger Python class name mangling.
        counter = "_chimera_hits"
        while counter in source:
            counter += "_"
        for parent in list(ast.walk(program)):
            for field, value in ast.iter_fields(parent):
                if isinstance(value, list) and any(
                    isinstance(v, ast.Assert) for v in value
                ):
                    updated = []
                    for v in value:
                        updated.append(v)
                        if measured(v):
                            updated.append(ast.parse(f"{counter}.append(1)").body[0])
                    setattr(parent, field, updated)
        body = ast.unparse(ast.fix_missing_locations(program))
        script = (
            f"{counter}=[]\nexec(compile("
            + repr(body)
            + f",'<review>','exec'))\nif not {counter}: raise RuntimeError('no executed assertion')\nprint('__CHIMERA_EXECUTED__')"
        )
        report = run_check(
            copy,
            "witness",
            dict(command=[sys.executable, "-B", "-c", script], timeout=60),
        )
        require(tree == snapshot(project), "project changed during review")
        data = report.as_dict()
        if not report.attempts[-1].tail.rstrip().endswith("__CHIMERA_EXECUTED__"):
            data["state"] = "invalid" if report.state == "passing" else report.state
        return dict(source=source, report=data)


def eligible(job):
    """Reuse the reviewed suite only when each restored defect actually failed it."""
    if (
        job.get("tasks")
        or job["risks"]
        or job.get("work", [job["route"]]) != ["bug"]
        or not job["proof"]["restored"]
    ):
        return []
    checks = {v["check"] for v in job["proof"]["restored"].values()}
    return sorted(checks) if len(checks) == 1 else []


def repeat(project, job, tree, name):
    require(name in eligible(job), "need independent assertions for this revision")
    with tempfile.TemporaryDirectory() as tmp:
        copy_inputs(project.root, tree, Path(tmp))
        report = run_check(Path(tmp), name, project.policy.checks[name])
        require(tree == snapshot(project), "project changed during review")
        return dict(check=name, report=report.as_dict())
