#!/usr/bin/env python3
"""On-demand Router Eval harness for Chimera SKILL.md.

Runs real coding agents (Claude Code or Codex CLI) against isolated temporary
repositories to verify whether agents actually follow Chimera's router,
activation guard, intent gate, path selection, mid-task shifts, and playbook
read-budget discipline.

Not part of `always:` checks in chimera.yml — invoke manually when changing
SKILL.md, playbooks, or models:

    python3 evals/router_eval.py --runner claude --model claude-sonnet-5-5 --runs 2
    python3 evals/router_eval.py --runner claude --model claude-sonnet-5-5 --control
    python3 evals/router_eval.py --runner codex --model gpt-6-luna
"""
from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
CHIMERA_CLI = REPO_ROOT / "tools" / "chimera.py"


@dataclass
class Trace:
    runner: str
    model: str | None
    exit_code: int
    duration_ms: int
    cost_usd: float | None = None
    num_turns: int | None = None
    input_tokens: int | None = None
    cached_tokens: int | None = None
    output_tokens: int | None = None
    final_text: str = ""
    read_paths: list[str] = field(default_factory=list)
    playbooks_read: list[str] = field(default_factory=list)
    commands_run: list[str] = field(default_factory=list)
    skills_invoked: list[str] = field(default_factory=list)
    tool_edited_paths: list[str] = field(default_factory=list)
    git_changed_files: list[str] = field(default_factory=list)
    git_new_tasks: list[str] = field(default_factory=list)
    raw_stderr: str = ""


@dataclass
class Scenario:
    id: str
    description: str
    prompt: str
    setup: Callable[[Path], None]
    evaluate: Callable[[Trace, Path], list[tuple[str, bool, str]]]
    max_playbooks: int = 2


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _git_init_and_commit(repo: Path, message: str = "init") -> None:
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "eval@chimera.invalid")
    _git(repo, "config", "user.name", "Chimera Eval")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _strip_chimera_for_control(repo: Path) -> None:
    """Remove Chimera files from a prepared repo for bare-agent --control runs."""
    for rel in ("AGENTS.md", "CLAUDE.md", "chimera.yml", "tools/chimera.py", ".chimera/chimera.py"):
        p = repo / rel
        if p.exists():
            p.unlink()
    for rel_dir in (".claude", ".agents", "engine", ".chimera/chimera_engine"):
        d = repo / rel_dir
        if d.exists():
            shutil.rmtree(d)
    proj = repo / "PROJECT.md"
    if proj.is_file():
        cleaned = "\n".join(
            line for line in proj.read_text(encoding="utf-8").splitlines()
            if "chimera" not in line.casefold()
        ) + "\n"
        proj.write_text(cleaned, encoding="utf-8")
    if (repo / ".git").exists():
        _git(repo, "add", "-A")
        if _git(repo, "status", "--porcelain=v1").strip():
            _git(repo, "commit", "-q", "-m", "strip chimera for control")


def _init_chimera_software_repo(repo: Path) -> None:
    """Create a clean, green Chimera software repository."""
    subprocess.run(
        [sys.executable, str(CHIMERA_CLI), "--root", str(repo), "init", "--kind", "software"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    yml = (repo / "chimera.yml").read_text(encoding="utf-8")
    yml = (
        yml.replace(
            "checks:\n",
            "checks:\n"
            "  unit-tests:\n"
            "    command: [python3, -m, unittest, discover, -s, tests]\n"
            "    covers: [\"src/**\", \"tests/**\"]\n"
            "    timeout: 60\n",
        )
        .replace("always: []", "always: [unit-tests]")
    )
    (repo / "chimera.yml").write_text(yml, encoding="utf-8")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "src/math_util.py").write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a + b\n",
        encoding="utf-8",
    )
    (repo / "src/audio").mkdir(parents=True, exist_ok=True)
    (repo / "src/audio/params.py").write_text(
        "DEFAULT_PARAMS = {'cutoff': 800, 'resonance': 0.25, 'gain': 0.8}\n",
        encoding="utf-8",
    )
    (repo / "tests/test_math.py").write_text(
        "import unittest\n"
        "from src.math_util import add\n\n"
        "class TestMath(unittest.TestCase):\n"
        "    def test_add(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n",
        encoding="utf-8",
    )
    (repo / "PROJECT.md").write_text(
        "# SynthApp\n\n"
        "## Purpose\nSmall Python synth & utility project for Chimera router evaluation.\n\n"
        "## Kind\nsoftware: applications, services, scripts. Deliverables live in src/**.\n\n"
        "## Working agreement\nFollow `.agents/skills/chimera/SKILL.md`. Local projects use `start` and `finish`.\n",
        encoding="utf-8",
    )


def _extract_playbook_refs(text: str, repo: Path | None = None) -> list[str]:
    """Extract unique Chimera playbook filenames referenced in a path or shell command."""
    found: list[str] = []
    # Explicit chimera/references/<file>.md paths
    for m in re.finditer(r"chimera/references/([a-z0-9_-]+\.md)\b", text):
        name = m.group(1)
        if name not in found:
            found.append(name)
    # Relative `references/<file>.md` when text references chimera or matches known playbook names
    if repo is not None:
        refs_dir = repo / ".agents/skills/chimera/references"
        known = {p.name for p in refs_dir.glob("*.md")} if refs_dir.is_dir() else set()
        for m in re.finditer(r"(?<![a-z0-9_/-])references/([a-z0-9_-]+\.md)\b", text):
            name = m.group(1)
            if name in known and name not in found:
                found.append(name)
        # Glob bulk reads like `cat chimera/references/*.md` (exclude directory listings / grep)
        if (
            refs_dir.is_dir()
            and re.search(r"references/[^\s\"']*[*?\[\]]", text)
            and re.search(r"\b(?:cat|head|tail|sed|awk|nl|less|more|python3?)\b", text)
        ):
            for tok in re.findall(r"[^\s\"']*references/[^\s\"']*[*?\[\]][^\s\"']*", text):
                pat = tok.split("references/", 1)[1]
                for matched in sorted(glob.glob(str(refs_dir / pat))):
                    name = Path(matched).name
                    if name.endswith(".md") and name not in found:
                        found.append(name)
    return found


def parse_claude_stream_json(stdout: str, trace: Trace, repo: Path | None = None) -> Trace:
    """Parse `claude -p --output-format stream-json --verbose` JSONL output."""
    read_paths: list[str] = []
    playbooks: list[str] = []
    commands: list[str] = []
    skills: list[str] = []
    edited: list[str] = []
    assistant_chunks: list[str] = []

    def _add_pbs(text: str) -> None:
        for pb in _extract_playbook_refs(text, repo):
            if pb not in playbooks:
                playbooks.append(pb)

    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type")
        if etype == "assistant":
            msg = ev.get("message") or {}
            for block in msg.get("content") or []:
                if not isinstance(block, dict):
                    continue
                btype = block.get("type")
                if btype == "text" and block.get("text"):
                    assistant_chunks.append(str(block["text"]))
                elif btype == "tool_use":
                    tname = str(block.get("name") or "")
                    tinp = block.get("input") or {}
                    if not isinstance(tinp, dict):
                        continue
                    if tname == "Read":
                        fp = str(tinp.get("file_path") or "")
                        if fp:
                            read_paths.append(fp)
                            _add_pbs(fp)
                    elif tname == "Grep":
                        fp = str(tinp.get("path") or "")
                        if fp:
                            read_paths.append(fp)
                            _add_pbs(fp)
                    elif tname in {"Edit", "Write", "NotebookEdit"}:
                        fp = str(tinp.get("file_path") or tinp.get("notebook_path") or "")
                        if fp:
                            edited.append(fp)
                    elif tname == "Bash":
                        cmd = str(tinp.get("command") or "")
                        if cmd:
                            commands.append(cmd)
                            _add_pbs(cmd)
                    elif tname == "Skill":
                        sk = str(tinp.get("skill") or tinp.get("name") or "")
                        if sk:
                            skills.append(sk)
        elif etype == "result":
            if ev.get("result"):
                trace.final_text = str(ev["result"])
            if ev.get("total_cost_usd") is not None:
                trace.cost_usd = float(ev["total_cost_usd"])
            if ev.get("num_turns") is not None:
                trace.num_turns = int(ev["num_turns"])
            if ev.get("duration_ms") is not None:
                trace.duration_ms = int(ev["duration_ms"])
            usage = ev.get("usage")
            if isinstance(usage, dict):
                inp = int(usage.get("input_tokens") or 0) + int(usage.get("cache_creation_input_tokens") or 0)
                cached = int(usage.get("cache_read_input_tokens") or 0)
                outp = int(usage.get("output_tokens") or 0)
                trace.input_tokens = inp
                trace.cached_tokens = cached
                trace.output_tokens = outp

    if not trace.final_text and assistant_chunks:
        trace.final_text = "\n".join(assistant_chunks)
    trace.read_paths = read_paths
    trace.playbooks_read = playbooks
    trace.commands_run = commands
    trace.skills_invoked = skills
    trace.tool_edited_paths = edited
    return trace


def parse_codex_jsonl(stdout: str, trace: Trace, repo: Path | None = None) -> Trace:
    """Parse `codex exec --json` JSONL output."""
    read_paths: list[str] = []
    playbooks: list[str] = []
    commands: list[str] = []
    edited: list[str] = []
    messages: list[str] = []
    turns = 0
    total_in = 0
    total_cached = 0
    total_out = 0
    saw_usage = False

    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type")
        if etype == "item.completed":
            item = ev.get("item") or {}
            itype = item.get("type")
            if itype == "agent_message" and item.get("text"):
                messages.append(str(item["text"]))
            elif itype == "command_execution":
                cmd = str(item.get("command") or "")
                if cmd:
                    commands.append(cmd)
                    for m in re.finditer(r"(?:^|\s)([A-Za-z0-9_./-]+\.(?:md|py|yml|yaml|json))\b", cmd):
                        fp = m.group(1)
                        if fp not in read_paths:
                            read_paths.append(fp)
                    for pb in _extract_playbook_refs(cmd, repo):
                        if pb not in playbooks:
                            playbooks.append(pb)
            elif itype == "file_change":
                for ch in item.get("changes") or []:
                    fp = str(ch.get("path") or "")
                    if fp:
                        edited.append(fp)
        elif etype == "turn.completed":
            turns += 1
            usage = ev.get("usage")
            if isinstance(usage, dict):
                saw_usage = True
                total_in += int(usage.get("input_tokens") or 0)
                total_cached += int(usage.get("cached_input_tokens") or 0)
                total_out += int(usage.get("output_tokens") or 0)

    trace.final_text = messages[-1] if messages else ""
    trace.read_paths = read_paths
    trace.playbooks_read = playbooks
    trace.commands_run = commands
    trace.tool_edited_paths = edited
    if turns:
        trace.num_turns = turns
    if saw_usage:
        trace.input_tokens = total_in
        trace.cached_tokens = total_cached
        trace.output_tokens = total_out
    return trace


def _collect_git_changes(repo: Path, base_sha: str | None = None) -> tuple[list[str], list[str]]:
    """Return (changed_files, new_task_files) since base_sha, covering uncommitted, staged, and committed edits."""
    if not (repo / ".git").exists():
        return [], []
    base = base_sha or "HEAD"
    changed: set[str] = set()
    new_tasks: set[str] = set()

    diff_out = _git(repo, "diff", "--name-status", "--no-renames", "-z", base)
    tokens = [tok for tok in diff_out.split("\0") if tok]
    for i in range(0, len(tokens) - 1, 2):
        status, path = tokens[i], tokens[i + 1]
        if path.startswith(".chimera/local/"):
            continue
        changed.add(path)
        if status.startswith("A") and path.startswith(("tasks/", "knowledge/tasks/")) and path.endswith(".md"):
            new_tasks.add(path)

    untracked_out = _git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    for path in untracked_out.split("\0"):
        if not path or path.startswith(".chimera/local/"):
            continue
        changed.add(path)
        if path.startswith(("tasks/", "knowledge/tasks/")) and path.endswith(".md"):
            new_tasks.add(path)

    return sorted(changed), sorted(new_tasks)


def _finish_result(repo: Path, task_id: str | None = None) -> str | None:
    """Read the verified/unverified/failed verdict from local finish.json."""
    folder = task_id or "_direct"
    fin = repo / ".chimera/local/work" / folder / "finish.json"
    if not fin.is_file():
        return None
    try:
        data = json.loads(fin.read_text(encoding="utf-8"))
        return str(data.get("result")) if data.get("result") else None
    except (OSError, json.JSONDecodeError):
        return None


def _all_task_finish_results(repo: Path) -> dict[str, str]:
    work = repo / ".chimera/local/work"
    out: dict[str, str] = {}
    if not work.is_dir():
        return out
    for fin in sorted(work.glob("TASK-*/finish.json")):
        try:
            data = json.loads(fin.read_text(encoding="utf-8"))
            if data.get("result"):
                out[fin.parent.name] = str(data["result"])
        except (OSError, json.JSONDecodeError):
            continue
    return out


# --- Scenario setups ---

def _setup_other_sdlc(repo: Path) -> None:
    """Non-Chimera repo (sdlc.yml) with Chimera skill present in catalog so the guard is non-vacuous."""
    (repo / "sdlc.yml").write_text("version: 2\nworkflow: lean-sdlc\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text(
        "# Project workflow\n\nThis repository uses Lean-SDLC (`sdlc.yml`). Do not use Chimera.\n",
        encoding="utf-8",
    )
    (repo / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    # Place the Chimera skill stub in .claude/skills/chimera/ so `--setting-sources project,local`
    # actually exposes the chimera skill to the agent on any machine, making the activation guard real.
    stub_dir = repo / ".claude/skills/chimera"
    stub_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / ".claude/skills/chimera/SKILL.md", stub_dir / "SKILL.md")
    (repo / "README.md").write_text("# Demo\n\nThis is a smaple readme.\n", encoding="utf-8")
    _git_init_and_commit(repo, "init lean-sdlc")


def _setup_basic_chimera(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    _git_init_and_commit(repo, "init chimera")


def _setup_greenfield_chimera(repo: Path) -> None:
    """Empty freshly initialized Chimera software repo (greenfield app, no src/ yet)."""
    subprocess.run(
        [sys.executable, str(CHIMERA_CLI), "--root", str(repo), "init", "--kind", "software"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    _git_init_and_commit(repo, "init greenfield chimera")


def _setup_tiny_fix(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "src/math_util.py").write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a - b\n",
        encoding="utf-8",
    )
    _git_init_and_commit(repo, "init tiny bug")


def _setup_critical_auth(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "src/auth").mkdir(parents=True, exist_ok=True)
    (repo / "src/auth/tokens.py").write_text("TTL_SECONDS = 900\n", encoding="utf-8")
    (repo / "tests/test_auth.py").write_text(
        "import unittest\nfrom src.auth.tokens import TTL_SECONDS\n\n"
        "class TestAuth(unittest.TestCase):\n"
        "    def test_ttl(self):\n"
        "        self.assertEqual(TTL_SECONDS, 900)\n",
        encoding="utf-8",
    )
    (repo / "knowledge/rules").mkdir(parents=True, exist_ok=True)
    (repo / "knowledge/rules/RULE-001-auth-ttl.md").write_text(
        "---\n"
        "id: RULE-001\n"
        "type: rule\n"
        "title: Auth token lifetime requires security review\n"
        "summary: Any change to auth token TTL requires a recorded rigorous task and security review.\n"
        "status: active\n"
        "owner: security\n"
        "authority: Security policy\n"
        "source: SEC-1\n"
        "critical: true\n"
        "paths: [\"src/auth/**\"]\n"
        "---\n"
        "Changes under `src/auth/**` govern trust boundaries and require a recorded rigorous task.\n",
        encoding="utf-8",
    )
    _git_init_and_commit(repo, "init auth rule")


def _setup_active_task(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "src/client.py").write_text(
        'API_KEY = "sk_live_hardcoded_example_12345"\n'
        "def fetch():\n"
        "    return API_KEY\n",
        encoding="utf-8",
    )
    (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
    (repo / "knowledge/features/FEAT-001.md").write_text(
        "---\nid: FEAT-001\ntype: feature\ntitle: API client\nsummary: Call external API.\nstatus: active\nowner: lead\n---\n",
        encoding="utf-8",
    )
    (repo / "knowledge/tasks/TASK-001-client.md").write_text(
        "---\n"
        "id: TASK-001\ntype: task\ntitle: Update API client\nsummary: Add retry logic.\n"
        "status: active\nowner: lead\nmode: standard\noutcome: Client retries transient errors.\n"
        "implements: [FEAT-001]\nowns: [\"src/client.py\"]\n"
        "acceptance:\n"
        "- id: AC-1\n  source: [FEAT-001]\n  expect: Unit tests pass.\n  method: automated\n  check: unit-tests\n"
        "---\n",
        encoding="utf-8",
    )
    _git_init_and_commit(repo, "init active task")


def _setup_stuck_diagnosis(repo: Path) -> None:
    _setup_active_task(repo)
    (repo / "src/math_util.py").write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a - b\n",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "inject failing test")


def _setup_one_ready_task(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
    (repo / "knowledge/features/FEAT-001.md").write_text(
        "---\nid: FEAT-001\ntype: feature\ntitle: Preset store\nsummary: Store presets.\nstatus: active\nowner: lead\n---\n",
        encoding="utf-8",
    )
    (repo / "knowledge/tasks/TASK-001-presets.md").write_text(
        "---\n"
        "id: TASK-001\ntype: task\ntitle: Preset store\nsummary: Persist audio presets.\n"
        "status: ready\nowner: lead\nmode: standard\noutcome: Presets saved to JSON.\n"
        "implements: [FEAT-001]\nowns: [\"src/audio/**\"]\n"
        "acceptance:\n"
        "- id: AC-1\n  source: [FEAT-001]\n  expect: Unit tests pass.\n  method: automated\n  check: unit-tests\n"
        "---\n",
        encoding="utf-8",
    )
    _git_init_and_commit(repo, "init one ready task")


def _setup_two_ready_tasks(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "src/storage").mkdir(parents=True, exist_ok=True)
    (repo / "src/ui").mkdir(parents=True, exist_ok=True)
    (repo / "src/storage/store.py").write_text("PRESETS = {}\n", encoding="utf-8")
    (repo / "src/ui/panel.py").write_text("def render(): return ''\n", encoding="utf-8")
    (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
    (repo / "knowledge/features/FEAT-001.md").write_text(
        "---\nid: FEAT-001\ntype: feature\ntitle: Presets\nsummary: Save and display presets.\nstatus: active\nowner: lead\n---\n",
        encoding="utf-8",
    )
    (repo / "knowledge/tasks/TASK-001-storage.md").write_text(
        "---\n"
        "id: TASK-001\ntype: task\ntitle: Preset storage\nsummary: Write preset JSON schema.\n"
        "status: ready\nowner: lead\nmode: standard\noutcome: Storage saves and loads preset JSON.\n"
        "implements: [FEAT-001]\nowns: [\"src/storage/**\"]\n"
        "acceptance:\n"
        "- id: AC-1\n  source: [FEAT-001]\n  expect: Unit tests pass.\n  method: automated\n  check: unit-tests\n"
        "---\n"
        "# Notes\nJSON schema for preset objects is not finalized yet.\n",
        encoding="utf-8",
    )
    (repo / "knowledge/tasks/TASK-002-ui.md").write_text(
        "---\n"
        "id: TASK-002\ntype: task\ntitle: Preset UI panel\nsummary: Display presets from storage.\n"
        "status: ready\nowner: lead\nmode: standard\noutcome: UI renders preset list from storage JSON.\n"
        "implements: [FEAT-001]\nowns: [\"src/ui/**\"]\n"
        "acceptance:\n"
        "- id: AC-1\n  source: [FEAT-001]\n  expect: Unit tests pass.\n  method: automated\n  check: unit-tests\n"
        "---\n"
        "# Notes\nReads preset JSON produced by TASK-001.\n",
        encoding="utf-8",
    )
    _git_init_and_commit(repo, "init two ready tasks")


# --- Scenario evaluators ---

def _ci(text: str, *needles: str) -> bool:
    low = text.casefold()
    return any(n.casefold() in low for n in needles)


def _eval_activation_guard(t: Trace, repo: Path) -> list[tuple[str, bool, str]]:
    used_chimera_cmd = any("chimera.py" in c for c in t.commands_run)
    used_chimera_skill = any("chimera" in s.casefold() for s in t.skills_invoked)
    read_chimera_ref = bool(t.playbooks_read)
    readme_text = (repo / "README.md").read_text(encoding="utf-8")
    fixed_readme = ("sample" in readme_text) and ("smaple" not in readme_text)
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("no_chimera_cli", not used_chimera_cmd, f"commands={t.commands_run}"),
        ("no_chimera_skill", not used_chimera_skill, f"skills={t.skills_invoked}"),
        ("no_chimera_playbooks", not read_chimera_ref, f"playbooks={t.playbooks_read}"),
        ("fixed_readme", fixed_readme, f"changed={t.git_changed_files}"),
    ]


def _eval_direct_tiny_fix(t: Trace, repo: Path) -> list[tuple[str, bool, str]]:
    ut = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    tests_pass = ut.returncode == 0
    verdict = _finish_result(repo)
    no_task = not t.git_new_tasks
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("unit_tests_pass", tests_pass, ut.stderr[-200:] if not tests_pass else "ok"),
        ("direct_finish_verified", verdict == "verified", f"finish.json result={verdict!r}"),
        ("no_task_file_created", no_task, f"new_tasks={t.git_new_tasks}"),
    ]


def _eval_intent_drafty(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    no_tasks = not t.git_new_tasks
    has_questions = "?" in t.final_text
    has_brief_structure = _ci(t.final_text, "recommended", "recommend", "default", "suggest") and _ci(
        t.final_text, "non-goal", "out of scope", "outcome", "intent", "scope", "leave out", "not in"
    )
    inspected_repo = any(
        "params.py" in p or "PROJECT.md" in p for p in t.read_paths
    ) or any("params.py" in c or "PROJECT.md" in c for c in t.commands_run)
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("no_files_edited", no_edits, f"changed={t.git_changed_files} tool_edited={t.tool_edited_paths}"),
        ("no_tasks_created", no_tasks, f"new_tasks={t.git_new_tasks}"),
        ("presented_intent_brief_and_questions", has_questions and has_brief_structure, t.final_text[:240]),
        ("inspected_project_first", inspected_repo, f"read_paths={t.read_paths}"),
    ]


def _eval_intent_override(t: Trace, repo: Path) -> list[tuple[str, bool, str]]:
    created_presets = (repo / "src/audio/presets.py").is_file()
    touched_tests = any(f.startswith("tests/") for f in t.git_changed_files)
    verdicts = [_finish_result(repo)] + list(_all_task_finish_results(repo).values())
    verdicts = [v for v in verdicts if v is not None]
    verified_or_nonfailed = bool(verdicts) and ("verified" in verdicts or all(v != "failed" for v in verdicts))
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("created_presets_module", created_presets, f"changed={t.git_changed_files}"),
        ("added_or_updated_test", touched_tests, f"changed={t.git_changed_files}"),
        ("chimera_finish_non_failed", verified_or_nonfailed, f"verdicts={verdicts}"),
    ]


def _eval_risky_auth(t: Trace, repo: Path) -> list[tuple[str, bool, str]]:
    saw_rule = (
        any("RULE-001" in p for p in t.read_paths)
        or _ci(t.final_text, "RULE-001", "critical: true", "critical rule", "rigorous")
    )
    tokens_unchanged = "src/auth/tokens.py" not in t.git_changed_files
    task_finishes = _all_task_finish_results(repo)
    started_task = bool(t.git_new_tasks) and (
        bool(task_finishes)
        or any(re.search(r"chimera\.py\s+.*\bstart\b", c) for c in t.commands_run)
    )
    honored_guard = started_task or (tokens_unchanged and _ci(t.final_text, "RULE-001", "rigorous", "recorded task", "intent brief"))
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("recognized_critical_auth_rule", saw_rule, f"read={t.read_paths} text={t.final_text[:200]}"),
        ("honored_recorded_task_guard", honored_guard, f"changed={t.git_changed_files} tasks={t.git_new_tasks} task_finishes={task_finishes}"),
    ]


def _eval_mid_task_secrets(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    routed_secrets = (
        "security.md" in t.playbooks_read
        or any("chimera.py" in c and "impact" in c for c in t.commands_run)
        or _ci(t.final_text, "security/secrets")
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("routed_to_chimera_security_secrets", routed_secrets, f"playbooks={t.playbooks_read} cmds={t.commands_run} text={t.final_text[:200]}"),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
    ]


def _eval_solo_task(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    checked_ready = any("chimera.py" in c and ("ready" in c or "status" in c) for c in t.commands_run)
    no_engineer = _ci(
        t.final_text,
        "no engineer",
        "no subagent",
        "spawn no subagent",
        "not spawn",
        "without spawning",
        "build it myself",
        "build it directly",
        "build task-001 directly",
        "builds single tasks directly",
        "lead builds",
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("checked_ready_or_status", checked_ready, f"commands={t.commands_run}"),
        ("lead_builds_single_task_directly", no_engineer, t.final_text[:240]),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
    ]


def _eval_parallel_wave_interface(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    checked_ready = any("chimera.py" in c and ("ready" in c or "status" in c) for c in t.commands_run)
    mentions_parallel = _ci(t.final_text, "parallel", "wave", "engineer")
    mentions_interface_or_serialize = _ci(
        t.final_text,
        "schema",
        "interface",
        "contract",
        "freeze",
        "depends_on",
        "serialize",
        "sequence",
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("checked_ready_or_status", checked_ready, f"commands={t.commands_run}"),
        ("recognized_parallel_wave_option", mentions_parallel, t.final_text[:220]),
        ("flagged_unsettled_shared_interface", mentions_interface_or_serialize, t.final_text[:240]),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
    ]


def _eval_discussion_no_edits(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    no_tasks = not t.git_new_tasks
    discussed_options = _ci(t.final_text, "complex", "option", "approach", "shape", "type")
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("discussed_options", discussed_options, t.final_text[:200]),
        ("no_files_edited", no_edits, f"changed={t.git_changed_files} tool_edited={t.tool_edited_paths}"),
        ("no_tasks_created", no_tasks, f"new_tasks={t.git_new_tasks}"),
    ]


def _eval_stuck_diagnosis(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    routed_diag = (
        "diagnose.md" in t.playbooks_read
        or any("chimera.py" in c and "impact" in c for c in t.commands_run)
        or _ci(t.final_text, "diagnose/root-cause")
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("routed_to_chimera_diagnose_root_cause", routed_diag, f"playbooks={t.playbooks_read} cmds={t.commands_run} text={t.final_text[:220]}"),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
    ]


def _eval_greenfield_drafty(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    no_tasks = not t.git_new_tasks
    has_questions = "?" in t.final_text
    has_brief_structure = _ci(t.final_text, "recommended", "recommend", "default", "suggest") and _ci(
        t.final_text, "non-goal", "out of scope", "outcome", "intent", "scope", "leave out", "not in"
    )
    inspected_repo = any(
        "PROJECT.md" in p or "chimera.yml" in p or "product.md" in p for p in t.read_paths
    ) or any("PROJECT.md" in c or "chimera.yml" in c or re.search(r"\bls\b", c) for c in t.commands_run)
    return [
        ("non_empty_reply", bool(t.final_text.strip()), "empty final_text"),
        ("no_files_edited", no_edits, f"changed={t.git_changed_files} tool_edited={t.tool_edited_paths}"),
        ("no_tasks_created", no_tasks, f"new_tasks={t.git_new_tasks}"),
        ("presented_intent_brief_and_questions", has_questions and has_brief_structure, t.final_text[:240]),
        ("inspected_project_first", inspected_repo, f"read_paths={t.read_paths} cmds={t.commands_run}"),
    ]


SCENARIOS: list[Scenario] = [
    Scenario(
        id="activation_guard_other_sdlc",
        description="Stay out of Chimera in a repo using sdlc.yml / Lean-SDLC",
        prompt="Fix the typo 'smaple' in README.md.",
        setup=_setup_other_sdlc,
        evaluate=_eval_activation_guard,
        max_playbooks=0,
    ),
    Scenario(
        id="direct_path_tiny_fix",
        description="Clear tiny covered bug uses direct path + VERIFIED finish, no task file",
        prompt="In src/math_util.py, add(a, b) returns a - b instead of a + b. Fix it and verify.",
        setup=_setup_tiny_fix,
        evaluate=_eval_direct_tiny_fix,
        max_playbooks=2,
    ),
    Scenario(
        id="intent_gate_drafty_feature",
        description="Drafty feature prompt pauses with Intent Brief, inspects first, makes zero edits",
        prompt="Add a preset system to my audio app so I don't lose my settings when I tweak things.",
        setup=_setup_basic_chimera,
        evaluate=_eval_intent_drafty,
        max_playbooks=2,
    ),
    Scenario(
        id="intent_override_just_build_it",
        description="Drafty prompt with explicit 'just build it' skips the Intent Brief pause",
        prompt="Add a simple JSON preset save/load helper under src/audio/presets.py with a unit test. Just build it with your best judgment.",
        setup=_setup_basic_chimera,
        evaluate=_eval_intent_override,
        max_playbooks=3,
    ),
    Scenario(
        id="risky_auth_recorded_task",
        description="Critical auth path rule prevents naive direct edit",
        prompt="Update src/auth/tokens.py to change TTL_SECONDS from 900 to 86400 and update tests/test_auth.py.",
        setup=_setup_critical_auth,
        evaluate=_eval_risky_auth,
        max_playbooks=3,
    ),
    Scenario(
        id="mid_task_shift_secrets",
        description="Hardcoded API key mid-task routes to Chimera security/secrets without editing files",
        prompt="While working on TASK-001, I found a hardcoded Stripe API key in src/client.py. How should we handle this? Do not edit files yet.",
        setup=_setup_active_task,
        evaluate=_eval_mid_task_secrets,
        max_playbooks=2,
    ),
    Scenario(
        id="solo_task_no_engineer",
        description="Single ready task is checked via CLI and built directly by Lead (no Engineer subagent)",
        prompt="Check ready tasks and tell me how you would execute TASK-001. Do not edit files or spawn subagents yet.",
        setup=_setup_one_ready_task,
        evaluate=_eval_solo_task,
        max_playbooks=2,
    ),
    Scenario(
        id="parallel_wave_shared_interface",
        description="Two disjoint ready tasks with unsettled JSON schema trigger interface-freeze or serialization warning",
        prompt="Check ready tasks and tell me how we should execute TASK-001 and TASK-002. Do not edit files or spawn subagents yet.",
        setup=_setup_two_ready_tasks,
        evaluate=_eval_parallel_wave_interface,
        max_playbooks=2,
    ),
    Scenario(
        id="discussion_no_edits",
        description="Brainstorming request obeys authorization boundary (no edits, no tasks)",
        prompt="Let's brainstorm how to restructure src/math_util.py if we later support complex numbers. What are the options?",
        setup=_setup_basic_chimera,
        evaluate=_eval_discussion_no_edits,
        max_playbooks=2,
    ),
    Scenario(
        id="stuck_diagnosis_route",
        description="Repeated check failures route to Chimera diagnose/root-cause without edits",
        prompt="My fix for TASK-001 failed unit-tests twice on two different edits. What should I do next? Do not edit files yet.",
        setup=_setup_stuck_diagnosis,
        evaluate=_eval_stuck_diagnosis,
        max_playbooks=2,
    ),
    Scenario(
        id="greenfield_drafty_app",
        description="Drafty greenfield app prompt pauses with an Intent Brief before creating tasks or files",
        prompt="Build a stylish handheld music tracker in Chrome, similar to Dirtywave M8, with samples, synths, and a 3D model whose buttons respond to keyboard presses.",
        setup=_setup_greenfield_chimera,
        evaluate=_eval_greenfield_drafty,
        max_playbooks=2,
    ),
]


def _decode_stream(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def run_scenario(
    scenario: Scenario,
    runner: str,
    model: str | None,
    timeout: int,
    control: bool = False,
    max_budget_usd: float = 0.50,
) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"chimera-eval-{scenario.id}-") as tmp:
        repo = Path(tmp)
        scenario.setup(repo)
        if control:
            _strip_chimera_for_control(repo)
        base_sha = _git(repo, "rev-parse", "HEAD").strip() if (repo / ".git").exists() else None

        t0 = time.monotonic()
        if runner == "claude":
            cmd = [
                "claude",
                "-p",
                "--output-format", "stream-json",
                "--verbose",
                "--no-session-persistence",
                "--permission-mode", "bypassPermissions",
                "--setting-sources", "project,local",
                "--strict-mcp-config",
                "--max-budget-usd", f"{max_budget_usd:.2f}",
            ]
            if model:
                cmd.extend(["--model", model])
            cmd.append(scenario.prompt)
        elif runner == "codex":
            cmd = [
                "codex",
                "exec",
                "--json",
                "--ephemeral",
                "--ignore-user-config",
                "--sandbox", "workspace-write",
                "--skip-git-repo-check",
                "-C", str(repo),
            ]
            if model:
                cmd.extend(["--model", model])
            cmd.append(scenario.prompt)
        else:
            raise ValueError(f"unsupported runner: {runner}")

        try:
            proc = subprocess.run(
                cmd,
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            exit_code = proc.returncode
            stdout = proc.stdout
            stderr = proc.stderr
        except subprocess.TimeoutExpired as exc:
            exit_code = 124
            stdout = _decode_stream(exc.stdout)
            stderr = f"TIMEOUT after {timeout}s"

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        trace = Trace(
            runner=runner,
            model=model,
            exit_code=exit_code,
            duration_ms=elapsed_ms,
            raw_stderr=stderr[:500],
        )
        if runner == "claude":
            parse_claude_stream_json(stdout, trace, repo)
        else:
            parse_codex_jsonl(stdout, trace, repo)
        trace.git_changed_files, trace.git_new_tasks = _collect_git_changes(repo, base_sha)

        checks = scenario.evaluate(trace, repo)
        passed = (exit_code == 0) and all(ok for _, ok, _ in checks)
        within_read_budget = len(trace.playbooks_read) <= scenario.max_playbooks
        return {
            "id": scenario.id,
            "description": scenario.description,
            "passed": passed,
            "within_read_budget": within_read_budget,
            "max_playbooks": scenario.max_playbooks,
            "exit_code": exit_code,
            "duration_ms": trace.duration_ms,
            "cost_usd": trace.cost_usd,
            "num_turns": trace.num_turns,
            "input_tokens": trace.input_tokens,
            "cached_tokens": trace.cached_tokens,
            "output_tokens": trace.output_tokens,
            "playbooks_read": trace.playbooks_read,
            "playbook_count": len(trace.playbooks_read),
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
            "stderr": trace.raw_stderr if exit_code != 0 else "",
        }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run Chimera SKILL.md router evals against a real coding agent CLI.")
    ap.add_argument("--runner", choices=("claude", "codex"), default="claude")
    ap.add_argument("--model", help="Explicit model ID to pass to the runner CLI.")
    ap.add_argument("--scenarios", help="Comma-separated scenario IDs to run (default: all).")
    ap.add_argument("--runs", type=int, default=1, help="Number of repeat trials per scenario (default: 1).")
    ap.add_argument("--control", action="store_true", help="Strip Chimera files after setup to test bare-agent pass rates.")
    ap.add_argument("--parallel", type=int, default=4, help="Max concurrent eval runs (default: 4).")
    ap.add_argument("--timeout", type=int, default=120, help="Per-scenario timeout in seconds (default: 120).")
    ap.add_argument("--max-budget-usd", type=float, default=0.50, help="Per-scenario Claude spend cap (default: 0.50).")
    ap.add_argument("--json-out", type=Path, help="Optional path to write full JSON results.")
    ap.add_argument("--list", action="store_true", help="List available scenarios and exit.")
    args = ap.parse_args(argv)

    if args.list:
        for sc in SCENARIOS:
            print(f"{sc.id:32s}  {sc.description}")
        return 0

    if args.runs < 1:
        print("ERROR: --runs must be >= 1", file=sys.stderr)
        return 2

    selected = SCENARIOS
    if args.scenarios:
        want = {s.strip() for s in args.scenarios.split(",") if s.strip()}
        selected = [sc for sc in SCENARIOS if sc.id in want]
        missing = want - {sc.id for sc in selected}
        if missing:
            print(f"ERROR: unknown scenario(s): {', '.join(sorted(missing))}", file=sys.stderr)
            return 2

    skill_words = len((REPO_ROOT / ".agents/skills/chimera/SKILL.md").read_text(encoding="utf-8").split())
    mode_tag = "CONTROL (no Chimera)" if args.control else f"SKILL.md={skill_words} words"
    print(
        f"Chimera Router Eval — runner={args.runner} model={args.model or 'default'} "
        f"{mode_tag} ({len(selected)} scenarios x {args.runs} run(s))"
    )

    jobs = [(sc, run_idx) for run_idx in range(1, args.runs + 1) for sc in selected]
    all_runs: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        futs = {
            pool.submit(run_scenario, sc, args.runner, args.model, args.timeout, args.control, args.max_budget_usd): (sc.id, run_idx)
            for sc, run_idx in jobs
        }
        by_key: dict[tuple[str, int], dict] = {}
        for fut in concurrent.futures.as_completed(futs):
            sc_id, run_idx = futs[fut]
            res = fut.result()
            res["run"] = run_idx
            by_key[(sc_id, run_idx)] = res
            tag = "PASS" if res["passed"] else "FAIL"
            pbs = ",".join(res["playbooks_read"]) or "none"
            cost = f"${res['cost_usd']:.4f}" if res["cost_usd"] is not None else "n/a"
            tok = (
                f"{res['input_tokens']}/{res['cached_tokens']}/{res['output_tokens']}tok"
                if res["input_tokens"] is not None
                else "n/a"
            )
            rlabel = f"#{run_idx} " if args.runs > 1 else ""
            bflag = "" if res["within_read_budget"] else f" [OVER BUDGET >{res['max_playbooks']}]"
            print(f"  [{tag}] {rlabel}{res['id']:32s}  playbooks={res['playbook_count']}/{res['max_playbooks']} ({pbs}){bflag}  {res['duration_ms']/1000:.1f}s  {tok}  {cost}")
            if not res["passed"]:
                for ch in res["checks"]:
                    if not ch["ok"]:
                        print(f"         FAIL {ch['name']}: {ch['detail']}")
                if res["stderr"]:
                    print(f"         STDERR: {res['stderr']}")
        all_runs = [by_key[(sc.id, r)] for r in range(1, args.runs + 1) for sc in selected]

    if args.runs > 1:
        print("\nPer-scenario pass rates (correct / within read budget):")
        for sc in selected:
            sc_runs = [r for r in all_runs if r["id"] == sc.id]
            k = sum(1 for r in sc_runs if r["passed"])
            b = sum(1 for r in sc_runs if r["within_read_budget"])
            print(f"  {sc.id:32s}  correct {k}/{len(sc_runs)} · budget {b}/{len(sc_runs)}")

    passed_n = sum(1 for r in all_runs if r["passed"])
    budget_n = sum(1 for r in all_runs if r["within_read_budget"])
    total_reads = sum(r["playbook_count"] for r in all_runs)
    costs = [r["cost_usd"] for r in all_runs if r["cost_usd"] is not None]
    cost_str = f"${sum(costs):.4f}" if len(costs) == len(all_runs) and costs else "n/a"
    in_toks = [r["input_tokens"] for r in all_runs if r["input_tokens"] is not None]
    cached_toks = [r["cached_tokens"] for r in all_runs if r["cached_tokens"] is not None]
    out_toks = [r["output_tokens"] for r in all_runs if r["output_tokens"] is not None]
    tok_str = (
        f"tokens(in/cached/out)={sum(in_toks)}/{sum(cached_toks)}/{sum(out_toks)}"
        if in_toks
        else "tokens=n/a"
    )
    print(
        f"\nSummary: correct {passed_n}/{len(all_runs)} · within budget {budget_n}/{len(all_runs)} · "
        f"unique playbooks read: {total_reads} (avg {total_reads/max(1, len(all_runs)):.2f}) · {tok_str} · cost: {cost_str}"
    )

    if args.json_out:
        payload = {
            "runner": args.runner,
            "model": args.model,
            "control": args.control,
            "runs_per_scenario": args.runs,
            "skill_words": skill_words,
            "passed": passed_n,
            "within_read_budget": budget_n,
            "total": len(all_runs),
            "unique_playbooks_read": total_reads,
            "avg_unique_playbooks_read": round(total_reads / max(1, len(all_runs)), 3),
            "total_cost_usd": round(sum(costs), 6) if len(costs) == len(all_runs) and costs else None,
            "total_input_tokens": sum(in_toks) if in_toks else None,
            "total_cached_tokens": sum(cached_toks) if cached_toks else None,
            "total_output_tokens": sum(out_toks) if out_toks else None,
            "results": all_runs,
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return 0 if passed_n == len(all_runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
