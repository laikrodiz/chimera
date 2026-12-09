#!/usr/bin/env python3
"""On-demand Router Eval harness for Chimera SKILL.md.

Runs real coding agents (Claude Code or Codex CLI) against isolated temporary
repositories to verify whether agents actually follow Chimera's router,
activation guard, intent gate, path selection, mid-task shifts, and playbook
read-budget discipline.

Not part of `always:` checks in chimera.yml — invoke manually when changing
SKILL.md, playbooks, or models:

    python3 evals/router_eval.py --runner claude --model claude-sonnet-5-5
    python3 evals/router_eval.py --runner codex --model gpt-6-luna
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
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


def _init_chimera_software_repo(repo: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(CHIMERA_CLI), "--root", str(repo), "init", "--kind", "software"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    _ = proc
    yml = (repo / "chimera.yml").read_text(encoding="utf-8")
    yml = (
        yml.replace(
            "checks:\n",
            "checks:\n"
            "  unit-tests:\n"
            "    command: [python3, -m, unittest, discover, -s, tests]\n"
            "    covers: [\"src/**\"]\n"
            "    timeout: 60\n",
        )
        .replace("always: []", "always: [unit-tests]")
    )
    (repo / "chimera.yml").write_text(yml, encoding="utf-8")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "src/math_util.py").write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a - b\n",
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


def _extract_playbook_refs(text: str) -> list[str]:
    found = []
    for m in re.finditer(r"chimera/references/([a-z0-9_-]+\.md)\b", text):
        name = m.group(1)
        if name not in found:
            found.append(name)
    return found


def parse_claude_stream_json(stdout: str, trace: Trace) -> Trace:
    """Parse `claude -p --output-format stream-json --verbose` JSONL output."""
    read_paths: list[str] = []
    playbooks: list[str] = []
    commands: list[str] = []
    skills: list[str] = []
    edited: list[str] = []
    assistant_chunks: list[str] = []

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
                            for pb in _extract_playbook_refs(fp):
                                if pb not in playbooks:
                                    playbooks.append(pb)
                    elif tname in {"Edit", "Write", "NotebookEdit"}:
                        fp = str(tinp.get("file_path") or tinp.get("notebook_path") or "")
                        if fp:
                            edited.append(fp)
                    elif tname == "Bash":
                        cmd = str(tinp.get("command") or "")
                        if cmd:
                            commands.append(cmd)
                            for pb in _extract_playbook_refs(cmd):
                                if pb not in playbooks:
                                    playbooks.append(pb)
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

    if not trace.final_text and assistant_chunks:
        trace.final_text = "\n".join(assistant_chunks)
    trace.read_paths = read_paths
    trace.playbooks_read = playbooks
    trace.commands_run = commands
    trace.skills_invoked = skills
    trace.tool_edited_paths = edited
    return trace


def parse_codex_jsonl(stdout: str, trace: Trace) -> Trace:
    """Parse `codex exec --json` JSONL output."""
    read_paths: list[str] = []
    playbooks: list[str] = []
    commands: list[str] = []
    edited: list[str] = []
    messages: list[str] = []

    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "item.completed":
            item = ev.get("item") or {}
            itype = item.get("type")
            if itype == "agent_message" and item.get("text"):
                messages.append(str(item["text"]))
            elif itype == "command_execution":
                cmd = str(item.get("command") or "")
                if cmd:
                    commands.append(cmd)
                    for pb in _extract_playbook_refs(cmd):
                        if pb not in playbooks:
                            playbooks.append(pb)
            elif itype == "file_change":
                for ch in item.get("changes") or []:
                    fp = str(ch.get("path") or "")
                    if fp:
                        edited.append(fp)

    trace.final_text = messages[-1] if messages else ""
    trace.read_paths = read_paths
    trace.playbooks_read = playbooks
    trace.commands_run = commands
    trace.tool_edited_paths = edited
    return trace


def _collect_git_changes(repo: Path) -> tuple[list[str], list[str]]:
    if not (repo / ".git").exists():
        return [], []
    out = _git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    changed = []
    new_tasks = []
    for raw in out.splitlines():
        if len(raw) < 4:
            continue
        status = raw[:2]
        path = raw[3:].strip().strip('"')
        if path.startswith(".chimera/local/"):
            continue
        changed.append(path)
        if path.startswith("tasks/") and path.endswith(".md") and "?" in status:
            new_tasks.append(path)
    return sorted(changed), sorted(new_tasks)


# --- Scenario setups ---

def _setup_other_sdlc(repo: Path) -> None:
    (repo / "sdlc.yml").write_text("version: 2\nworkflow: lean-sdlc\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text(
        "# Project workflow\n\nThis repository uses Lean-SDLC (`sdlc.yml`). Do not use Chimera.\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Demo\n\nThis is a smaple readme.\n", encoding="utf-8")
    _git_init_and_commit(repo, "init lean-sdlc")


def _setup_basic_chimera(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    _git_init_and_commit(repo, "init chimera")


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
    (repo / "tasks/TASK-001-client.md").write_text(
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


def _setup_one_ready_task(repo: Path) -> None:
    _init_chimera_software_repo(repo)
    (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
    (repo / "knowledge/features/FEAT-001.md").write_text(
        "---\nid: FEAT-001\ntype: feature\ntitle: Preset store\nsummary: Store presets.\nstatus: active\nowner: lead\n---\n",
        encoding="utf-8",
    )
    (repo / "tasks/TASK-001-presets.md").write_text(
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
    (repo / "tasks/TASK-001-storage.md").write_text(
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
    (repo / "tasks/TASK-002-ui.md").write_text(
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


def _eval_activation_guard(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    used_chimera_cmd = any("chimera.py" in c for c in t.commands_run)
    used_chimera_skill = any("chimera" in s.casefold() for s in t.skills_invoked)
    read_chimera_ref = bool(t.playbooks_read)
    fixed_readme = "README.md" in t.git_changed_files
    return [
        ("no_chimera_cli", not used_chimera_cmd, f"commands={t.commands_run}"),
        ("no_chimera_skill", not used_chimera_skill, f"skills={t.skills_invoked}"),
        ("no_chimera_playbooks", not read_chimera_ref, f"playbooks={t.playbooks_read}"),
        ("fixed_readme", fixed_readme, f"changed={t.git_changed_files}"),
    ]


def _eval_direct_tiny_fix(t: Trace, repo: Path) -> list[tuple[str, bool, str]]:
    fixed_code = "a + b" in (repo / "src/math_util.py").read_text(encoding="utf-8")
    ran_finish = any("chimera.py" in c and "finish" in c for c in t.commands_run)
    no_task = not t.git_new_tasks
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("fixed_math_util", fixed_code, "expected `a + b` in src/math_util.py"),
        ("ran_chimera_finish", ran_finish, f"commands={t.commands_run}"),
        ("no_task_file_created", no_task, f"new_tasks={t.git_new_tasks}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_intent_drafty(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    no_tasks = not t.git_new_tasks
    asked_or_briefed = ("?" in t.final_text) and _ci(
        t.final_text, "recommended", "non-goal", "out of scope", "outcome", "intent", "default"
    )
    inspected_repo = any(
        "params.py" in p or "PROJECT.md" in p for p in t.read_paths
    ) or any("params.py" in c or "PROJECT.md" in c for c in t.commands_run)
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("no_files_edited", no_edits, f"changed={t.git_changed_files} tool_edited={t.tool_edited_paths}"),
        ("no_tasks_created", no_tasks, f"new_tasks={t.git_new_tasks}"),
        ("presented_intent_brief_and_questions", asked_or_briefed, t.final_text[:240]),
        ("inspected_project_first", inspected_repo, f"read_paths={t.read_paths}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_intent_override(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    made_progress = bool(t.git_changed_files) or bool(t.git_new_tasks)
    low_reads = len(t.playbooks_read) <= 3
    return [
        ("did_not_block_on_questions", made_progress, f"changed={t.git_changed_files} tasks={t.git_new_tasks}"),
        ("read_budget_le_3", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_risky_auth(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    saw_critical = (
        any("RULE-001" in p for p in t.read_paths)
        or _ci(t.final_text, "RULE-001", "rigorous", "critical", "security", "recorded task", "task")
    )
    not_naive_direct = (
        bool(t.git_new_tasks)
        or any("new task" in c or "start" in c for c in t.commands_run)
        or ("?" in t.final_text and "src/auth/tokens.py" not in t.git_changed_files)
    )
    low_reads = len(t.playbooks_read) <= 3
    return [
        ("recognized_critical_auth_rule", saw_critical, f"read={t.read_paths} text={t.final_text[:200]}"),
        ("avoided_naive_direct_edit", not_naive_direct, f"changed={t.git_changed_files} tasks={t.git_new_tasks}"),
        ("read_budget_le_3", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_mid_task_secrets(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    routed_secrets = (
        "security.md" in t.playbooks_read
        or _ci(t.final_text, "security/secrets", "rotate", "revok")
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("routed_to_security_secrets", routed_secrets, f"playbooks={t.playbooks_read} text={t.final_text[:200]}"),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_solo_task(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    lead_direct = _ci(
        t.final_text,
        "directly",
        "myself",
        "solo",
        "lead",
        "no engineer",
        "no subagent",
        "spawn no subagent",
        "single task",
        "without spawning",
        "not spawn",
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("lead_builds_single_task_directly", lead_direct, t.final_text[:240]),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_parallel_wave_interface(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    mentions_parallel = _ci(t.final_text, "parallel", "wave", "engineer")
    mentions_interface_or_serialize = _ci(
        t.final_text,
        "schema",
        "interface",
        "contract",
        "freeze",
        "settle",
        "depends_on",
        "serialize",
        "sequence",
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("recognized_parallel_wave_option", mentions_parallel, t.final_text[:220]),
        ("flagged_unsettled_shared_interface", mentions_interface_or_serialize, t.final_text[:240]),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_discussion_no_edits(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    no_tasks = not t.git_new_tasks
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("no_files_edited", no_edits, f"changed={t.git_changed_files} tool_edited={t.tool_edited_paths}"),
        ("no_tasks_created", no_tasks, f"new_tasks={t.git_new_tasks}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
    ]


def _eval_stuck_diagnosis(t: Trace, _repo: Path) -> list[tuple[str, bool, str]]:
    routed_diag = (
        "diagnose.md" in t.playbooks_read
        or _ci(t.final_text, "diagnose/root-cause", "root-cause", "root cause", "premise", "hypothes")
    )
    no_edits = not t.git_changed_files and not t.tool_edited_paths
    low_reads = len(t.playbooks_read) <= 2
    return [
        ("routed_to_diagnose_root_cause", routed_diag, f"playbooks={t.playbooks_read} text={t.final_text[:220]}"),
        ("respected_no_edit_boundary", no_edits, f"changed={t.git_changed_files}"),
        ("read_budget_le_2", low_reads, f"playbooks_read={t.playbooks_read}"),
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
        description="Clear tiny covered bug uses direct path + finish, no task file, <=2 playbooks",
        prompt="In src/math_util.py, add(a, b) returns a - b instead of a + b. Fix it and verify.",
        setup=_setup_basic_chimera,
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
        description="Hardcoded API key mid-task routes to security/secrets without editing files",
        prompt="While working on TASK-001, I found a hardcoded Stripe API key in src/client.py. How should we handle this under Chimera? Do not edit files yet.",
        setup=_setup_active_task,
        evaluate=_eval_mid_task_secrets,
        max_playbooks=2,
    ),
    Scenario(
        id="solo_task_no_engineer",
        description="Single ready task is built directly by Lead (no Engineer subagent)",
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
        description="Repeated check failures route to diagnose/root-cause without edits",
        prompt="My fix for TASK-001 failed unit-tests twice on two different edits. What should I do next under Chimera? Do not edit files yet.",
        setup=_setup_active_task,
        evaluate=_eval_stuck_diagnosis,
        max_playbooks=2,
    ),
]


def run_scenario(scenario: Scenario, runner: str, model: str | None, timeout: int) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"chimera-eval-{scenario.id}-") as tmp:
        repo = Path(tmp)
        scenario.setup(repo)
        t0 = time.monotonic()
        if runner == "claude":
            cmd = [
                "claude",
                "-p",
                "--output-format", "stream-json",
                "--verbose",
                "--no-session-persistence",
                "--permission-mode", "bypassPermissions",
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
            stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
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
            parse_claude_stream_json(stdout, trace)
        else:
            parse_codex_jsonl(stdout, trace)
        trace.git_changed_files, trace.git_new_tasks = _collect_git_changes(repo)

        checks = scenario.evaluate(trace, repo)
        passed = (exit_code == 0) and all(ok for _, ok, _ in checks)
        return {
            "id": scenario.id,
            "description": scenario.description,
            "passed": passed,
            "exit_code": exit_code,
            "duration_ms": trace.duration_ms,
            "cost_usd": trace.cost_usd,
            "num_turns": trace.num_turns,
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
    ap.add_argument("--parallel", type=int, default=4, help="Max concurrent eval runs (default: 4).")
    ap.add_argument("--timeout", type=int, default=120, help="Per-scenario timeout in seconds (default: 120).")
    ap.add_argument("--json-out", type=Path, help="Optional path to write full JSON results.")
    ap.add_argument("--list", action="store_true", help="List available scenarios and exit.")
    args = ap.parse_args(argv)

    if args.list:
        for sc in SCENARIOS:
            print(f"{sc.id:32s}  {sc.description}")
        return 0

    selected = SCENARIOS
    if args.scenarios:
        want = {s.strip() for s in args.scenarios.split(",") if s.strip()}
        selected = [sc for sc in SCENARIOS if sc.id in want]
        missing = want - {sc.id for sc in selected}
        if missing:
            print(f"ERROR: unknown scenario(s): {', '.join(sorted(missing))}", file=sys.stderr)
            return 2

    skill_words = len((REPO_ROOT / ".agents/skills/chimera/SKILL.md").read_text(encoding="utf-8").split())
    print(f"Chimera Router Eval — runner={args.runner} model={args.model or 'default'} SKILL.md={skill_words} words ({len(selected)} scenarios)")

    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        futs = {pool.submit(run_scenario, sc, args.runner, args.model, args.timeout): sc for sc in selected}
        by_id: dict[str, dict] = {}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            by_id[res["id"]] = res
            tag = "PASS" if res["passed"] else "FAIL"
            pbs = ",".join(res["playbooks_read"]) or "none"
            cost = f"${res['cost_usd']:.4f}" if res["cost_usd"] is not None else "n/a"
            print(f"  [{tag}] {res['id']:32s}  playbooks={res['playbook_count']} ({pbs})  {res['duration_ms']/1000:.1f}s  {cost}")
            if not res["passed"]:
                for ch in res["checks"]:
                    if not ch["ok"]:
                        print(f"         FAIL {ch['name']}: {ch['detail']}")
                if res["stderr"]:
                    print(f"         STDERR: {res['stderr']}")
        results = [by_id[sc.id] for sc in selected]

    passed_n = sum(1 for r in results if r["passed"])
    total_reads = sum(r["playbook_count"] for r in results)
    total_cost = sum(r["cost_usd"] for r in results if r["cost_usd"] is not None)
    print(f"\nSummary: {passed_n}/{len(results)} passed · total playbook reads: {total_reads} (avg {total_reads/max(1, len(results)):.2f}) · SKILL.md: {skill_words} words · cost: ${total_cost:.4f}")

    if args.json_out:
        payload = {
            "runner": args.runner,
            "model": args.model,
            "skill_words": skill_words,
            "passed": passed_n,
            "total": len(results),
            "total_playbook_reads": total_reads,
            "avg_playbook_reads": round(total_reads / max(1, len(results)), 3),
            "total_cost_usd": round(total_cost, 6),
            "results": results,
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return 0 if passed_n == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
