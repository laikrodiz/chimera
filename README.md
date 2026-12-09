# Chimera

**One way of working for any AI coding agent, plus a strict checker that only says "done" when there is proof.**

AI agents often say a job is finished when it isn't. Chimera gives every agent the same written method (plain Markdown files) and a small Python program that checks the actual work. You get one clear answer: **VERIFIED**, **UNVERIFIED**, or **FAILED**.

It works with Codex, Claude Code, Antigravity, and other agents. It handles software, documents, procedures, research, and other business work. You don't need plugins, background services, or special links between folders.

**On this page:** [How it fits together](#how-it-fits-together) · [How a request is handled](#how-a-request-is-handled) · [Multi-agent execution](#multi-agent-execution) · [The local loop](#the-local-loop) · [What the verdicts mean](#what-the-verdicts-mean) · [Examples](#walkthrough-examples) · [Staying lightweight](#staying-lightweight) · [Quick start](#quick-start)

---

## How it fits together

![Three layers: agent bridges lead every agent to one shared skill, which tells the agent when to run the Python verifier. Every run ends in VERIFIED, UNVERIFIED, or FAILED.](docs/architecture.svg)

Chimera has three layers:

1. **Bridges.** These are small files that each agent reads when it opens the project. They all point to the same place.
2. **The skill.** This is the method itself, in `.agents/skills/chimera/`. A *skill* is a folder of instructions an agent loads when it needs them.
3. **The verifier.** `tools/chimera.py` runs your checks and gives the verdict. The rules it uses live in one file, `chimera.yml`.

Each agent finds Chimera like this:

| Agent | Reads first | Finds the skill at |
|---|---|---|
| **Codex** | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Antigravity** | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Claude Code** | `CLAUDE.md`, which loads `AGENTS.md` | `.claude/skills/chimera/SKILL.md`, a short pointer to the shared skill |
| **Other Agent Skills hosts** (for example OpenCode or Cursor) | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` (check where your tool looks for skills) |

> Using Gemini CLI instead of Antigravity? Set `context.fileName` so it includes `AGENTS.md`.

---

## How a request is handled

![Decision tree: after orienting, chimera.yml picks the workflow. Local work takes the direct path or the recorded-task path and ends in VERIFIED, UNVERIFIED, or FAILED. The optional GitHub gate ends in PASS or BLOCKED.](docs/decision-tree.svg)

Every request starts the same way. The agent reads `AGENTS.md`, then `PROJECT.md`, then the skill. Then it takes one of three paths.

- **Direct path: small, safe edits.** Use it for a typo, a small fix, or a routine cleanup. The agent edits the files and runs `finish`. You don't need a task file.
- **Recorded task: new or risky work.** Use it for a new feature, work that spans several sessions, or anything that needs a person to try it. The agent writes down the goal first, locks it with `start`, and checks it at the end with `finish TASK-ID`.
- **Protected GitHub gate (optional).** This is for teams and agents working unsupervised. GitHub runs the checks itself, using the rules from your main branch, and blocks the merge until the right people approve.

**What "covered" means:** A *check* is a test Chimera runs, such as a link checker or your test suite. A file is *covered* when a check listed under `always` in `chimera.yml` watches it. If you change a file that no check watches, the direct path stops at **UNVERIFIED**. Chimera won't call work verified when nothing was checked.

---

## Multi-agent execution

For `standard` and `rigorous` work, Chimera auto-parallelizes specialist subagents whenever conditions justify it (no user opt-in required), while keeping single-task and small reversible edits (`lightweight`) fast and single-agent.

| Role | What it owns | Auto-trigger | Model tier |
|---|---|---|---|
| **Coordinator** (Lead / main agent) | Architecture, contracts, pre-allocating sequential IDs (`TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`), building single ready tasks directly, wave scheduling, `integrate` → `land`, `finish` | Always active | Primary model |
| **Scout** | Read-only exploration of code, tests, interfaces, and unknowns (can run without a task via `brief --role scout --question "..."`) | Existing repo, unfamiliar tooling, or design uncertainty (1–3 in parallel; reuse across phases) | One tier lower (same provider, medium effort) |
| **Maintainer** | Writing and reconciling `knowledge/**` and `PROJECT.md` | **Before `start`** (settling governing records) and **before `finish`** (reconciling `ARCH`/`OPS` and path-scoped rules for changed paths) | One tier lower (same provider, medium effort) |
| **Engineer** | Implementing one task inside its frozen `owns:` paths in an isolated Git worktree (or disjoint folder outside Git) | **2+ disjoint ready tasks** from `ready` run in parallel (1 ready task = Lead builds directly) | Same model and effort as Coordinator |
| **Verifier** | Independent read-only testing of frozen integrated snapshots (manual trials bound to `--revision` via `observe --by verifier`) | Independent proof or runtime/browser checks on `standard`/`rigorous` work | One tier lower (same provider, medium effort; fresh session) |

CLI helpers enforce these boundaries mechanically across any agent host:
- `status` prints the run board (active, ready, blocked, staged integration branch, and next action).
- `ready [ID ...] [--all] [--slots N]` shows active tasks, parallel-ready waves (with single-task guidance), overlapping `owns:`, and blocked tasks (including stale prerequisites).
- `brief [TASK-ID] --role scout|engineer|maintainer|verifier` prints a compact, workflow-aware assignment brief (and supports taskless Scout questions).
- `check-scope TASK-ID` verifies modified files stay inside `owns:`.
- `integrate SOURCE --task TASK-ID` checks `owns:` scope and merges into a run-owned `chimera/integrate-<run>` worktree for multi-task waves (keeping your main checkout clean) or squashes directly for a single task; non-Git copies roll back atomically on error.
- `land` applies the staged `chimera/integrate-<run>` worktree to your main checkout, preserves unrelated local edits, blocks ignored-file overwrites, and auto-retires clean merged worktrees (`land --abort` safely discards a staged run if main moved).
- `start ID1 ID2` and `finish ID1 ID2` batch a wave on one snapshot, deduplicating identical checks while scoping each task's evidence to its `owns:` paths.

If a host has no subagent tool, Chimera automatically runs the same task waves sequentially.

---

## The local loop

![The local loop: doctor, context, start, build, finish. finish leads to one of three outcomes: record a real trial and run finish again, restart on purpose and build again, or VERIFIED.](docs/lifecycle.svg)

A recorded task moves through five steps:

| Step | Command | What it does |
|---|---|---|
| 1 | `doctor` | Checks that the setup is healthy. It only reads and never changes anything. |
| 2 | `context TASK-ID` | Shows the agent only the rules and notes this task needs. |
| 3 | `start TASK-ID` | Saves the goal, the checks, and the starting files, so the goal can't be quietly weakened later. |
| 4 | *(build)* | The agent does the work: code, a document, a process, and so on. |
| 5 | `finish TASK-ID` | Runs every check and gives a verdict. |

Some goals need a real person to try something, like a newcomer following a guide. Record what actually happened with `observe`. Never record a trial that didn't happen. If the goal itself really changes, restart the task with `start --restart TASK-ID --reason "..."`. The old version is archived, and the reason shows in every later report.

## What the verdicts mean

![VERIFIED means everything was checked and passed. UNVERIFIED means nothing broke but proof is missing. FAILED means something was checked and failed.](docs/verdicts.svg)

- **VERIFIED:** Everything that should be checked was checked, and it all passed. It doesn't prove your tests cover every case.
- **UNVERIFIED:** Nothing failed, but some proof is missing. Maybe a changed file has no check, or a required trial hasn't happened yet. It doesn't mean your work is broken.
- **FAILED:** Something was checked and it failed. Fix the cause and run `finish` again.

The *exit code* is the number a program reports when it stops. It lets scripts tell the verdicts apart: `0` means VERIFIED, and `1` means UNVERIFIED or FAILED.

---

## Walkthrough examples

> These examples are illustrations. They show what you would see in a typical project. The example projects are not included in this repository.

### Example A: three small edits, three different answers

Imagine a help guide in `guide/`. Two checks watch it: one for formatting and one that tests every link.

| You change… | Chimera says | Why |
|---|---|---|
| A typo in `guide/faq.md` | **VERIFIED** | A check covers the file and everything passed. No task file was needed. |
| A link in `faq.md` so it points to `faqs.md`, a file that doesn't exist | **FAILED** | The link check found the broken link. |
| A new file, `marketing/launch.md` | **UNVERIFIED** | Nothing failed, but no check watches this file. Chimera names the file so you can add a check for it or exclude it on purpose. |

```sh
python3 tools/chimera.py finish
```

### Example B: a guide that needs a real person to test it

Imagine a customer onboarding guide, recorded as task `T-GUIDE`. It must contain the exact refund wording. A newcomer must also be able to follow it; that is criterion `AC-6`. A *criterion* is one condition the work has to meet.

1. `context T-GUIDE` shows the agent only the rules and playbook sections this task needs.
2. `start T-GUIDE` locks the goal and the starting files.
3. The agent writes the guide. `finish T-GUIDE` runs the automatic checks: required sections, required wording, links, and word count. One check uses a deliberately broken sample with the refund wording removed. That check must fail on the sample, which proves it really looks. All the checks pass, but the result is **UNVERIFIED** because nobody has tried the guide yet.
4. A real newcomer follows the guide. You record what happened, then finish:

   ```sh
   python3 tools/chimera.py observe T-GUIDE AC-6 pass "Newcomer completed setup in 8 minutes" --by sam
   python3 tools/chimera.py finish T-GUIDE    # VERIFIED, and the task is marked accepted
   ```

5. If someone edits the guide later, the old trial no longer counts. `status T-GUIDE` reports it as stale, and `finish` returns **UNVERIFIED** until someone tries the guide again.

### Example C: the GitHub gate stops shortcuts

For a shared repository, or for agents working unsupervised, set `workflow: github` in `chimera.yml`. Then copy [chimera-gate.yml](integrations/github/chimera-gate.yml) to `.github/workflows/`. GitHub then checks every pull request using the trusted rules from your main branch, not the copy inside the pull request.

| What the agent tries | Gate result |
|---|---|
| Approves its own pull request | **BLOCKED**. Self-approval never counts. |
| Commits a fake "passed" file | **BLOCKED**. The gate ignores it and runs the checks itself. |
| Weakens a test so it always passes | **BLOCKED**. It needs a verifier's approval, and the deliberately broken sample now slips through, which shows the test can no longer catch problems. |
| Changes a business rule instead of fixing the code | **BLOCKED**. It needs the product owner's approval. |
| Makes an honest change that an independent reviewer approves | **PASS** |

---

## Staying lightweight

Agents don't read the whole method at once. They read `SKILL.md`, then open **one section of one playbook** for the step they are on. This keeps their working memory small and focused.

| Playbook | Open it for |
|---|---|
| [knowledge](.agents/skills/chimera/references/knowledge.md) | Starting or resuming, finding context, recording decisions |
| [product](.agents/skills/chimera/references/product.md) | Value, scope, priorities, estimates, user experience |
| [design](.agents/skills/chimera/references/design.md) | Rules, processes, contracts, architecture choices |
| [security](.agents/skills/chimera/references/security.md) | Threats, privacy, secrets, dependencies, permissions |
| [plan](.agents/skills/chimera/references/plan.md) | Splitting work, dependencies, acceptance criteria |
| [build](.agents/skills/chimera/references/build.md) | Writing code or documents, refactoring, migrating, automating |
| [verify](.agents/skills/chimera/references/verify.md) | Tests, real-world trials, reviews |
| [diagnose](.agents/skills/chimera/references/diagnose.md) | Finding root causes, measuring, checking numbers |
| [coordinate](.agents/skills/chimera/references/coordinate.md) | Delegating, comparing approaches, unsupervised runs |
| [deliver](.agents/skills/chimera/references/deliver.md) | Releases, rollouts, handovers |
| [operate](.agents/skills/chimera/references/operate.md) | Monitoring, incidents, recovery, measuring results |
| [improve](.agents/skills/chimera/references/improve.md) | Repeated mistakes, weak tools, turning lessons into checks |

### 17 steering principles

The [principles](.agents/skills/chimera/references/principles.md) are short names you can use to redirect an agent in one sentence. For example: *"use Subtract Before You Add"* or *"apply Attack the Premise."* An agent names a principle only when it actually changed a decision, never just to look thorough.

- **Scope and design:** Laziness Protocol · Subtract Before You Add · Foundational Thinking · Redesign from First Principles · Attack the Premise · Minimize Reader Load · Experience First · Exhaust the Design Space · Build the Lever
- **Architecture and state:** Model the Domain · Boundary Discipline · Make Operations Idempotent · Separate Before Serializing
- **Verification and improvement:** Prove It Works · Fix Root Causes · Explain the Number · Encode Lessons in Structure

---

## Quick start

You need **Python 3.10 or newer** and **PyYAML** (`>=6.0,<7.0`).

### Check this repository

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/chimera.py doctor
.venv/bin/python tools/chimera.py finish
```

If PyYAML is already installed, you can run `python3 tools/chimera.py ...` directly. On Windows, use `py -3` or `python` if `python3` doesn't work.

### Use Chimera in a new project

1. Initialize the project in one command (if you run `init` from a global install or cloned `chimera/` folder, it automatically copies `tools/chimera.py`, `engine/chimera_engine/`, and `.agents/skills/chimera/` into your project alongside `chimera.yml` and the agent bridges; pass `--no-bootstrap` to skip copying). Choose `software`, `document`, `process`, `research`, or `general`:

   ```sh
   python3 /path/to/chimera/tools/chimera.py --root . init --kind software
   ```

2. Describe your project in `PROJECT.md`. In `chimera.yml`, add real checks under `checks` and list them under `always`. Give each check `covers:` paths that say which files it watches.
3. Check the setup:

   ```sh
   python3 tools/chimera.py doctor
   ```

4. Open the project in Codex, Claude Code, or Antigravity and ask for work. As it runs, the agent gives concise plain-English updates at five moments: plan before editing, route/pivot shifts, parallel wave status, checks and verdicts, and blockers or decisions.

### Upgrade or add bridges in an existing Chimera project

If the project already has a `chimera.yml`, don't run `init --kind`. To upgrade Chimera's engine, CLI, and skill files while keeping `chimera.yml`, `PROJECT.md`, `tasks/`, and `knowledge/` untouched:

```sh
python3 /path/to/chimera/tools/chimera.py --root . init --upgrade
python3 tools/chimera.py doctor
```

To add only missing agent bridge files (`AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`, and `.gitignore` entries):

```sh
python3 tools/chimera.py init --bridges
python3 tools/chimera.py doctor
```

### Optional: GitHub protected gate

```sh
python3 tools/chimera.py init --workflow github --kind software   # or: --solo YOUR_GITHUB_LOGIN
python3 tools/chimera.py codeowners > .github/CODEOWNERS
```

Then copy [integrations/github/chimera-gate.yml](integrations/github/chimera-gate.yml) to `.github/workflows/chimera-gate.yml` and require **both** `gate-governance` and `gate-checks` status checks on your protected branch (candidate checks run in an isolated runner without `GITHUB_TOKEN`). The [GitHub guide](.agents/skills/chimera/references/guide.md) has the details.

---

**More:** [Agent entry point](AGENTS.md) · [All commands](.agents/skills/chimera/references/cli.md) · [Steering principles](.agents/skills/chimera/references/principles.md) · [Record model](.agents/skills/chimera/references/records.md) · [Kinds of project](.agents/skills/chimera/references/kinds.md)
