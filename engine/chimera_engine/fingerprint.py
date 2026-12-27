"""Four fingerprints, so a stale result can say *why* it is stale.

  intent        task contract + every mandatory record (rules, decisions, policies, contracts)
  artifact      every tracked file EXCEPT knowledge, acceptance tests, policy and declared exclusions
  environment   interpreter, platform, dependency lockfiles, declared tool versions
  verification  acceptance tests, the task's check definitions, engine version

Artifacts are narrowed by exclusion, not inclusion: forgetting an exclusion costs a rerun,
forgetting an inclusion would let a change through unverified. Content comes from Git
(index plus modified tracked files), so untracked clutter such as .DS_Store never counts.
"""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .context import closure
from .records import ChimeraError, digest, git, is_git, matches


def blobs(root):
    if not is_git(root):
        raise ChimeraError("fingerprints need a Git checkout (run git init and commit)")
    result = {}
    for entry in git(root, "ls-files", "-s", "-z").split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            result[path] = meta.split()[1]
    modified = [n for n in git(root, "diff", "--name-only", "-z").split("\0") if n]
    present = [n for n in modified if (Path(root) / n).is_file()]
    for n in set(modified) - set(present):
        result.pop(n, None)
    if present:
        proc = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=root, input="\n".join(present),
                              capture_output=True, text=True, check=True)
        for name, h in zip(present, proc.stdout.split()):
            result[name] = h
    return result


def untracked(root):
    return [n for n in git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if n]


def engine_hash():
    here = Path(__file__).resolve().parent
    return digest({p.relative_to(here).as_posix(): p.read_bytes().hex() for p in sorted(here.rglob("*.py"))})


def _executable(root, command):
    """Use the check's working directory and PATH. Preserve a virtualenv symlink's identity."""
    name = command[0]
    if os.path.dirname(name):
        return Path(os.path.abspath(Path(root) / name))
    search = os.pathsep.join(str(Path(root) / p) for p in os.get_exec_path())
    return Path(shutil.which(name, path=search) or root / name)


def _identity(path, root):
    # A prior build step may recreate a project executable. Project inputs have their own hashes.
    real = path.resolve()
    if real.is_relative_to(root) and path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    try:
        info = path.stat()
        return [str(path), digest([str(real), info.st_size, info.st_mtime_ns, info.st_mode])]
    except OSError:
        return None


def _tool(path, measured):
    """A restored executable can have the same size and timestamp but different bytes."""
    try:
        target = path.resolve()
        if not target.is_file():
            return None
        if target not in measured:
            h = hashlib.sha256()
            with target.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(block)
                mode = os.fstat(stream.fileno()).st_mode
            measured[target] = digest([str(target), mode, h.hexdigest(), os.access(path, os.X_OK)])
        return measured[target]
    except OSError:
        return None


def operands(command):
    """Include explicit file operands in both positional and --option=value form."""
    for arg in command[1:]:
        if arg.startswith("-"):
            _, _, arg = arg.partition("=")
        if arg:
            yield arg


def _command_files(root, exe, spec, measured, outputs):
    """Direct script arguments can be hidden from the normal working tree by ignore rules."""
    identity = _tool(exe, measured)
    if not identity:
        return None
    scripts = {}
    for arg in operands(spec["command"]):
        if arg in outputs:
            continue
        path = root / arg
        try:
            if path.is_file() and path.resolve().is_relative_to(root):
                scripts[arg] = _tool(path, measured)
        except OSError:
            return None
    return digest([identity, scripts])


def _python_env(exe):
    """Index version-bearing names in this virtualenv only. No imports or package manager."""
    prefix = exe.parent.parent
    cfg = prefix / "pyvenv.cfg"
    if not cfg.is_file():
        return None
    roots = [prefix / "Lib/site-packages", *(prefix / "lib").glob("python*/site-packages")]
    names = sorted(p.name for folder in roots if folder.is_dir()
                   for p in folder.iterdir() if p.name.endswith((".dist-info", ".egg-info")))
    return digest([digest(cfg.read_bytes()), names])


def requirements(policy):
    """Bind the required names and probe definitions without saving arguments or output."""
    env = policy.environment
    return {**{"file:" + f: True for f in env.get("files") or []},
            **{"definition:" + k: digest(v) for k, v in (env.get("commands") or {}).items()}}


def environment(policy, root, task=None, *, integration=None, probes=None):
    """Passive identity by default. Explicit operations supply a command-local probe dictionary."""
    env = policy.environment
    root = Path(root)
    parts = {"python": sys.version.split()[0], "platform": f"{platform.system()}-{platform.machine()}"}
    for name in env.get("files") or []:
        path = root / name
        parts[f"file:{name}"] = digest(path.read_bytes()) if path.is_file() else None
    names = set(policy.always)
    if task:
        names.update(task_checks(task))
    if integration:
        names.add(integration)
    tools = {name: policy.checks.get(name, {}).get("command") for name in names}
    # A generated artifact passed to a consumer is measured after its producer runs.
    outputs = {p for name in names for p in policy.checks.get(name, {}).get("outputs", ())}
    tools["<Chimera>"] = [sys.executable]
    for name, cmd in (env.get("commands") or {}).items():
        tools["probe:" + name] = cmd
        parts["definition:" + name] = digest(cmd)
        if probes is not None:
            from .verify import run_once
            key = digest([str(root), cmd])
            if key not in probes:
                output = []
                attempt = run_once(root, {"command": cmd, "timeout": 20},
                                   inspect_output=output.append)
                if attempt.kind != "pass":
                    raise ChimeraError(f"environment command {name} did not pass ({attempt.kind}). "
                                       "Verification incomplete. Earlier evidence has not been refreshed.")
                probes[key] = digest(output[0])
            parts["cmd:" + name] = probes[key]
    seen, measured = {}, {}
    for name, cmd in sorted(tools.items()):
        if not cmd:
            continue
        exe = _executable(root, cmd)
        parts["executable:" + name] = _identity(exe, root)
        spec = policy.checks.get(name, {})
        if spec.get("reusable") is True:
            from .verify import scrubbed_env
            parts["variables:" + name] = digest(scrubbed_env(spec.get("env", [])))
            parts["tool:" + name] = _command_files(root, exe, spec, measured, outputs)
        if exe.parent not in seen:
            seen[exe.parent] = _python_env(exe)
        elif not spec.get("reusable"):
            continue
        if packages := seen[exe.parent]:
            parts["packages:" + name] = packages
    return parts


def environment_difference(saved, current, *, passive=False):
    if not isinstance(saved, dict):
        return "environment not recorded"
    changed = sorted(k for k in saved.keys() | current.keys()
                     if not (passive and k.startswith("cmd:")) and
                     (saved.get(k) != current.get(k) or (k.startswith("file:") and current.get(k) is None)))
    if missing := [key[5:] for key in changed if key.startswith("file:") and current.get(key) is None]:
        return "required environment file missing: " + ", ".join(missing[:5])
    if changed:
        reason = "environment changed in this session: " + ", ".join(changed[:5])
        for key in changed:
            old, new = saved.get(key), current.get(key)
            if key.startswith("executable:") and isinstance(old, list) and isinstance(new, list) and old[0] != new[0]:
                reason += f" ({old[0]} → {new[0]})"
                break
        return reason + ". Restore the original environment or verify again"
    return ""


def task_checks(task):
    ids = set()
    for c in task.meta.get("acceptance", []) or []:
        if isinstance(c, dict) and c.get("method") == "automated":
            ids.add(c.get("check"))
            if c.get("sensitivity"):
                ids.add(c["sensitivity"])
    return sorted(i for i in ids if i)


def request_checks(policy, tasks, integration):
    names = set(policy.always)
    if integration:
        names.add(integration)
    for task in tasks:
        names.update(task_checks(task))
    return names


def compute(project, task_id, *, probes=None):
    policy, root = project.policy, project.root
    task = project.task(task_id)
    c = closure(project, task_id)
    files = blobs(root)
    protected = list(project.record_globs) + policy.acceptance_tests + [
        "chimera.yml", ".chimera/**"] + policy.artifacts_exclude
    parts = {
        "intent": {"task-contract": digest(task.contract()),
                   **{i: digest(project.get(i).raw) for i in c.full}},
        "artifact": {p: h for p, h in files.items() if not matches(p, protected)},
        "environment": environment(policy, root, task, probes=probes),
        "verification": {**{p: h for p, h in files.items() if matches(p, policy.acceptance_tests)},
                         **{f"check:{k}": digest(policy.checks.get(k)) for k in task_checks(task)},
                         "engine": engine_hash()},
    }
    return {name: {"hash": digest(value), "parts": value} for name, value in parts.items()}


def explain(old, new):
    """Human-readable reasons why evidence recorded under `old` no longer applies to `new`."""
    reasons = []
    for name in ("intent", "artifact", "environment", "verification"):
        a, b = old.get(name, {}), new.get(name, {})
        if a.get("hash") == b.get("hash"):
            continue
        pa, pb = a.get("parts", {}), b.get("parts", {})
        keys = sorted(k for k in set(pa) | set(pb) if pa.get(k) != pb.get(k)
                      and not (name == "environment" and k.startswith("cmd:") and k not in pb
                               and "definition:" + k[4:] in pb))
        if not keys:
            continue
        shown = ", ".join(keys[:5]) + (f" and {len(keys) - 5} more" if len(keys) > 5 else "")
        reasons.append(f"{name} changed: {shown}")
    return reasons
