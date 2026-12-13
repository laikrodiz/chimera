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
    cmd = ["git", "-c", "core.fsmonitor=false", "status", "--porcelain=v1", "--no-renames", "-z",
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
    ):
        raise ChimeraError(
            f"malformed integration manifest {path}. Inspect it or run `python3 .chimera/chimera.py land --abort`."
        )
    return data


def save_run(root, data):
    path = run_manifest_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def clear_run(root):
    run_manifest_path(root).unlink(missing_ok=True)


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


def _reattach_or_verify_integration(root, existing):
    """Ensure an active run's integration checkout is a genuine linked worktree; re-attach or fail loudly."""
    ipath = Path(existing["integration_path"])
    if _is_linked_worktree(root, ipath):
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
        subprocess.run(["git", "worktree", "prune"], cwd=root, capture_output=True)
        ipath.parent.mkdir(parents=True, exist_ok=True)
        git(root, "worktree", "add", str(ipath), int_branch)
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
    int_dir = (Path(root).resolve() / ".chimera" / "local" / "worktrees" / run_id).resolve()
    int_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        git(root, "worktree", "add", "-b", int_branch, str(int_dir), base)
    except ChimeraError:
        shutil.rmtree(int_dir, ignore_errors=True)
        raise
    data = {
        "run_id": run_id,
        "status": "active",
        "branch": branch,
        "base": base,
        "integration_branch": int_branch,
        "integration_path": str(int_dir),
        "tasks": {},
        "preserved": [],
    }
    save_run(root, data)
    return data


def _try_retire_worktree(keeper_root, wt_path, expected_commit, tip_commit):
    """Safely remove a run-owned linked worktree only if clean, merged, and unmodified."""
    p = Path(wt_path)
    if not p.exists():
        return True, "already removed"
    try:
        resolved = p.resolve(strict=True)
        if resolved == Path(keeper_root).resolve():
            return False, "refused: path is primary checkout"
        if not (resolved / ".git").is_file():
            return False, "refused: not a linked worktree"
        if _git_common_dir(resolved) != _git_common_dir(keeper_root):
            return False, "refused: belongs to a different repository"
        if _git_dir_path(resolved).parent != _git_common_dir(keeper_root) / "worktrees":
            return False, "refused: unexpected worktree admin path"
        if expected_commit and _git_head(resolved) != expected_commit:
            return False, "preserved: worktree HEAD changed after integration"
        if expected_commit:
            anc = subprocess.run(
                ["git", "merge-base", "--is-ancestor", expected_commit, tip_commit],
                cwd=keeper_root,
                capture_output=True,
            )
            if anc.returncode != 0:
                return False, "preserved: commit is not an ancestor of landed revision"
        check_clean_git(resolved, check_ignored=False)
        git(keeper_root, "worktree", "remove", str(resolved))
        return True, "retired"
    except (ChimeraError, OSError) as exc:
        return False, f"preserved: {exc}"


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
        merge_base = git(check_root, "merge-base", "HEAD", commit).strip()
        raw_changed = git(check_root, "diff", "--name-only", "--no-renames", "-z", merge_base, commit)
        changed = sorted(f for f in raw_changed.split("\0") if f)
        if not changed:
            print(f"No file changes to integrate from {source} for {task.id}.")
            return 0
        bad = [f for f in changed if not matches_owns(f, owns)]
        if bad:
            for f in bad:
                print(f"OUT OF SCOPE {f}")
            print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}). Working tree unchanged.")
            return 1
        print(f"SCOPE OK for {task.id}: {len(changed)} file(s) inside owns (dry run; not merged).")
        return 0

    if use_staged:
        run = _ensure_integration_worktree(root)
        int_path = Path(run["integration_path"])
        check_clean_git(int_path, check_ignored=False)
        merge_base = git(int_path, "merge-base", "HEAD", commit).strip()
        raw_changed = git(int_path, "diff", "--name-only", "--no-renames", "-z", merge_base, commit)
        changed = sorted(f for f in raw_changed.split("\0") if f)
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
        bad = [f for f in changed if not matches_owns(f, owns)]
        if bad:
            for f in bad:
                print(f"OUT OF SCOPE {f}")
            print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}). Integration checkout unchanged.")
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
    merge_base = git(root, "merge-base", "HEAD", commit).strip()
    raw_changed = git(root, "diff", "--name-only", "--no-renames", "-z", merge_base, commit)
    changed = sorted(f for f in raw_changed.split("\0") if f)
    if not changed:
        print(f"No file changes to integrate from {source} for {task.id}.")
        return 0
    bad = [f for f in changed if not matches_owns(f, owns)]
    if bad:
        for f in bad:
            print(f"OUT OF SCOPE {f}")
        print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}). Working tree unchanged.")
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
    try:
        run = load_run(root)
    except ChimeraError:
        clear_run(root)
        print("Cleared corrupt integration manifest (.chimera/local/run.json).")
        return 0
    int_path = Path(run["integration_path"])
    preserved_int = None
    preserved_branch = None
    if is_git(root) and _is_linked_worktree(root, int_path):
        try:
            check_clean_git(int_path, check_ignored=False)
            git(root, "worktree", "remove", str(int_path))
            br_del = subprocess.run(["git", "branch", "-d", run["integration_branch"]], cwd=root, capture_output=True)
            if br_del.returncode != 0:
                preserved_branch = run["integration_branch"]
        except ChimeraError as exc:
            preserved_int = str(exc)
    elif is_git(root):
        subprocess.run(["git", "worktree", "prune"], cwd=root, capture_output=True)
        br_del = subprocess.run(["git", "branch", "-d", run["integration_branch"]], cwd=root, capture_output=True)
        if br_del.returncode != 0:
            chk = subprocess.run(["git", "rev-parse", "--verify", f"refs/heads/{run['integration_branch']}"], cwd=root, capture_output=True)
            if chk.returncode == 0:
                preserved_branch = run["integration_branch"]
    clear_run(root)
    print(f"ABORTED run {run['run_id']}. Main checkout and worker worktrees were left untouched.")
    if preserved_int:
        print(f"  Preserved dirty integration checkout {int_path}: {preserved_int}")
    if preserved_branch:
        print(f"  Preserved integration branch {preserved_branch} (has unmerged commits; run `git branch -D {preserved_branch}` to delete it)")
    for tid, info in sorted((run.get("tasks") or {}).items()):
        if info.get("worktree"):
            print(f"  Worker worktree ({tid}): {info['worktree']} (re-integrate when ready)")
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

    tip = _git_head(int_path)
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

    retired_count = 0
    preserved = []
    if not keep_worktrees:
        for tid, info in sorted(run.get("tasks", {}).items()):
            wt = info.get("worktree")
            if wt and not info.get("retired"):
                ok, reason = _try_retire_worktree(root, wt, info.get("commit"), tip)
                if ok:
                    info["retired"] = True
                    retired_count += 1
                else:
                    preserved.append({"task": tid, "path": wt, "reason": reason})
        ok_int, reason_int = _try_retire_worktree(root, int_path, tip, tip)
        if ok_int:
            retired_count += 1
            br_flag = "-d" if commit_merge else "-D"
            subprocess.run(["git", "branch", br_flag, run["integration_branch"]], cwd=root, capture_output=True)
        else:
            preserved.append({"task": "integration", "path": str(int_path), "reason": reason_int})

    if preserved or keep_worktrees:
        run["status"] = "landed"
        run["landed_head"] = _git_head(root)
        run["preserved"] = preserved
        save_run(root, run)
    else:
        clear_run(root)

    mode_note = "fast-forwarded and committed" if commit_merge else "squashed into working tree"
    print(f"LANDED run {run['run_id']} ({len(land_files)} file(s) {mode_note}; {retired_count} worktree(s) retired).")
    for item in preserved:
        print(f"  Preserved worktree ({item['task']}): {item['path']} — {item['reason']}")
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
    bad = [f for f in rel_files if not matches_owns(f, owns)]
    if bad:
        for f in bad:
            print(f"OUT OF SCOPE {f}")
        print(f"Integrate BLOCKED for {task.id}: {len(bad)} file(s) outside owns ({', '.join(owns)}).")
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
