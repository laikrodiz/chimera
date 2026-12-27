"""Prepare local Chimera archives from a reviewed request. See docs/release.md."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from chimera_engine import VERSION, install, local_work as work, planning, review, updates  # noqa: E402
from chimera_engine.records import ChimeraError, Project, digest, git, normalize_own_pattern  # noqa: E402


def require(ok, message):
    if not ok:
        raise ChimeraError(message)


def previous(path, dest):
    """The operator supplies a trusted local release and its checksum list."""
    match = re.fullmatch(r"chimera-(\d+\.\d+\.\d+)\.zip", path.name)
    require(match and path.is_file() and not path.is_symlink(), "provide a trusted previous source ZIP")
    version = match[1]
    require(install.version(version) < install.version(VERSION), "baseline must be older than the candidate")
    sums = (path.parent / "SHA256SUMS").read_text().splitlines()
    hashes = [line.split()[0] for line in sums if len(line.split()) == 2 and line.split()[1] == path.name]
    require(len(hashes) == 1, "missing or ambiguous checksum for baseline")
    tool = updates.unpack({"version": version, "digest": hashes[0]}, path.read_bytes(), dest)
    require(tool.is_file(), "missing baseline installer")
    return tool, version


@contextmanager
def destination(out):
    """Keep staged files private. Publish the entire directory only after validation."""
    require(not os.path.lexists(out), f"output exists: {out}")
    with tempfile.TemporaryDirectory(prefix=".release-", dir=out.parent) as temp:
        stage = Path(temp) / "ready"
        stage.mkdir(mode=0o700)
        yield stage
        require(not os.path.lexists(out), "output appeared during preparation")
        stage.rename(out)


def check_archive(path, files):
    with ZipFile(path) as z:
        require(files and sorted(z.namelist()) == sorted("chimera/" + k for k in files),
                "archive contents differ from the selected inputs")
        for name, value in files.items():
            entry = z.getinfo("chimera/" + name)
            mode = entry.external_attr >> 16
            require(f"{mode:o}:{digest(z.read(entry))}" == value, f"archive mismatch: {name}")


def archive(root, files, dest):
    require(files, "refusing an empty archive")
    with ZipFile(dest, "x") as z:
        for name, measured in sorted(files.items()):
            path = install.target(root, name)
            require(path.is_file() and path.relative_to(root).as_posix() == name,
                    f"invalid archive input: {name}")
            data = path.read_bytes()
            mode = path.stat().st_mode
            require(f"{mode:o}:{digest(data)}" == measured, f"changed archive input: {name}")
            entry = ZipInfo("chimera/" + name)
            entry.external_attr = mode << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED)
    check_archive(dest, files)


def invoke(home, cwd, tool, *args):
    env = dict(PATH=os.environ["PATH"], HOME=str(home), USERPROFILE=str(home), TMPDIR=str(home),
               XDG_CONFIG_HOME=str(home / "config"), CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    run = subprocess.run([sys.executable, "-B", str(tool), *args], cwd=cwd, env=env,
                         capture_output=True, text=True, timeout=60)
    require(not run.returncode, f"{args}: {(run.stderr or run.stdout)[-500:]}")
    return run.stdout.strip()


def skill_archive(source, dest):
    with tempfile.TemporaryDirectory() as td:
        home = Path(td).resolve()
        invoke(home, home, source / "tools/chimera.py", "update", "--install")
        root = home / install.SKILL
        meta = install.metadata(root / install.MANIFEST)
        require(meta["version"] == VERSION and "scripts/tools/chimera.py" in meta["files"],
                "incomplete shared installation")
        for name, expected in meta["files"].items():
            require(digest(install.target(root, name).read_bytes()) == expected, f"install mismatch: {name}")
        files = {k: work._hash_path(root, k) for k in [*meta["files"], install.MANIFEST]}
        archive(root, files, dest)


def inventory(root):
    return {f.relative_to(root): digest(f.read_bytes()) for f in root.rglob("*") if f.is_file()}


def smoke(home, tool, old):
    for name in ("fresh", "upgrade"):
        target = home / name
        target.mkdir()
        def run(*args):
            return invoke(home, target, target / ".chimera/chimera.py", *args)
        invoke(home, target, old if name == "upgrade" else tool, "--root", ".", "init", "--kind", "document")
        if name == "upgrade":
            (target / "PROJECT.md").write_text("Keep the maintainer's guidance.\n")
            before = inventory(target)
            args = ("--root", ".", "init", "--upgrade")
            invoke(home, target, tool, *args, "--dry-run")
            require(before == inventory(target), "preview changed the project")
            invoke(home, target, tool, *args)
            after = inventory(target)
            for path in map(Path, ("PROJECT.md", "chimera.yml", "AGENTS.md", "CLAUDE.md")):
                require(before[path] == after[path], f"upgrade changed {path}")
            invoke(home, target, tool, *args)
            require(inventory(target) == after, "second upgrade changed files")
        require(run("--version") == VERSION and "Doctor: OK" in run("doctor"), f"{name} installation failed")
        (target / "deliverables").mkdir(exist_ok=True)
        (target / "deliverables/sample.md").write_text("# Test\nComplete.\n")
        require(run("finish").startswith("VERIFIED"), f"{name} verification failed")


def completed(root, task):
    project = Project(root)
    data = planning.checked(project, task)
    require(data and data.get("review") and "task_risks" in data, "require an independently reviewed request")
    files = work.working_files(project)
    planning.require_complete(project, data, files, probes={})
    return files


def public_files(files, old, owned):
    """Only distribute public source, never workspaces, task histories or arbitrary drafts."""
    known = {p.as_posix() for p in inventory(old)}
    project = Project(ROOT)
    if project.source.git:
        known.update(git(ROOT, "ls-files", "-z").split("\0"))
    known.update(normalize_own_pattern(p) for p in owned)
    public = {}
    for name, value in files.items():
        if name not in {".chimera/chimera.py", ".gitignore", "AGENTS.md", "CLAUDE.md", "PROJECT.md",
                        "README.md", "chimera.yml", "requirements.txt", "knowledge/.gitkeep", "tasks/.gitkeep"}:
            if not name.startswith((".agents/skills/", ".claude/skills/", "engine/", "docs/", "evals/",
                                    "tests/", "tools/", "integrations/")):
                continue
        public[name] = value
    unknown = sorted(public.keys() - known)
    require(not unknown, "inspect untracked archive inputs: " + ", ".join(unknown))
    require({"tools/chimera.py", "engine/chimera_engine/__init__.py", "evals/release.py",
             "chimera.yml", ".agents/skills/chimera/SKILL.md"} <= public.keys(), "missing source inputs")
    return public


def prepare(baseline, output, files, recheck, *, owned=()):
    with destination(output) as stage, tempfile.TemporaryDirectory() as td:
        home = Path(td).resolve()
        prior, version = previous(baseline, home / "prior")
        source = stage / f"chimera-{VERSION}.zip"
        selected = public_files(files, prior.parents[1], owned)
        archive(ROOT, selected, source)
        tool = updates.unpack({"version": VERSION, "digest": digest(source.read_bytes())},
                              source.read_bytes(), home / "candidate")
        skill = stage / f"chimera-{VERSION}-skill.zip"
        skill_archive(tool.parents[1], skill)
        with ZipFile(skill) as z:
            z.extractall(home / "skill")
        smoke(home, home / "skill/chimera/scripts/tools/chimera.py", prior)
        require(recheck() == files, "request changed during preparation")
        report = stage / "validation.json"
        report.write_text(json.dumps(dict(version=VERSION, previous=version, files=len(selected),
                                          source=digest(selected), fresh=True, upgrade=True), indent=2) + "\n")
        (stage / "SHA256SUMS").write_text("".join(
            f"{digest(p.read_bytes())}  {p.name}\n" for p in (source, skill, report)))


def check_adversarial(tail):
    # unittest returns success even if it discovers nothing or skips cases.
    require(re.search(r"(?m)^Ran [1-9]\d* tests? in [0-9.]+s\s+OK\s*\Z", tail),
            "adversarial tests missing, skipped or incomplete")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(args.out.parent.is_dir(), "output parent must exist")
    require(not args.out.resolve().is_relative_to(ROOT), "choose a new output directory outside the checkout")
    require(not os.path.lexists(args.out), "choose an unused output path")
    project = Project(ROOT)
    plan = planning.checked(project, args.task)
    require(plan and plan.get("review"), "use a reviewed request")
    owned = {path for tid in plan["tasks"] for path in project.task(tid).links("owns")}
    receipt = planning.path(project, min(plan["tasks"])).with_name("request.json")
    if not receipt.exists():
        # A first run reaches result review. A later one may close an approved
        # request. Never repeat the suite just to rediscover a pending review.
        states = {project.task(t).status for t in plan["tasks"]}
        require(states <= {"active", "accepted"}, "start and complete the remaining work before packaging")
        if "active" not in states:
            review.require(project, plan, "result", probes={})
        with tempfile.TemporaryDirectory() as td:
            prior, _ = previous(args.baseline, Path(td))
            public_files(work.working_files(project), prior.parents[1], owned)
        require(work.finish_many(project, list(plan["tasks"])) == 0, "complete verification before packaging")
    files = completed(ROOT, args.task)
    for tid in plan["tasks"]:
        checks = work.load(planning.path(project, tid).with_name("finish.json"))["checks"]
        for name in ("unit-tests", "adversarial-tests"):
            require(checks.get("always/" + name, {}).get("state") == "passing", f"{tid}: missing {name} proof")
        for attempt in checks["always/adversarial-tests"].get("attempts") or [{}]:
            check_adversarial(attempt.get("tail", ""))
    prepare(args.baseline, args.out, files, lambda: completed(ROOT, args.task), owned=owned)
    print(f"Prepared Chimera {VERSION} in {args.out}. No publication or workstation changes.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ChimeraError, BadZipFile, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Release stopped: {exc}")
