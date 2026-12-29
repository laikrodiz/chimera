"""Workstation release policy. Read-only project commands never poll or migrate."""
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile, BadZipFile

from . import VERSION, install
from .local_work import save
from .records import ChimeraError, digest
from .install import version

REPO = "laikrodiz/chimera"
MODES = ("pinned", "notify", "auto")
SHARED = ".agents/skills/chimera"
MANUAL = ("chimera-migrate", "chimera-clean")  # Only a person may start these.
SHORTCUTS = ("chimera-advise", "chimera-preview", "chimera-make", "chimera-check", "chimera-measure")
NOTE = 'If the current project does not have `.chimera/chimera.py` yet see references/cli.md#start-a-project. For upgrades see #maintenance.'


def settings():
    return Path.home() / ".agents/chimera/updates.json"


def state():
    data = json.loads(settings().read_bytes()) if settings().exists() else {"mode": "notify"}
    if not isinstance(data, dict) or data.get("mode") not in MODES:
        raise ChimeraError("invalid workstation policy. Set update --mode explicitly")
    return data


def configure(mode):
    save(settings(), {"mode": mode})


def fetch(url, limit, timeout):
    from urllib.request import urlopen
    with urlopen(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ChimeraError("oversized update response")
    return data


def release(data):
    tag = data.get("tag_name", "")
    if data.get("draft") is not False or data.get("prerelease") is not False or not tag.startswith("v"):
        raise ChimeraError("not a stable release")
    ver = tag[1:]
    version(ver)
    name = f"chimera-{ver}.zip"
    assets = [a for a in data["assets"] if a.get("name") == name]
    if len(assets) != 1 or not re.fullmatch("sha256:[0-9a-f]{64}", assets[0].get("digest") or ""):
        raise ChimeraError("missing release archive or digest")
    return {"version": ver, "digest": assets[0]["digest"][7:]}


def latest():
    raw = fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 512 * 1024, 2)
    return release(json.loads(raw))


def refresh(now=None):
    data = state()
    now = time.time() if now is None else now
    if data["mode"] == "pinned":
        return data
    if not 0 <= now - data.get("checked", -86400) < 86400:
        data["checked"] = now
        try:
            data.update(latest(), offline=False)
        except (OSError, ValueError, ChimeraError, KeyError, TypeError, AttributeError):
            data["offline"] = True
        save(settings(), data)
    return data


def unpack(info, raw, dest):
    if digest(raw) != info["digest"]:
        raise ChimeraError("release digest mismatch")
    with ZipFile(io.BytesIO(raw)) as z:
        if sum(f.file_size for f in z.infolist()) > 32 * 1024 * 1024:
            raise ChimeraError("oversized update package")
        names = set()
        for f in z.infolist():
            name = f.filename
            if (not name.startswith("chimera/") or "\\" in name or ".." in Path(name).parts
                    or name in names or (f.external_attr >> 16) & 0o170000 == 0o120000):
                raise ChimeraError("invalid release member")
            names.add(name)
        z.extractall(dest)
    package = dest / "chimera"
    entry = package / "engine/chimera_engine/__init__.py"
    if f'VERSION = "{info["version"]}"' not in entry.read_text().splitlines():
        raise ChimeraError("release version mismatch")
    return package / "tools/chimera.py"


def shared():
    return Path.home().resolve() / SHARED


def _kept(dest):
    """A shortcut is optional. Leave a link or anything Chimera did not install."""
    if dest.is_symlink():
        return True
    if not dest.exists() or (dest / install.MANIFEST).is_file() or (dest / install.PENDING).is_file():
        return False
    # A killed or recovered installation can leave its private folder behind.
    return not dest.is_dir() or any(
        (p.is_symlink() or not p.is_dir()) and p.relative_to(dest).parts[:2] != (".chimera", "local")
        for p in dest.rglob("*"))


def install_shared():
    """Preflight every shared skill. Helpers and shortcuts stay outside project bundles."""
    package = Path(__file__).resolve().parents[2]
    root = shared()
    if (not (package / SHARED / "SKILL.md").is_file() or root.is_symlink()
            or (package / "engine/chimera_engine").resolve() != Path(__file__).resolve().parent):
        raise ChimeraError("install from the extracted release into a regular shared directory")
    files = install.tree(package / SHARED, "")
    files = {k.lstrip("/"): v for k, v in files.items()}
    files["SKILL.md"] = files["SKILL.md"].replace(b"# Chimera\n", f"# Chimera\n{NOTE}\n".encode(), 1)
    for folder in ("tools", "engine", "integrations"):
        files.update(install.tree(package / folder, "scripts/" + folder))
    files["scripts/requirements.txt"] = (package / "requirements.txt").read_bytes()
    fresh = not (root / install.MANIFEST).exists() and not (root / "SKILL.md").exists()
    packages = [(root, files)]
    kept = []

    def add(dest, bodies):
        if dest.name in SHORTCUTS and _kept(dest):
            kept.append(dest)
        else:
            packages.append((dest, bodies))

    # The main skill goes first, so its tool can recover an interrupted companion.
    for name in (*MANUAL, *SHORTCUTS):
        companion = (package / SHARED).with_name(name)
        if not companion.is_dir():
            continue
        add(root.with_name(name), {k.lstrip("/"): v for k, v in install.tree(companion, "").items()})
        # Claude needs a provider-native manual-only entry. Never change provider settings.
        bridge = package / ".claude/skills" / name / "SKILL.md"
        claude = Path.home().resolve() / ".claude/skills"
        if bridge.is_file() and claude.is_dir() and claude.resolve() != root.parent:
            add(claude / name, {"SKILL.md": bridge.read_bytes()})
    # A partial replacement can disagree with both manifests until recovered.
    if any((dest / install.PENDING).exists() for dest, _ in packages):
        raise ChimeraError("interrupted shared installation. Run update --recover")
    changes = [(dest, _shared_delta(dest, bodies)) for dest, bodies in packages]
    for dest, delta in changes:
        if delta:
            def verify(dest=dest, delta=delta):
                if any(install.contents(dest / k) != v for k, v in delta.items()):
                    raise ChimeraError("shared installation did not verify")
            install.replace(dest, delta, verify)
            # Only the main skill establishes a new installation. A retry
            # after an interrupted companion already sees the main manifest.
            if dest == root and fresh and not settings().exists():
                configure("auto")
    print(f"Shared Chimera {VERSION} · {sum(len(delta) for _, delta in changes)} files changed")
    for dest in kept:
        print(f"Kept existing {dest}. Rename it to install the Chimera shortcut there.")


def _shared_delta(root, files):
    marker = install.target(root, install.MANIFEST)
    known = install.metadata(marker)["files"] if marker.exists() else {}
    legacy = json.loads(Path(__file__).with_name("legacy.json").read_bytes())
    changes = {}
    files[install.MANIFEST] = json.dumps(install.manifest(files), sort_keys=True, indent=2).encode()
    for name, body in files.items():
        prev = install.contents(install.target(root, name))
        if prev == body:
            continue
        if prev is not None and name != install.MANIFEST:
            key = name[8:] if name.startswith("scripts/") else SHARED + "/" + name
            stock = prev.replace((NOTE + "\n").encode(), b"", 1) if name == "SKILL.md" else prev
            if digest(prev) != known.get(name) and (root != shared() or digest(stock) not in legacy.get(key, [])):
                raise ChimeraError(f"modified shared file: {name}")
        changes[name] = body
    if marker.exists() and version(install.metadata(marker)["version"]) > version(VERSION):
        raise ChimeraError("refusing shared downgrade")
    return changes


def invoke(tool, root, *args):
    result = subprocess.run([sys.executable, "-B", str(tool), "--root", str(root), *args],
                            text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise ChimeraError((result.stderr or result.stdout).strip()[-500:])
    return result.stdout.strip()


def check(root, *, automatic=False, apply=False):
    from .policy import Policy
    from .records import load_yaml
    config = root / "chimera.yml"
    policy = Policy(load_yaml(config.read_text(encoding="utf-8"), str(config))) if config.exists() else None
    local = install.installed(root)
    if (policy and policy.updates == "pinned") or state()["mode"] == "pinned":
        return "Updates pinned"
    data = refresh()
    workstation = shared() / "scripts/tools/chimera.py"
    source = Path(__file__).resolve().parents[2] / "tools/chimera.py"
    # An installed package can maintain a project even without network access.
    available = VERSION if source.is_file() and Path(__file__).resolve().parent.parent.name == "engine" else local
    if workstation.is_file() and (shared() / install.MANIFEST).exists():
        shared_version = install.metadata(shared() / install.MANIFEST)["version"]
        if not available or version(shared_version) > version(available):
            available, source = shared_version, workstation
    latest_version = data.get("version")
    remote = latest_version and version(latest_version) > version(available or VERSION)
    candidate = latest_version if remote else available
    summary = f"Project {local or 'none'} · package {available or VERSION} · latest {latest_version or 'unknown'}"
    if data.get("offline"):
        summary += " · offline"
    if not candidate or (not remote and (not local or version(candidate) <= version(local))):
        return "" if automatic else summary
    if not apply and (not automatic or data["mode"] != "auto"):
        if automatic:
            if data.get("notified") == candidate:
                return ""
            save(settings(), dict(data, notified=candidate))
        return summary + " · update available"
    if not local and not workstation.is_file():
        return summary + " · no managed installation. Use update --install from the release"
    if version(candidate)[0] != version(local or VERSION)[0]:
        return summary + " · review the major upgrade guide"
    if policy and (policy.workflow != "local" or install.busy(root)):
        return summary + " · postponed for protected workflow or pending work"
    with tempfile.TemporaryDirectory() as tmp:
        if remote:
            if data.get("offline"):
                return summary + " · update deferred"
            url = f"https://github.com/{REPO}/releases/download/v{candidate}/chimera-{candidate}.zip"
            source = unpack(data, fetch(url, 16 * 1024 * 1024, 12), Path(tmp))
        if local:
            invoke(source, root, "init", "--upgrade", "--dry-run")
        if remote and workstation.is_file():
            invoke(source, root, "update", "--install")
        summary = f"Updated to {candidate}. Reload the skill before continuing."
        if local:
            output = invoke(source, root, "init", "--upgrade")
            findings = [line for line in output.splitlines() if line.startswith("Documentation migration:")]
            if findings:
                summary += " Run doctor to review documentation.\n" + "\n".join(findings[:3])
        return summary


def before_work(root):
    """No refresh on status, reviews, verification, worker copies or read-only commands."""
    if os.environ.get("CHIMERA_OFFLINE") == "1" or ".chimera" in root.parts:
        return
    if not (root / "chimera.yml").is_file() or not (root / install.INIT).is_file():
        return
    if not settings().exists() and not (shared() / install.MANIFEST).is_file():
        return
    try:
        note = check(root, automatic=True)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile, subprocess.SubprocessError, ChimeraError) as exc:
        if (root / install.PENDING).exists():
            raise ChimeraError("interrupted upgrade. Use init --recover") from exc
        note = f"Update deferred: {exc}"
    if note:
        if note != "Updates pinned":
            print(note, file=sys.stderr)
        return note.startswith("Updated to ")


def run(root, args):
    if args.mode:
        configure(args.mode)
        print("Update policy: " + args.mode)
    elif args.install:
        install_shared()
    elif args.recover:
        roots = [shared()]
        for name in (*MANUAL, *SHORTCUTS):
            roots.extend([shared().with_name(name), Path.home().resolve()/".claude/skills"/name])
        # A linked folder is the same installation. Recover it once, at its real path.
        pending = [dest for dest in roots if dest.resolve() == dest and (dest / install.PENDING).is_file()]
        if not pending:
            raise ChimeraError("no interrupted upgrade to recover")
        for dest in pending:
            install.recover(dest)
        print("Shared installation restored. Run update --install from the release to finish.")
    elif args.check or args.apply:
        try:
            print(check(root, apply=args.apply))
        except (BadZipFile, subprocess.SubprocessError, KeyError, TypeError) as exc:
            raise ChimeraError(f"update failed: {exc}") from exc
    else:
        print(f"Chimera {VERSION} · workstation {state()['mode']} · project {install.installed(root) or 'none'}")
    return 0
