"""Platform adapters: who is asking, and who has approved.

The engine needs only this from a platform:

  name       short label
  trusted    True only when running in a protected environment (e.g. CI on a protected branch)
  author()   authenticated identity that proposed the change (the builder)
  approvals()  authenticated identities that approved this exact revision
  base()     the protected revision to read policy and compare against

Knowledge storage and task coordination are Git itself. Two adapters exist (local, GitHub);
add another by implementing the same five members.
"""
from __future__ import annotations

from typing import Protocol


class Platform(Protocol):
    name: str
    trusted: bool

    def author(self) -> str: ...

    def approvals(self) -> list[str]: ...

    def base(self) -> str: ...


def get_platform(name, root, base=None):
    if name == "local":
        from .local import LocalPlatform
        return LocalPlatform(root, base)
    if name == "github":
        from .github import GitHubPlatform
        return GitHubPlatform(root, base)
    raise ValueError(f"unknown platform {name!r}; use local or github")
