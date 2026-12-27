"""One-use chat previews. The host identifies the human. The engine binds the reply to its operation."""

import secrets
import tempfile
from pathlib import Path

from . import install, local_work
from .records import ChimeraError, digest


def pending_path(root, purpose="migration"):
    key = digest([purpose, str(root)])
    path = install.target(Path.home().resolve(), f".agents/chimera/previews/{key}.json")
    if root in path.parents or path.is_symlink() or (path.exists() and not path.is_file()):
        raise ChimeraError("need a regular preview file outside the project")
    return path


def offer(path, fingerprint, operation):
    ticket = secrets.token_hex(12)
    local_work.save(path, dict(id=ticket, fingerprint=fingerprint, operation=operation))
    return ticket


def take_reply(path, ticket, reply, operation):
    answer = reply.strip().casefold() if isinstance(reply, str) else ""
    if answer not in {"yes", "no"}:
        raise ChimeraError("wait for a clear Yes or No in the same chat")
    if not path.is_file():
        raise ChimeraError("no pending preview. Preview again")
    saved = local_work.load(path)
    if (
        not isinstance(saved, dict)
        or saved.get("id") != ticket
        or saved.get("operation") != operation
        or not isinstance(saved.get("fingerprint"), str)
    ):
        raise ChimeraError("different preview or operation. Review the current preview")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        claimed = path.replace(Path(tmp) / "reply.json")
        if local_work.load(claimed) != saved:
            raise ChimeraError("preview changed. Preview again")
    return saved["fingerprint"] if answer == "yes" else None
