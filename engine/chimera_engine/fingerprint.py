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

import platform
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


def environment(policy, root):
    env = policy.environment
    parts = {"python": sys.version.split()[0], "platform": f"{platform.system()}-{platform.machine()}"}
    for name in (env.get("files") or []):
        path = Path(root) / name
        parts[f"file:{name}"] = digest(path.read_bytes()) if path.is_file() else None
    for name, cmd in (env.get("commands") or {}).items():
        try:
            proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=20)
            parts[f"cmd:{name}"] = (proc.stdout + proc.stderr).strip()[:200]
        except (OSError, subprocess.TimeoutExpired) as exc:
            parts[f"cmd:{name}"] = f"unavailable: {exc}"
    return parts


def task_checks(task):
    ids = set()
    for c in task.meta.get("acceptance", []) or []:
        if isinstance(c, dict) and c.get("method") == "automated":
            ids.add(c.get("check"))
            if c.get("sensitivity"):
                ids.add(c["sensitivity"])
    return sorted(i for i in ids if i)


def compute(project, task_id):
    policy, root = project.policy, project.root
    task = project.task(task_id)
    c = closure(project, task_id)
    files = blobs(root)
    protected = [d.rstrip("/") + "/**" for d in policy.knowledge_dirs] + policy.acceptance_tests + [
        "chimera.yml", ".chimera/**"] + policy.artifacts_exclude
    parts = {
        "intent": {"task-contract": digest(task.contract()),
                   **{i: digest(project.get(i).raw) for i in c.full}},
        "artifact": {p: h for p, h in files.items() if not matches(p, protected)},
        "environment": environment(policy, root),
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
        keys = sorted(k for k in set(pa) | set(pb) if pa.get(k) != pb.get(k))
        shown = ", ".join(keys[:5]) + (f" and {len(keys) - 5} more" if len(keys) > 5 else "")
        reasons.append(f"{name} changed: {shown}")
    return reasons
