"""Test scaffolding: a throwaway Git repository built from the bundled example."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

# Test projects must never trigger a workstation release or a network lookup.
os.environ["CHIMERA_OFFLINE"] = "1"
PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE / "engine"))

from chimera_engine.cli import set_field  # noqa: E402
from chimera_engine.gate import run_gate  # noqa: E402

EXAMPLES = PACKAGE / "tests" / "fixtures"
EXAMPLE = EXAMPLES / "content-pipeline"


class FakePlatform:
    """Stands in for protected CI with authenticated identities."""
    name = "fake-ci"

    def __init__(self, author, approvals=(), trusted=True):
        self._author, self._approvals, self.trusted = author, list(approvals), trusted

    def author(self):
        return self._author

    def approvals(self):
        return list(self._approvals)

    def base(self):
        return "main"


class Repo:
    def __init__(self, example="content-pipeline", task="T-VALIDATOR"):
        self.default_task = task
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        shutil.copytree(EXAMPLES / example, self.root, ignore=shutil.ignore_patterns("__pycache__", ".chimera"))
        self.policy(lambda p: p.update(skills_root=str(PACKAGE / ".agents" / "skills" / "chimera")))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.commit("base")

    def close(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def path(self, rel):
        return self.root / rel

    def read(self, rel):
        return self.path(rel).read_text(encoding="utf-8")

    def write(self, rel, text):
        self.path(rel).parent.mkdir(parents=True, exist_ok=True)
        self.path(rel).write_text(text, encoding="utf-8")

    def edit(self, rel, old, new):
        text = self.read(rel)
        assert old in text, f"{old!r} not in {rel}"
        self.write(rel, text.replace(old, new, 1))

    def set(self, rel, key, value):
        set_field(self.path(rel), key, value)

    def task(self, key, value, task=None):
        self.set(f"tasks/{task or self.default_task}.md", key, value)

    def policy(self, change):
        data = yaml.safe_load(self.read("chimera.yml"))
        change(data)
        self.write("chimera.yml", yaml.safe_dump(data, sort_keys=False))

    def commit(self, message="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def branch(self, name="change"):
        self.git("checkout", "-q", "-b", name)

    def merge(self):
        """Land the current branch on main (as an approved PR would) and keep working from it."""
        self.commit("pr")
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--ff-only", branch)
        self.git("checkout", "-q", branch)

    def gate(self, author="builder-bot", approvals=(), run_checks=True, today=None, trusted=True):
        self.commit("candidate")
        return run_gate(self.root, FakePlatform(author, approvals, trusted), "main", today, run_checks)

    def claim(self, who="builder-bot"):
        """Merge a claim of the default task, as the first PR of the normal workflow."""
        self.task("status", "active")
        self.task("claimed_by", who)
        self.merge()


def blocked_with(result, fragment):
    return any(fragment in b for b in result.blocked)


def run_cli(*args, cwd=None, env=None):
    return subprocess.run([sys.executable, str(PACKAGE / "tools" / "chimera.py"), *args], cwd=cwd,
                          capture_output=True, text=True, env={**os.environ, **(env or {})})


def legacy_policy(root):
    """Exercise existing projects whose 1.4 policy predates request planning."""
    path = Path(root) / "chimera.yml"
    path.write_text(path.read_text().replace("planning: required\n", ""))
