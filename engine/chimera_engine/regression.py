"""Check the regression against the original deliverable, outside the user's tree."""

from pathlib import Path
import tempfile

from . import local_work as work
from .records import ChimeraError, matches, matches_owns
from .rolling import copy_inputs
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


def verify(project, task, folder, saved, files, changed):
    names = list(targets(project, task, changed))
    if not names:
        raise ChimeraError("no corrected deliverable to restore")
    checks = {
        c["check"]: project.policy.checks[c["check"]]
        for c in task.meta["acceptance"]
        if c["method"] == "automated" and "regression" in c.get("proves", [])
    }
    caught = {}
    for name in names:
        for key, spec in checks.items():
            if "command" not in spec or not matches(name, spec.get("covers", [])):
                continue
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                copy_inputs(project.root, files, root)
                if run_check(root, key, spec).state != "passing":
                    raise ChimeraError(f"{key} must pass on an isolated copy before restoration")
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                copy_inputs(project.root, files, root)
                if name in saved["files"]:
                    old = folder / "original"
                    if work._hash_path(old, name) != saved["files"][name]:
                        raise ChimeraError(f"original input changed: {name}")
                    copy_inputs(old, [name], root)
                else:
                    (root / name).unlink()
                result = run_check(root, key, spec)
                if result.state == "failing" and all(a.code == 1 for a in result.attempts):
                    caught[name] = result.as_dict()
                    break
        if name not in caught:
            raise ChimeraError(f"restoring {name} did not fail a covering regression check")
    return caught
