"""Local adapter: for previews on a developer machine. Never authoritative.

Identity comes from CHIMERA_PRINCIPAL (or git user.name). Approvals can be *simulated* with
CHIMERA_SIMULATED_APPROVALS=alice,verifier-bot to preview what the real gate will require.
"""
from __future__ import annotations

import os
import subprocess


class LocalPlatform:
    name = "local"
    trusted = False

    def __init__(self, root, base=None):
        self.root = root
        self._base = base

    def author(self):
        who = os.environ.get("CHIMERA_PRINCIPAL")
        if who:
            return who
        proc = subprocess.run(["git", "config", "user.name"], cwd=self.root, capture_output=True, text=True)
        return proc.stdout.strip() or "unknown"

    def approvals(self):
        raw = os.environ.get("CHIMERA_SIMULATED_APPROVALS", "")
        return [a.strip() for a in raw.split(",") if a.strip()]

    def base(self):
        return self._base or "main"
