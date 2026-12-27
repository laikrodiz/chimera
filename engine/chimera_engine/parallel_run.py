"""Safe parallel integration: run-owned Git integration worktree, guarded land/retire, and atomic non-Git copy."""
from __future__ import annotations

import datetime as dt
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import retire
from .records import FINISHED, PRUNE_DIRS, ChimeraError, git, is_git, matches_owns


def _git_dir_path(root):
    raw = git(root, "rev-parse", "--git-dir").strip()
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (Path(root) / p).resolve()


def _git_common_dir(root):
    raw = git(root, "rev-parse", "--git-common-dir").strip()
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (Path(root) / p).resolve()


def _git_head(root):
    return git(root, "rev-parse", "HEAD").strip()


def _git_branch(root):
    proc = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=root, capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise ChimeraError("main checkout is in detached HEAD state; check out a branch before integrating or landing")
    return proc.stdout.strip()


def _check_no_git_op(root):
    gdir = _git_dir_path(root)
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer", "index.lock"):
        if (gdir / marker).exists():
            raise ChimeraError(f"unfinished Git operation in {root} ({marker}); finish or abort it first")


def check_clean_git(root, *, check_ignored=False):
    """Verify a Git checkout has no unfinished ops, hidden index flags, or dirty files."""
    _check_no_git_op(root)
    proc_ls = subprocess.run(["git", "ls-files", "-v", "-z"], cwd=root, capture_output=True)
    if proc_ls.returncode != 0:
        raise ChimeraError(f"git ls-files failed in {root}: {proc_ls.stderr.decode(errors='replace').strip()}")
    for entry in proc_ls.stdout.split(b"\0"):
        if not entry:
            continue
        if entry[:1].islower() or entry.startswith(b"S "):
            path = entry[2:].decode("utf-8", errors="replace")
            raise ChimeraError(f"hidden Git index flag in {root} can hide changes: {path}")
    cmd = ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false", "status", "--porcelain=v1", "--no-renames", "-z",
           "--untracked-files=normal", "--ignore-submodules=none"]
    if check_ignored:
        cmd.append("--ignored")
    proc = subprocess.run(cmd, cwd=root, capture_output=True)
    if proc.returncode != 0:
        raise ChimeraError(f"git status failed in {root}: {proc.stderr.decode(errors='replace').strip()}")
    if proc.stdout:
        items = [item[3:].decode("utf-8", errors="replace") for item in proc.stdout.split(b"\0")[:-1]]
        shown = ", ".join(items[:6]) + (f" (+{len(items) - 6} more)" if len(items) > 6 else "")
        raise ChimeraError(f"checkout {root} has uncommitted or preserved files: {shown}")


def run_manifest_path(root):
    return Path(root).resolve() / ".chimera" / "local" / "run.json"


def load_run(root):
    path = run_manifest_path(root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ChimeraError(
            f"corrupt integration manifest {path}: {exc}. Inspect it or run `python3 .chimera/chimera.py land --abort`."
        ) from exc
    req_str = ("run_id", "status", "branch", "base", "integration_branch", "integration_path")
    if (
        not isinstance(data, dict)
        or not all(isinstance(data.get(k), str) and data.get(k) for k in req_str)
        or not isinstance(data.get("tasks"), dict)
        or not all(isinstance(t, dict) for t in data["tasks"].values())
    ):
        raise ChimeraError(
            f"malformed integration manifest {path}. Inspect it or run `python3 .chimera/chimera.py land --abort`."
        )
    # Checkouts still used by an open run are not leftovers.
    using = set()
    if data["status"] != "landed":
        using = {data["integration_path"], *(t.get("worktree") for t in data["tasks"].values())}
    earlier = data.get("preserved") if isinstance(data.get("preserved"), list) else []
    data["preserved"] = [i for i in _merge_retained(earlier, retained_worktrees(root)) if i["path"] not in using]
    return data


def _own_folder(path):
    """Refuse to change records or checkouts through a redirected folder."""
    retire.require(path.parent.resolve() == path.parent, f"redirected folder: {path.parent}")
    return path


def _write_json(path, data):
    from .local_work import save
    save(_own_folder(path), data)


def save_run(root, data):
    _write_json(run_manifest_path(root), data)


def retained_path(root):
    return run_manifest_path(root).with_name("retained-worktrees.json")


def _merge_retained(*groups):
    """One entry per path that still exists. A later reason replaces an earlier one."""
    found = {}
    for group in groups:
        for item in group:
            if isinstance(item, dict) and all(isinstance(item.get(k), str) for k in ("task", "path", "reason")):
                found[item["path"]] = {k: item[k] for k in ("task", "path", "reason")}
    return [item for path, item in found.items() if os.path.lexists(path)]


def _read_retained(root):
    path = retained_path(root)
    if not os.path.lexists(path):
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("expected a list")
    return data


def retained_worktrees(root):
    """Existing checkouts left by earlier runs, as task, path and reason. Reads only."""
    try:
        return _merge_retained(_read_retained(root))
    except (OSError, ValueError) as exc:
        return [dict(task="records", path=str(retained_path(root)), reason=f"unreadable list of kept checkouts: {exc}")]


def _set_aside(path, label):
    """Keep an unreadable record for inspection instead of overwriting it."""
    saved = _own_folder(path).with_name(f"{label}-unreadable-{secrets.token_hex(4)}.json")
    os.replace(path, saved)
    return saved


def _retain(root, items):
    """Remember kept checkouts independently of the current run, which a later run replaces."""
    try:
        known = _read_retained(root)
    except (OSError, ValueError):
        known = []
        _set_aside(retained_path(root), "retained")
    entries = _merge_retained(known, items)
    if entries != known:
        _write_json(retained_path(root), entries)
    return entries


def clear_run(root):
    _own_folder(run_manifest_path(root)).unlink(missing_ok=True)


def _check_ignored_overwrite(root, rel_files, note=""):
    ignored_hits = []
    for rel in rel_files:
        dst = Path(root) / rel
        if dst.exists():
            chk = subprocess.run(["git", "check-ignore", "--quiet", rel], cwd=root)
            if chk.returncode == 0:
                ignored_hits.append(rel)
    if ignored_hits:
        extra = f" {note}" if note else ""
        raise ChimeraError(
            f"merge would replace local ignored file(s): {', '.join(ignored_hits)}.{extra}"
        )


def _open_task_count(project):
    return sum(1 for r in project.records.values() if r.type == "task" and r.status not in FINISHED)


def _is_linked_worktree(keeper_root, path):
    """Return True only if path is an actual linked Git worktree of keeper_root (never a hollow dir inside main)."""
    p = Path(path)
    if not p.is_dir() or not (p / ".git").is_file():
        return False
    try:
        resolved = p.resolve(strict=True)
        keeper = Path(keeper_root).resolve(strict=True)
        if resolved == keeper:
            return False
        top = Path(git(resolved, "rev-parse", "--show-toplevel").strip()).resolve()
        if top != resolved:
            return False
        if _git_common_dir(resolved) != _git_common_dir(keeper):
            return False
        if _git_dir_path(resolved).parent != _git_common_dir(keeper) / "worktrees":
            return False
        return True
    except (ChimeraError, OSError):
        return False


def _integration_dir(root, run_id):
    folder = Path(root).resolve() / ".chimera/local/worktrees"
    path = folder / run_id
    retire.require(path.parent == folder and path.resolve() == path, f"redirected or invalid integration path: {path}")
    return path


def _integration_path(root, run):
    """The run record may name only the checkout and branch that its own ID implies."""
    path = _integration_dir(root, run["run_id"])
    retire.require(run["integration_path"] == str(path)
                   and run["integration_branch"] == "chimera/integrate-" + run["run_id"],
                   f"integration record does not match run {run['run_id']}: {run['integration_path']}")
    return path


def _integration_tip(root, run):
    """Return the commit to land, only from this run's checkout on this run's branch."""
    path = _integration_path(root, run)
    owner, saved = _checkout_owner(root, path), run.get("owner")
    # Device numbers can change after a restart. Removal compares them too, landing does not.
    retire.require(saved is None or (isinstance(saved, list) and saved[1:] == owner[1:]),
                   f"{path} is not proven to be the checkout this run created. Inspect it before continuing")
    branch = "refs/heads/" + run["integration_branch"]
    head = git(path, "rev-parse", "--symbolic-full-name", "HEAD").strip()
    tip = _git_head(path)
    retire.require(head == branch and git(root, "rev-parse", "--verify", branch).strip() == tip,
                   f"HEAD of {path} is not the integration branch {run['integration_branch']}. "
                   "Switch back to that branch before continuing")
    return tip


def _forget_missing(root, run):
    """Release Git's entry for our missing checkout only. A general prune also drops unmounted user checkouts."""
    path = _integration_path(root, run)
    if os.path.lexists(path):
        return
    entries = git(root, "worktree", "list", "--porcelain").split("\n\n")
    entry = next((e.splitlines() for e in entries if e.startswith(f"worktree {path}\n")), None)
    if entry is None:
        return
    if f"branch refs/heads/{run['integration_branch']}" not in entry:
        head = next((line[5:] for line in entry if line.startswith("HEAD ")), "unknown")
        raise ChimeraError(
            f"missing integration checkout {path} was not on its integration branch. Save its commit with "
            f"`git branch NAME {head}`, run `git worktree remove {path}`, then retry")
    git(root, "worktree", "remove", str(path))


def _reattach_or_verify_integration(root, existing):
    """Ensure an active run's integration checkout is a genuine linked worktree; re-attach or fail loudly."""
    ipath = _integration_path(root, existing)
    if _is_linked_worktree(root, ipath):
        _integration_tip(root, existing)
        return ipath
    if ipath.exists():
        if ipath.is_dir() and not any(ipath.iterdir()):
            ipath.rmdir()
        else:
            raise ChimeraError(
                f"integration path {ipath} exists but is not a valid linked Git worktree; "
                "inspect or remove it, or run `python3 .chimera/chimera.py land --abort`"
            )
    int_branch = existing["integration_branch"]
    chk = subprocess.run(
        ["git", "rev-parse", "--verify", f"refs/heads/{int_branch}"],
        cwd=root,
        capture_output=True,
    )
    if chk.returncode == 0:
        _forget_missing(root, existing)
        ipath.parent.mkdir(parents=True, exist_ok=True)
        git(root, "worktree", "add", str(ipath), int_branch)
        existing["owner"] = _checkout_owner(root, ipath)
        save_run(root, existing)
        return ipath
    tasks = ", ".join(sorted(existing.get("tasks", {}).keys())) or "none"
    raise ChimeraError(
        f"active run {existing['run_id']} integration checkout and branch '{int_branch}' are missing "
        f"(integrated tasks: {tasks}); recover from git reflog or run `python3 .chimera/chimera.py land --abort`"
    )


def _require_started_in_local(project, task):
    """In local mode, refuse to integrate a task before `start TASK-ID` saves its baseline."""
    if project.policy.workflow != "local":
        return
    start_file = project.root.resolve() / ".chimera" / "local" / "work" / task.id / "start.json"
    if not start_file.is_file():
        raise ChimeraError(
            f"cannot integrate {task.id}: missing start baseline. "
            f"Run `python3 .chimera/chimera.py start {task.id}` before building and integrating."
        )


def _ensure_integration_worktree(root):
    existing = load_run(root)
    if existing and existing.get("status") != "landed":
        _reattach_or_verify_integration(root, existing)
        return existing
    branch = _git_branch(root)
    base = _git_head(root)
    run_id = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
    int_branch = f"chimera/integrate-{run_id}"
    int_dir = _integration_dir(root, run_id)
    int_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        git(root, "worktree", "add", "-b", int_branch, str(int_dir), base)
    except ChimeraError:
        # A failing checkout hook can leave a complete checkout with its own files.
        _retain(root, [dict(task="integration", path=str(int_dir), reason="creation failed")])
        raise
    if existing:
        _retain(root, existing["preserved"])
    data = {
        "run_id": run_id,
        "status": "active",
        "branch": branch,
        "base": base,
        "integration_branch": int_branch,
        "integration_path": str(int_dir),
        "owner": _checkout_owner(root, int_dir),
        "tasks": {},
        "preserved": [],
    }
    save_run(root, data)
    return data


def _checkout_owner(root, path):
    """Identify a checkout by its directory and by Git's own two-way link, never by its path alone."""
    path = Path(path)
    link = path / ".git"
    retire.require(link.is_file() and not link.is_symlink(), "not a linked checkout")
    admin = _git_dir_path(path)
    retire.require(admin.parent == _git_common_dir(root) / "worktrees", "belongs to another repository")
    back = Path((admin / "gitdir").read_text(encoding="utf-8").strip())
    back = back if back.is_absolute() else admin / back
    retire.require(back.parent.resolve() == path and back.name == ".git", "Git records a different location")
    return [*retire.identity(path), str(admin)]


def _retire_integration(root, run, *, landed=None):
    """Remove only the unchanged checkout this run created. Return None, or the reason it was kept."""
    path = Path(run["integration_path"])

    def inspect():
        tip = _integration_tip(root, run)  # The branch must hold every commit before its checkout can go.
        retire.require(run.get("owner") == _checkout_owner(root, path), "not proven to be the checkout this run created")
        retire.require(landed in (None, tip), "changed after landing")
        check_clean_git(path, check_ignored=True)

    try:
        inspect()
        retire.require(not retire.in_use([path]), "in use")
        inspect()  # The process inventory takes time. Git itself refuses locked or edited checkouts.
        git(root, "worktree", "remove", str(path))
    except (ChimeraError, OSError, ValueError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None


def _drop_merged_branch(root, run):
    """Return the branch name while it can still protect commits that the destination does not contain."""
    branch = run["integration_branch"]
    # With an upstream, `branch -d` compares against that instead of the destination.
    if not subprocess.run(["git", "merge-base", "--is-ancestor", "refs/heads/" + branch, "refs/heads/" + run["branch"]],
                          cwd=root, capture_output=True).returncode:
        subprocess.run(["git", "branch", "-d", branch], cwd=root, capture_output=True)
    left = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/" + branch], cwd=root, capture_output=True)
    return branch if not left.returncode else None


def _close_run(root, run, kept):
    """List this run's kept checkouts once. Earlier ones stay in the saved list and are only counted."""
    paths = {item["path"] for item in kept}
    earlier = [i for i in _retain(root, [*run.get("preserved", []), *kept]) if i["path"] not in paths]
    for item in kept:
        print(f"  Kept checkout ({item['task']}): {item['path']} — {item['reason']}")
    if earlier:
        print(f"  {len(earlier)} checkout(s) kept from earlier runs: {retained_path(root)}")


def _worker_checkouts(root, run):
    """No record shows who created these. Removing one can delete ignored files or a session's workspace."""
    ours = {str(root), run["integration_path"]}
    return _merge_retained(
        dict(task=tid, path=info.get("worktree"), reason="not created by Chimera. Check ignored files before removing it")
        for tid, info in sorted(run["tasks"].items()) if info.get("worktree") not in ours)


def _merge_files(root, commit):
    base = git(root, "merge-base", "HEAD", commit).strip()
    changes = git(root, "diff", "--name-only", "--no-renames", "-z", base, commit)
    return sorted(f for f in changes.split("\0") if f)


def check_scope(task, owns, changed, *, unchanged="", check_only=False):
    bad = [name for name in changed if not matches_owns(name, owns)]
    if not bad:
        return True
    for name in bad:
        print(f"OUT OF SCOPE {name}")
    label = "Scope check FAILED" if check_only else "Integrate BLOCKED"
    count = f"{len(bad)} of {len(changed)}" if check_only else str(len(bad))
    note = f" {unchanged} unchanged." if unchanged else ""
    print(f"{label} for {task.id}: {count} file(s) outside owns ({', '.join(owns)}).{note}")
    return False


def integrate_git(project, task, owns, source, *, no_merge=False, commit_merge=False, direct=False, staged=False):
    root = project.root.resolve()
    if direct and staged:
        raise ChimeraError("use at most one of --direct and --staged")
    if not no_merge:
        _require_started_in_local(project, task)
    _check_no_git_op(root)

    src_candidate = Path(source)
    worker_path = None
    if src_candidate.is_dir():
        src_dir = src_candidate.resolve()
        if not is_git(src_dir):
            raise ChimeraError(f"source directory is not a Git worktree: {src_dir}")
        top = Path(git(src_dir, "rev-parse", "--show-toplevel").strip()).resolve()
        if top != src_dir:
            raise ChimeraError(f"source directory is not a Git worktree root: {src_dir}")
        if _git_common_dir(src_dir) != _git_common_dir(root):
            raise ChimeraError(f"source worktree does not belong to this Git repository: {src_dir}")
        check_clean_git(src_dir, check_ignored=False)
        commit = _git_head(src_dir)
        worker_path = str(src_dir)
    else:
        commit = git(root, "rev-parse", "--verify", f"{source}^{{commit}}").strip()

    existing_run = load_run(root)
    active_run = existing_run if (existing_run is not None and existing_run.get("status") != "landed") else None
    if direct and active_run is not None:
        raise ChimeraError(
            f"active integration run {active_run['run_id']} is open; "
            "run `python3 .chimera/chimera.py land` or `land --abort` before using --direct"
        )
    use_staged = (not direct) and (
        staged
        or active_run is not None
        or _open_task_count(project) >= 2
    )
    if use_staged and commit_merge and not no_merge:
        raise ChimeraError("--commit applies only with --direct or on `python3 .chimera/chimera.py land --commit`")

    # For dry-run (--no-merge), check scope against existing integration HEAD or main HEAD without creating worktrees.
    if no_merge:
        check_root = (
            Path(active_run["integration_path"])
            if (use_staged and active_run and _is_linked_worktree(root, active_run["integration_path"]))
            else root
        )
        changed = _merge_files(check_root, commit)
        if not changed:
            print(f"No file changes to integrate from {source} for {task.id}.")
            return 0
        if not check_scope(task, owns, changed, unchanged="Working tree"):
            return 1
        print(f"SCOPE OK for {task.id}: {len(changed)} file(s) inside owns (dry run; not merged).")
        return 0

    if use_staged:
        run = _ensure_integration_worktree(root)
        int_path = Path(run["integration_path"])
        check_clean_git(int_path, check_ignored=False)
        changed = _merge_files(int_path, commit)
        if not changed:
            # After a hand-resolved conflict in the integration checkout, commit is already an ancestor of HEAD:
            # record the task in the manifest so land can still retire its worktree cleanly.
            anc = subprocess.run(
                ["git", "merge-base", "--is-ancestor", commit, "HEAD"],
                cwd=int_path,
                capture_output=True,
            )
            if anc.returncode == 0 and task.id not in run["tasks"]:
                run["tasks"][task.id] = {
                    "commit": commit,
                    "worktree": worker_path,
                    "files": [],
                    "merged_tip": _git_head(int_path),
                    "retired": False,
                }
                save_run(root, run)
                print(f"Recorded already-merged {task.id} in run {run['run_id']} ({run['integration_branch']}).")
                return 0
            print(f"No file changes to integrate from {source} for {task.id}.")
            return 0
        if not check_scope(task, owns, changed, unchanged="Integration checkout"):
            return 1
        proc = subprocess.run(
            ["git", "-c", "rerere.enabled=false", "merge", "--no-overwrite-ignore", "--no-ff", "--no-edit", commit],
            cwd=int_path,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            if proc.stdout.strip():
                print(proc.stdout.strip())
            if proc.stderr.strip():
                print(proc.stderr.strip(), file=sys.stderr)
            print(
                f"Integrate STOPPED for {task.id} in integration checkout {int_path}. "
                "Your main checkout was not touched. Resolve conflicts in the integration checkout or inspect it before landing.",
                file=sys.stderr,
            )
            return 1
        tip = _git_head(int_path)
        run["tasks"][task.id] = {
            "commit": commit,
            "worktree": worker_path,
            "files": changed,
            "merged_tip": tip,
            "retired": False,
        }
        save_run(root, run)
        shown = ", ".join(changed[:10]) + (f" (+{len(changed) - 10} more)" if len(changed) > 10 else "")
        print(
            f"INTEGRATED {task.id} onto {run['integration_branch']} ({len(changed)} file(s)): {shown}\n"
            f"  Integration checkout: {int_path} (main checkout untouched; run `chimera land` when ready)"
        )
        return 0

    # Direct single-task merge into main checkout (still guarded by --no-overwrite-ignore and rerere=false).
    changed = _merge_files(root, commit)
    if not changed:
        print(f"No file changes to integrate from {source} for {task.id}.")
        return 0
    if not check_scope(task, owns, changed, unchanged="Working tree"):
        return 1
    _check_ignored_overwrite(root, changed, "Your files were preserved.")
    merge_cmd = (
        ["git", "-c", "rerere.enabled=false", "merge", "--no-overwrite-ignore", "--no-ff", "--no-edit", commit]
        if commit_merge
        else ["git", "-c", "rerere.enabled=false", "merge", "--no-overwrite-ignore", "--squash", commit]
    )
    proc = subprocess.run(merge_cmd, cwd=root, capture_output=True, text=True)
    if proc.returncode != 0:
        if proc.stdout.strip():
            print(proc.stdout.strip())
        if proc.stderr.strip():
            print(proc.stderr.strip(), file=sys.stderr)
        print(
            f"Integrate STOPPED for {task.id}: Git merge reported conflicts or would overwrite a local/ignored file. "
            "Your files were preserved; resolve manually and never auto-pick sides.",
            file=sys.stderr,
        )
        return 1
    mode_note = "merged and committed" if commit_merge else "squashed into working tree"
    shown = ", ".join(changed[:10]) + (f" (+{len(changed) - 10} more)" if len(changed) > 10 else "")
    print(f"INTEGRATED {task.id} ({len(changed)} file(s) {mode_note}): {shown}")
    return 0


def abort_run(project):
    """Safely discard a staged integration run without touching main, worker worktrees, or unmerged commits."""
    root = project.root.resolve()
    manifest = run_manifest_path(root)
    if not manifest.is_file():
        print("No active integration run to abort.")
        return 0
    run = None
    try:
        run = load_run(root)
        if run["status"] != "landed":
            _integration_path(root, run)
    except ChimeraError as exc:
        print(f"  {exc}")
        saved = _set_aside(manifest, "run")
        folder = manifest.with_name("worktrees")
        known = {item["path"] for item in retained_worktrees(root)}
        _close_run(root, run or {}, [*(_worker_checkouts(root, run) if run else []), *(
            dict(task="integration", path=str(p), reason="its run record is unreadable or does not match")
            for p in (sorted(folder.iterdir()) if folder.is_dir() else []) if str(p) not in known)])
        print(f"Cleared corrupt integration manifest (.chimera/local/run.json). Original kept at {saved}.")
        return 0
    if run["status"] == "landed":
        raise ChimeraError(f"no active integration run to abort; run {run['run_id']} already landed")
    int_path = Path(run["integration_path"])
    kept = _worker_checkouts(root, run)
    reason = branch = None
    if os.path.lexists(int_path):
        reason = _retire_integration(root, run)
    elif is_git(root):
        _forget_missing(root, run)  # Failure keeps the run, its branch and Git's entry for another attempt.
    if reason:
        kept.append(dict(task="integration", path=str(int_path), reason=reason))
    elif is_git(root):
        branch = _drop_merged_branch(root, run)
    print(f"ABORTED run {run['run_id']}. Main checkout and worker worktrees were left untouched.")
    _close_run(root, run, kept)
    clear_run(root)
    if branch:
        print(f"  Preserved integration branch {branch} (has unmerged commits; run `git branch -D {branch}` to delete it)")
    return 0


def land_run(project, *, commit_merge=False, keep_worktrees=False, abort=False):
    if abort:
        if commit_merge or keep_worktrees:
            raise ChimeraError("--abort cannot be combined with --commit or --keep-worktrees")
        return abort_run(project)
    root = project.root.resolve()
    if not is_git(root):
        raise ChimeraError("land requires a Git repository")
    run = load_run(root)
    if not run or run.get("status") == "landed":
        raise ChimeraError("no active integration run to land")
    _check_no_git_op(root)
    int_path = _reattach_or_verify_integration(root, run)
    check_clean_git(int_path, check_ignored=False)

    cur_branch = _git_branch(root)
    cur_head = _git_head(root)
    if cur_branch != run["branch"]:
        raise ChimeraError(
            f"destination branch changed ({cur_branch} != {run['branch']}); "
            "switch back before landing, or run `python3 .chimera/chimera.py land --abort` to discard the staged run"
        )
    if cur_head != run["base"]:
        raise ChimeraError(
            f"destination HEAD moved ({cur_head[:10]} != {run['base'][:10]}); "
            f"integration checkout preserved at {int_path}. "
            "Run `python3 .chimera/chimera.py land --abort` to discard the staged run and re-integrate onto the new HEAD"
        )

    tip = _integration_tip(root, run)
    raw_diff = git(root, "diff", "--name-only", "--no-renames", "-z", run["base"], tip)
    land_files = sorted(f for f in raw_diff.split("\0") if f)
    if not land_files:
        print(f"No file changes to land from {run['integration_branch']}.")
    else:
        _check_ignored_overwrite(root, land_files, f"Your files and integration checkout ({int_path}) were preserved.")
        merge_cmd = (
            ["git", "-c", "rerere.enabled=false", "merge", "--no-overwrite-ignore", "--ff-only", tip]
            if commit_merge
            else ["git", "-c", "rerere.enabled=false", "merge", "--no-overwrite-ignore", "--squash", tip]
        )
        proc = subprocess.run(merge_cmd, cwd=root, capture_output=True, text=True)
        if proc.returncode != 0:
            if proc.stdout.strip():
                print(proc.stdout.strip())
            if proc.stderr.strip():
                print(proc.stderr.strip(), file=sys.stderr)
            print(
                f"Land STOPPED: destination checkout has conflicting edits or ignored files. "
                f"Your edits and integration checkout ({int_path}) were preserved.",
                file=sys.stderr,
            )
            return 1

    kept = _worker_checkouts(root, run)
    reason = "--keep-worktrees" if keep_worktrees else _retire_integration(root, run, landed=tip)
    if reason:
        kept.append(dict(task="integration", path=str(int_path), reason=reason))
    # A squash is uncommitted and drops the merge history. Its branch stays until HEAD contains it.
    branch = None if reason else _drop_merged_branch(root, run)
    mode_note = "fast-forwarded and committed" if commit_merge else "squashed into working tree"
    print(f"LANDED run {run['run_id']} ({len(land_files)} file(s) {mode_note}; {int(not reason)} worktree(s) retired).")
    _close_run(root, run, kept)
    if branch:
        print(f"  Recovery branch {branch} keeps the unsquashed commits. Delete it with `git branch -D` when no longer needed.")
    if kept:
        run.update(status="landed", landed_head=_git_head(root), preserved=kept)
        save_run(root, run)
    else:
        clear_run(root)
    return 0


def integrate_nongit_atomic(project, task, owns, source_dir, *, no_merge=False):
    root = project.root.resolve()
    if not no_merge:
        _require_started_in_local(project, task)
    src_dir = Path(source_dir).resolve()
    if not src_dir.is_dir():
        raise ChimeraError("outside Git, integrate requires a source directory path (or use check-scope --files ...)")
    if src_dir == root:
        raise ChimeraError("source directory is the project root itself; use check-scope --files ... instead")

    rel_files = []
    for dirpath, dirnames, filenames in os.walk(src_dir, followlinks=False):
        kept_dirs = []
        for d in sorted(dirnames):
            if d in PRUNE_DIRS:
                continue
            full_d = Path(dirpath) / d
            if full_d.is_symlink():
                raise ChimeraError(f"symlinks are not supported: {full_d}")
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            if fname == ".DS_Store":
                continue
            full = Path(dirpath) / fname
            if full.is_symlink():
                raise ChimeraError(f"symlinks are not supported: {full}")
            rel_files.append(full.relative_to(src_dir).as_posix())
    if not rel_files:
        print(f"No files found in {src_dir} for {task.id}.")
        return 0
    if not check_scope(task, owns, rel_files):
        return 1

    # Pre-validate EVERY destination before writing a single file so partial failures cannot corrupt root.
    for rel in rel_files:
        dst = root / rel
        if dst.is_symlink():
            raise ChimeraError(f"destination is a symlink: {rel}")
        if dst.is_dir():
            raise ChimeraError(f"destination is a directory, expected file: {rel}")
        cur = root
        for part in Path(rel).parts[:-1]:
            cur = cur / part
            if cur.is_symlink():
                raise ChimeraError(f"parent path is a symlink: {cur.relative_to(root)}")
            if cur.exists() and not cur.is_dir():
                raise ChimeraError(f"parent path is a file, cannot create directory: {cur.relative_to(root)}")

    if no_merge:
        print(f"SCOPE OK for {task.id}: {len(rel_files)} file(s) inside owns (dry run; not copied).")
        return 0

    backup_dir = Path(tempfile.mkdtemp(prefix="chimera-nongit-backup-"))
    backed_up = []
    created_files = []
    created_dirs = []
    restore_errors = []
    try:
        for rel in rel_files:
            dst = root / rel
            if dst.exists():
                bpath = backup_dir / rel
                bpath.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bpath)
                backed_up.append((dst, bpath))
            else:
                cur = root
                for part in Path(rel).parts[:-1]:
                    cur = cur / part
                    if not cur.exists():
                        cur.mkdir()
                        created_dirs.append(cur)
                created_files.append(dst)
            shutil.copy2(src_dir / rel, dst)
    except OSError as exc:
        # Roll back every written file; preserve backup_dir if any restore fails.
        for f in reversed(created_files):
            try:
                f.unlink(missing_ok=True)
            except OSError as r_exc:
                restore_errors.append(f"unlink {f}: {r_exc}")
        for dst, bpath in reversed(backed_up):
            try:
                shutil.copy2(bpath, dst)
            except OSError as r_exc:
                restore_errors.append(f"restore {dst}: {r_exc}")
        for d in reversed(created_dirs):
            try:
                d.rmdir()
            except OSError:
                pass
        if restore_errors:
            raise ChimeraError(
                f"non-Git integrate failed ({exc}) and rollback had errors ({'; '.join(restore_errors)}); "
                f"backups preserved at {backup_dir}"
            ) from exc
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise ChimeraError(f"non-Git integrate failed and rolled back cleanly: {exc}") from exc
    shutil.rmtree(backup_dir, ignore_errors=True)

    shown = ", ".join(rel_files[:10]) + (f" (+{len(rel_files) - 10} more)" if len(rel_files) > 10 else "")
    print(f"INTEGRATED {task.id} ({len(rel_files)} file(s) copied in non-Git mode): {shown}")
    return 0
