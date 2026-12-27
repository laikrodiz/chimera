"""Check the regression against the original deliverable, outside the user's tree."""

from pathlib import Path
import tempfile

from . import local_work as work
from .records import ChimeraError, digest, matches, matches_owns
from .rolling import copy_inputs, isolated_checks
from .verify import run_check


def targets(project, task, names):
    skip = project.record_globs + project.policy.acceptance_tests + project.policy.artifacts_exclude
    for name in names:
        parts = Path(name).parts
        if (
            name == "chimera.yml"
            or matches(name, skip)
            or not matches_owns(name, task.links("owns"))
            or any(p in {"tests", "test", "__tests__"} for p in parts)
            or Path(name).stem.startswith("test_")
            or Path(name).stem.endswith(("_test", ".test", ".spec"))
        ):
            continue
        yield name


def capture(project, task, files, folder):
    original = folder / "original"
    for name in targets(project, task, files):
        copy_inputs(project.root, [name], original)
        if work._hash_path(original, name) != files[name]:
            raise ChimeraError(f"changed during capture: {name}")


def capture_tests(project, task, files, folder):
    from .planning import review_inputs

    tests = work.test_paths(project.policy, files) | review_inputs(project, files).keys()
    owned = [name for name in tests if matches_owns(name, task.links("owns"))]
    copy_inputs(project.root, owned, folder / "test-originals")


def original_tests(project, task, folder, before, files, edited, plan):
    """A refactor must still satisfy the pre-edit suite, independent of edits to that suite."""
    original = folder / "test-originals"
    keys = sorted({c["check"] for c in task.meta["acceptance"]
                   if c["method"] == "automated" and "command" in project.policy.checks[c["check"]]})
    revised = {p for a in plan.get("amendments", ()) for p in a.get("tests", ())}
    for path in revised:
        if files.get(path) != plan["review_inputs"].get(path):
            raise ChimeraError(f"reviewed test {path} changed again. Restore it or amend --revise-test.")
    prior = [p for p in edited if p in before and p not in revised]
    if not prior:
        return
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        copy_inputs(project.root, files, root)
        for p in prior:
            if not (original / p).is_file() or work._hash_path(original, p) != before[p]:
                raise ChimeraError(f"restore the original test {p} or amend with --revise-test and review")
        copy_inputs(original, prior, root)
        checks = isolated_checks(project, root, keys)
        for key in keys:
            if run_check(root, key, checks[key]).state != "passing":
                raise ChimeraError(f"{key}: original refactor tests must pass. Restore behavior or amend --revise-test.")


def criteria(project, task):
    """Key the expected failure signal by the criterion and its frozen command."""
    checks = {}
    commands = {}
    for c in task.meta["acceptance"]:
        kinds = {"regression", "integrity"}.intersection(c.get("proves", []))
        if not kinds:
            continue
        spec = project.policy.checks.get(c.get("check"), {})
        if len(kinds) != 1 or c["method"] != "automated" or "command" not in spec or not c.get("lines"):
            raise ChimeraError(f"{task.id}/{c['id']}: use a separate automated command and request lines "
                               "for regression or integrity")
        kind = kinds.pop()
        command = tuple(spec["command"])
        if commands.setdefault(command, kind) != kind:
            raise ChimeraError(f"{task.id}: use separate commands for regression and integrity")
        marker = f"CHIMERA_{kind.upper()} {c['id']}"
        checks.setdefault(c["check"], {})[marker] = (kind, c["id"])
    if checks and "regression" not in commands.values():
        raise ChimeraError(f"{task.id}: integrity needs a separate regression criterion in this bug task")
    return checks


def _signal(output):
    """Read the whole stream before truncation. No signal is distinct from a malformed one."""
    lines = output.splitlines()
    markers = [line for line in lines if line.startswith(("CHIMERA_REGRESSION ", "CHIMERA_INTEGRITY "))]
    if not markers:
        return None
    return markers[0] if markers == lines[-1:] else ""


def _probe(project, folder, saved, files, key, name=None):
    """Use a fresh input tree for every execution, including the clean control."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        copy_inputs(project.root, files, root)
        if name is not None:
            if name in saved["files"]:
                old = folder / "original"
                if work._hash_path(old, name) != saved["files"][name]:
                    raise ChimeraError(f"original input changed: {name}")
                copy_inputs(old, [name], root)
            else:
                (root / name).unlink()
        markers = set()
        result = run_check(root, key, isolated_checks(project, root, [key])[key],
                           inspect_output=lambda output: markers.add(_signal(output)))
        return result, markers


def replay(project, task, folder, saved, changed, previous, results, binding):
    """Revalidate the whole restoration trial. A working-tree pass cannot replace any control."""
    if not previous or previous.get("result") != "verified" or previous.get("unstable"):
        return
    restored = previous.get("restored")
    if not restored or previous.get("restoration_seal") != digest([binding, restored]):
        return
    if any(results[key].get("execution", {}).get("reason") != "unchanged" for key in criteria(project, task)):
        return
    if set(targets(project, task, changed)) != set(restored):
        return
    for name in restored:
        if name in saved["files"]:
            original = folder / "original"
            if not (original / name).is_file() or work._hash_path(original, name) != saved["files"][name]:
                raise ChimeraError(f"original input changed: {name}")
    return restored


def verify(project, task, folder, saved, files, changed):
    names = sorted(targets(project, task, changed))
    if not names:
        raise ChimeraError("no corrected deliverable to restore")
    checks = criteria(project, task)
    needed = {cid for signals in checks.values() for kind, cid in signals.values() if kind == "regression"}
    if not needed:
        raise ChimeraError("a software bug needs an automated regression check")
    # Only this task and this invocation. Never reuse the working-tree run or a prior finish.
    clean = set()
    caught = {}
    for name in names:
        for key, signals in checks.items():
            if name in caught and not any(cid in needed for _, cid in signals.values()):
                continue
            if not matches(name, project.policy.checks[key].get("covers", [])):
                continue
            if key not in clean:
                control, markers = _probe(project, folder, saved, files, key)
                if control.state != "passing" or markers != {None}:
                    detail = work._failure_summary(control.as_dict())
                    raise ChimeraError(f"{key} must pass on an isolated copy without a failure signal before restoration"
                                       f"{detail}. Check isolated paths, .venv and self-contained node_modules.")
                clean.add(key)
            result, markers = _probe(project, folder, saved, files, key, name)
            if result.state == "passing" and markers == {None}:
                continue
            if result.state != "failing" or any(a.code != 1 for a in result.attempts):
                raise ChimeraError(f"{key}: unreliable check restoring {name} ({result.state})")
            if len(markers) != 1 or not markers.issubset(signals):
                expected = " or ".join(sorted(signals))
                raise ChimeraError(f"{key}: restoring {name} needs exactly one matching final line: {expected}")
            kind, cid = signals[markers.pop()]
            needed.discard(cid)
            evidence = dict(result.as_dict(), kind=kind, criterion=cid)
            if name in caught:
                caught[name].setdefault("additional", []).append(evidence)
            else:
                caught[name] = evidence
        if name not in caught:
            raise ChimeraError(f"restoring {name} did not fail a covering check with a matching signal")
    if needed:
        raise ChimeraError("no restored behavior failure for " + ", ".join(sorted(needed)))
    return caught


def proof(restored):
    """Keep the review binding independent of timings and console output."""
    found = {}
    for name, result in sorted(restored.items()):
        for item in [result, *result.get("additional", [])]:
            if "criterion" not in item:
                raise ChimeraError("regression evidence predates 1.9. Run finish again.")
            found.setdefault(item["criterion"], []).append(name)
    return found
