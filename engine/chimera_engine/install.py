"""Install the local workflow. Do not reinterpret a protected policy or import old verdicts."""

import json
from pathlib import Path

from . import VERSION, profiles, selection
from .journal import require
from .records import Project, digest


def source():
    package = Path(__file__).resolve().parent
    if package.parent.name == ".chimera":
        return (
            package.parent / "chimera.py",
            package,
            package.parents[1] / ".agents/skills/chimera",
        )
    scripts = package.parents[1]
    skill = (
        scripts.parent
        if scripts.name == "scripts"
        else scripts / ".agents/skills/chimera"
    )
    return scripts / "tools/chimera.py", package, skill


def init(root, kind, upgrade, host_contract=None):
    root.mkdir(exist_ok=True, parents=True)
    skill = ".agents/skills/chimera"
    state = root / ".chimera"
    managed = state / "precision-manifest.json"
    exists = (root / "chimera.yml").exists()
    require(not exists or upgrade, "existing project. Use init --upgrade")
    if exists:
        proj = Project(root)
        require(
            proj.policy.workflow == "local",
            "preserve protected GitHub mode. Use its existing gate",
        )
        require(
            proj.policy.skills_root == skill,
            "custom skills location needs explicit migration",
        )
        for f in (state / "local/work").glob("*/start.json"):
            end = f.parent / "finish.json"
            require(
                end.is_file()
                and json.loads(end.read_text()).get("result") == "verified",
                "finish or resolve 2.x work before upgrading",
            )
    script, package, refs = source()
    mapping = {".chimera/chimera.py": script}
    mapping.update(
        {".chimera/chimera_engine/" + p.name: p for p in package.glob("*.py")}
    )
    mapping.update(
        {
            skill + "/" + p.relative_to(refs).as_posix(): p
            for p in refs.rglob("*.md")
            if "scripts" not in p.relative_to(refs).parts
        }
    )
    require(skill + "/SKILL.md" in mapping, "missing skill")
    files = {name: path.read_bytes() for name, path in mapping.items()}
    previous = json.loads(managed.read_text()) if managed.is_file() else {}
    prior = previous.get("files", {})
    pin = previous.get("host_contract")
    if host_contract:
        path = Path(host_contract).resolve()
        require(
            path.parent.is_dir()
            and not path.is_relative_to(root)
            and not path.is_dir(),
            "host contract must be outside the project",
        )
        require(
            not pin or pin == str(path),
            "existing host pin cannot be changed by upgrade",
        )
        pin = str(path)
    if (
        previous.get("version") != VERSION or pin != previous.get("host_contract")
    ) and (state / "local/precision.sqlite").exists():
        from .journal import locked

        with locked(root, True) as journal:
            require(
                not journal.job
                or journal.job["status"] in {"VERIFIED", "AUTO_VERIFIED", "CANCELLED"}
                or selection.checked(journal.job),
                "finish existing work and pending reviews before upgrading",
            )
    legacy = json.loads((package / "migration.json").read_text())
    old = legacy["files"]
    files[".chimera/chimera_engine/migration.json"] = (
        package / "migration.json"
    ).read_bytes()
    manifest = {"version": VERSION, "files": {k: digest(v) for k, v in files.items()}}
    if pin:
        manifest["host_contract"] = pin
    for name in set(files) | {
        "AGENTS.md",
        "PROJECT.md",
        "CLAUDE.md",
        ".gitignore",
        "chimera.yml",
        ".chimera/precision-manifest.json",
    }:
        dest = root / name
        require(dest.resolve() == dest, "unsafe install target " + name)
        if name in files and dest.is_file():
            h = digest(dest.read_bytes())
            require(
                h in {digest(files[name]), prior.get(name), old.get(name)},
                "locally modified runtime file " + name,
            )
    if not exists:
        files["chimera.yml"] = profiles.render(kind).encode()
    for name, text in (
        ("PROJECT.md", profiles.project_md(kind, root.name)),
        ("CLAUDE.md", profiles.claude_md()),
    ):
        if not (root / name).exists():
            files[name] = text.encode()
    agents = root / "AGENTS.md"
    content = agents.read_text() if agents.exists() else ""
    for old_block in (legacy["agents"], legacy["agents30"]):
        if old_block.strip() in content:
            content = content.replace(old_block.strip(), profiles.agents_md().strip())
    if profiles.agents_md().strip() not in content:
        content += ("\n\n" if content else "") + profiles.agents_md()
    files["AGENTS.md"] = content.encode()
    ignore = root / ".gitignore"
    original = ignore.read_text() if ignore.exists() else ""
    if ".chimera/local/" not in original.splitlines():
        files[".gitignore"] = (original.rstrip() + "\n.chimera/local/\n").encode()
    files[".chimera/precision-manifest.json"] = json.dumps(manifest, indent=2).encode()
    for name, data in files.items():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_bytes() != data:
            dest.write_bytes(data)
    # Remove only known, unchanged legacy implementation files. Preserve custom work and records.
    for name, key in old.items():
        p = root / name
        if (
            name not in files
            and name.startswith(
                (".chimera/chimera_engine/", ".agents/skills/chimera/references/")
            )
            and p.is_file()
            and p.resolve() == p
            and digest(p.read_bytes()) == key
        ):
            p.unlink()
    return dict(status="INSTALLED", version=VERSION)


def doctor(root):
    project = Project(root)
    require(project.policy.workflow == "local", "protected project")
    require(not project.broken, "broken knowledge records")
    manifest = json.loads((root / ".chimera/precision-manifest.json").read_text())
    for name, key in manifest["files"].items():
        require(
            digest((root / name).read_bytes()) == key, "changed runtime file " + name
        )
    return dict(status="OK", version=VERSION, checks=sorted(project.policy.checks))
