"""One coordinator, detached Git worktrees and serialized, checked file integration."""

import json
import os
import tempfile
import unicodedata
from pathlib import Path

from . import contract, evidence, tasks
from .journal import changes, require, snapshot
from .records import ChimeraError, Project, digest, git


def repository(root):
    require(
        Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve() == root,
        "waves require a Git project root. Use step instead",
    )
    return git(root, "rev-parse", "--verify", "HEAD").strip()


def build(project, job, tree):
    require(
        not any(
            os.environ.get(key)
            for key in (
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_INDEX_FILE",
                "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY",
            )
        ),
        "waves require the project Git environment",
    )
    require(
        job.get("tasks") and job["status"] == "BUILD", "approved task plan required"
    )
    require(tree == job["checkpoint"], "project changed since the last checkpoint")
    contract.guard(project, job, tree)
    return repository(project.root)


def registry(root):
    path = root / ".chimera/local/engineers.git"
    require(path.resolve() == path, "unsafe worktree registry")
    return path


def initialize_registry(root):
    # The host can keep the project's Git metadata read-only. Only borrow objects.
    path = registry(root)
    objects = git(
        root, "rev-parse", "--path-format=absolute", "--git-path", "objects"
    ).rstrip("\n")
    require(
        "\n" not in objects and Path(objects).is_absolute(), "invalid Git object path"
    )
    link = path / "objects/info/alternates"
    if not path.exists():
        fmt = git(root, "rev-parse", "--show-object-format").strip()
        git(root, "init", "--bare", "--template=", "--object-format=" + fmt, str(path))
        link.parent.mkdir(parents=True, exist_ok=True)
        link.write_text(objects + "\n")
    require(
        link.resolve() == link and link.read_text() == objects + "\n",
        "worktree registry belongs to a different object store",
    )


def git_worktree(root, *args):
    return git(registry(root), "-c", "core.hooksPath=/dev/null", "worktree", *args)


def create(project, tree, head, home):
    path = Path(tempfile.mkdtemp(dir=home, prefix="engineer-"))
    try:
        git_worktree(project.root, "add", "--detach", "--no-checkout", str(path), head)
        git(path, "read-tree", head)
        evidence.copy_inputs(project.root, tree, path)
        require(
            snapshot(Project(path)) == tree, "cannot reproduce the checkpoint. Use step"
        )
        return str(path)
    except Exception:
        if (path / ".git").is_file():
            git_worktree(project.root, "remove", "--force", str(path))
        elif not any(path.iterdir()):
            path.rmdir()
        raise


def check_paths(job, names):
    # Independent worktrees may run on case-insensitive, normalizing filesystems.
    owners = {}
    for task in job["tasks"]:
        if task["id"] in names:
            for path in task["owns"]:
                key = Path(unicodedata.normalize("NFC", path.casefold()))
                require(key not in owners, f"overlapping worker scope: {path}")
                owners[key] = task["id"]
    for key in owners:
        require(
            not any(p in owners for p in key.parents), f"nested worker scope: {key}"
        )


def launch(project, j, job, tree, names):
    head = build(project, job, tree)
    require(
        job.get("parallelism", "off") != "off" and project.policy.parallelism != "off",
        "parallelism is off",
    )
    ready = tasks.available(job)
    names = names or ready
    require(
        names and len(set(names)) == len(names) and set(names) <= set(ready),
        "select distinct ready tasks",
    )
    check_paths(job, set(names) | set(job.get("workers", {})))
    require(
        all(w["head"] == head for w in job.get("workers", {}).values()),
        "project HEAD changed",
    )
    home = project.root / ".chimera/local/worktrees"
    require(home.resolve() == home, "unsafe worktree directory")
    home.mkdir(exist_ok=True)
    require(not git(project.root, "ls-files", "-u"), "resolve index conflicts first")
    initialize_registry(project.root)
    workers = job.setdefault("workers", {})
    issued = {}
    try:
        for t in job["tasks"]:
            name = t["id"]
            if name in names:
                path = create(project, tree, head, home)
                instructions = (
                    "Use the configured project check. Do not edit the project policy."
                    if t["check"] in project.policy.checks
                    else "Write executable top-level Python assertions in the check file. Run with PYTHONPATH=. python3 -B from this root. No early exit or unittest.main()."
                )
                issued[name] = dict(
                    t, title="Engineer " + name, root=path, instructions=instructions
                )
                workers[name] = dict(
                    root=path, head=head, base=j.seq, revision=job["revision"]
                )
        require(snapshot(project) == tree, "project changed during setup")
        j.save("wave", job)
    except Exception:
        for item in issued.values():
            git_worktree(project.root, "remove", "--force", item["root"])
        raise
    return dict(
        status="BUILD",
        workers=issued,
        ready=tasks.available(job),
        next="Launch one implementation worker with write access per root concurrently. Use the assigned title. Do not select support or review roles. Pass each assignment including instructions. Edit only owns. No staging, commits or workflow commands there. Run integrate ID here as each finishes.",
    )


def release(j, job, name):
    item = job.get("workers", {}).pop(name, None)
    require(item, "no such assignment")
    j.save("release/" + name, job)
    return dict(tasks.progress(job), preserved=item["root"])


def validate_worker(root, item):
    path = Path(item["root"])
    require(
        path.parent == root / ".chimera/local/worktrees"
        and path.resolve() == path
        and (path / ".git").is_file()
        and not (path / ".git").is_symlink(),
        "invalid worktree path",
    )
    require(
        repository(path) == item["head"]
        and git(path, "rev-parse", "--abbrev-ref", "HEAD").strip() == "HEAD"
        and str(registry(root)) + "\n"
        == git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
        and not git(path, "diff", "--cached", "--name-only"),
        "unexpected worktree, commit or staged changes",
    )
    return path


def read_file(root, name, tree):
    p = root / name
    require(p.resolve() == p, "unsafe integration path")
    if name not in tree:
        require(not p.exists(), "unexpected file at " + name)
        return None
    data = p.read_bytes()
    require(
        [digest(data), p.stat().st_mode & 0o777] == tree[name], "file changed: " + name
    )
    return data


def write_file(path, data, mode):
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            os.chmod(tmp.name, mode)
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def apply(project, j, job, task, tree, candidate, staged, delta, report):
    # Only replace measured, owned paths. Leave staging, branches and other files alone.
    root = project.root
    before = {n: read_file(root, n, tree) for n in delta}
    require(snapshot(project) == tree, "project moved during measurement")
    written = []
    try:
        for n in delta:
            data = read_file(staged, n, candidate)
            read_file(root, n, tree)
            write_file(root / n, data, candidate[n][1] if data is not None else None)
            written.append(n)
        require(snapshot(project) == candidate, "integrated snapshot differs")
        del job["workers"][task["id"]]
        result = tasks.record(j, job, candidate, task["id"], delta, report)
        j.db.commit()
        return result
    except Exception:
        for n in reversed(written):
            read_file(root, n, candidate)
            write_file(
                root / n, before[n], tree[n][1] if before[n] is not None else None
            )
        raise


def retire(root, item, expected):
    # Preserve unmeasured files, including ignored outputs, and late edits.
    path = validate_worker(root, item)
    require(snapshot(Project(path)) == expected, "late changes")
    for p in path.rglob("*"):
        require(
            not p.is_symlink()
            and (
                p.is_dir()
                or p == path / ".git"
                or p.relative_to(path).as_posix() in expected
            ),
            "extra worktree data",
        )
    git_worktree(root, "remove", "--force", str(path))


def integrate(project, j, job, tree, name):
    head = build(project, job, tree)
    item = job.get("workers", {}).get(name)
    require(
        item and item["revision"] == job["revision"] and item["head"] == head,
        "missing or stale assignment",
    )
    task = next(t for t in job["tasks"] if t["id"] == name)
    require(set(task["after"]) <= job["steps"].keys(), "missing prerequisites")
    path = validate_worker(project.root, item)
    base = json.loads(
        j.db.execute("SELECT data FROM events WHERE seq=?", (item["base"],)).fetchone()[
            0
        ]
    )["checkpoint"]
    worker = snapshot(Project(path))
    delta = changes(base, worker)
    require(delta or name in job["replay"], "no worktree changes")
    require(set(delta) <= set(task["owns"]), "changes outside worker ownership")
    require(all(base.get(n) == tree.get(n) for n in task["owns"]), "stale task inputs")
    candidate = dict(tree)
    for n in delta:
        if n in worker:
            candidate[n] = worker[n]
        else:
            candidate.pop(n)
    contract.guard(project, job, candidate)
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp).resolve()
        evidence.copy_inputs(
            project.root, {n: v for n, v in tree.items() if n not in delta}, staged
        )
        evidence.copy_inputs(path, {n: worker[n] for n in delta if n in worker}, staged)
        combined = Project(staged)
        require(
            not combined.broken and snapshot(combined) == candidate,
            "invalid combined inputs",
        )
        result = tasks.test_step(combined, job, candidate, name)
        if result["state"] != "passing":
            return tasks.record(j, job, candidate, name, delta, result)
        require(snapshot(Project(path)) == worker, "worker changed during measurement")
        out = apply(project, j, job, task, tree, candidate, staged, delta, result)
    try:
        retire(project.root, item, worker)
    except (OSError, ValueError, ChimeraError) as exc:
        out.update(preserved=str(path), cleanup=str(exc))
    return out
