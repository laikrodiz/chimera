# Chimera

**One method. Any coding agent. A deterministic judge that checks the evidence.**

Chimera is a provider-agnostic agent workflow built on plain Markdown files and a standalone Python verifier (`tools/chimera.py`). It combines routed engineering playbooks, 17 named steering principles, durable project records, and mechanical proof checks — with **zero vendor hooks, zero MCP servers, and zero symlinks**.

It works across **Codex**, **Claude Code**, **Antigravity**, and other Agent Skills hosts, and covers **software, documents, operating procedures, research, and general business deliverables**.

---

## 1. Architecture (3 layers, 1 source of truth)

Every coding agent reads the same instructions and skills. The standalone Python engine decides whether work is actually proven.

```mermaid
flowchart TD
    subgraph L1["Layer 1 — Cross-agent bridges (zero symlinks)"]
        A1["Codex (GPT)<br/>AGENTS.md -> .agents/skills/chimera/"]
        A2["Antigravity (Gemini)<br/>AGENTS.md -> .agents/skills/chimera/"]
        A3["Claude Code (Opus)<br/>CLAUDE.md (@AGENTS.md)<br/>+ .claude/skills/chimera/SKILL.md stub"]
    end

    subgraph L2["Layer 2 — Canonical skill (.agents/skills/chimera/ · 27 files)"]
        S1["SKILL.md<br/>Router & fundamentals"]
        S2["references/&lt;branch&gt;.md<br/>12 consolidated playbooks"]
        S3["references/<br/>4 mechanics docs + principles.md"]
        S4["assets/templates/<br/>9 editable record templates"]
    end

    subgraph L3["Layer 3 — Deterministic verifier (Python 3.10+ & PyYAML)"]
        E1["tools/chimera.py<br/>CLI entry point (read-only safe)"]
        E2["engine/chimera_engine/<br/>Records, context, checks, gate"]
        E3["chimera.yml<br/>Project policy, checks & authority"]
    end

    A1 --> S1
    A2 --> S1
    A3 --> S1
    S1 --> S2
    S1 --> S3
    S1 --> S4
    S2 --> E1
    E1 --> E2
    E2 --> E3
```

| Agent host | Instructions file | Skill discovery |
|---|---|---|
| **Codex** (GPT) | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Antigravity** (Gemini) | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` |
| **Claude Code** (Opus) | `CLAUDE.md` (`@AGENTS.md`) | `.claude/skills/chimera/SKILL.md` (portable stub pointing to canonical skill) |
| **Other Agent Skills hosts** (e.g. OpenCode, Cursor) | `AGENTS.md` | `.agents/skills/chimera/SKILL.md` (check host discovery paths) |

If you use Gemini CLI instead of Antigravity, configure `context.fileName` to include `AGENTS.md`.

---

## 2. Master decision tree

Every request moves down the same clear tree — fast and lightweight for routine covered edits, structured and locked for larger or riskier work.

```mermaid
flowchart TD
    U["User requests work"] --> O["Orient: AGENTS.md -> PROJECT.md -> SKILL.md<br/>(run doctor anytime for a read-only health check)"]
    O --> W{"workflow in chimera.yml?"}

    W -- "local (default)" --> F{"Routine, reversible edit<br/>covered by always checks?"}
    F -- "YES (direct path)" --> D1["Edit files directly<br/>(typo, small bug fix, routine refactor)"]
    D1 --> D2["Run: python3 tools/chimera.py finish<br/>(no task file needed)"]

    F -- "NO (recorded task)" --> T1["Create or open task record<br/>Run: context TASK-ID"]
    T1 --> T2["Pick rigor: lightweight / standard / rigorous"]
    T2 --> T3["Load only needed references/&lt;branch&gt;.md section<br/>(+ principles.md when a principle changes a decision)"]
    T3 --> T4["Record acceptance criteria<br/>Run: start TASK-ID (locks baseline)"]
    T4 --> T5["Build deliverable + record real trials with observe"]
    T5 --> T6["Run: finish TASK-ID"]

    D2 --> V1["VERIFIED (exit 0)<br/>Checks passed &amp; files covered"]
    D2 --> V2["UNVERIFIED (exit 1)<br/>Missing coverage or evidence"]
    D2 --> V3["FAILED (exit 1)<br/>Check or requirement failed"]

    T6 --> V1
    T6 --> V2
    T6 --> V3

    W -- "github (or omitted)" --> G1["Protected-branch workflow (references/guide.md)"]
    G1 --> G2["Contract merged first + claim task on PR branch"]
    G2 --> G3["Protected CI runs gate from base branch<br/>(checks + authority classes + independent reviews)"]
    G3 --> GP["PASS (may merge)"]
    G3 --> GB["BLOCKED (missing approval, weak check, or failure)"]
```

**Key rule at the fork:** "Covered" means a check listed under `always` in `chimera.yml` matches every changed file (via explicit `covers:` paths for command checks, or exact matched files for built-in checks). If a changed file is not covered, direct `finish` stops at **UNVERIFIED**.

---

## 3. Local lifecycle loop

```mermaid
flowchart LR
    DOC["doctor<br/>Read-only setup check"] --> CTX["context TASK-ID<br/>Load rules, contracts &amp; routes"]
    CTX --> ST["start TASK-ID<br/>Lock criteria, checks &amp; baseline"]
    ST --> BLD["Build / Produce<br/>Edit working files"]
    BLD --> FIN["finish TASK-ID<br/>Run checks, coverage &amp; drift"]
    FIN -- "Manual criterion needed" --> OBS["observe TASK-ID AC-ID pass|fail<br/>Record real trial + who ran it"]
    OBS --> FIN
    FIN -- "Legitimate requirement change" --> RST["start --restart TASK-ID --reason ...<br/>Archive old baseline permanently"]
    RST --> BLD
    FIN -- "All proof complete" --> DONE["VERIFIED (exit 0)<br/>Task status -> accepted"]
```

What `start` and `finish` protect automatically:
- **Locked requirements:** Repeating `start` preserves the original saved contract so an agent cannot quietly weaken acceptance criteria mid-task. Legitimate contract changes use `start --restart TASK-ID --reason "..."`, which stays visible in every future report.
- **No fake checks:** Sensitive rules pair with known-bad samples (`against:` or mutant scripts) that **must fail** to prove the check can actually detect defects.
- **Honest manual trials:** `observe` records who ran a real trial and what happened. Editing deliverables, governing rules, or declared evidence files automatically marks the observation stale until re-verified.
- **Drift detection:** Changing files owned by a `component` or `process` record without updating or reconciling that record flags drift.

---

## 4. Worked examples

### Example A — Small reversible edit (direct path, no task file)

Suppose a project has `workflow: local` and `always: [guide-clean, guide-links]` covering `guide/*.md`.

1. **Typo fixed in a covered file (`guide/faq.md`):**
   ```sh
   python3 tools/chimera.py finish
   # VERIFIED · project checks (exit 0)
   ```
   No task record, no `start`, no ceremony.
2. **Broken Markdown link introduced (`faq.md` -> `faqs.md`):**
   ```sh
   python3 tools/chimera.py finish
   # FAILED · project checks (exit 1)
   #   always/guide-links: failing (broken link "faqs.md")
   ```
3. **New file added outside configured checks (`marketing/launch.md`):**
   ```sh
   python3 tools/chimera.py finish
   # UNVERIFIED · project checks (exit 1)
   #   no project check covers marketing/launch.md
   ```
   Nothing failed, so Chimera refuses to lie and tells you exactly which file lacks `covers:` or exclusion.

### Example B — Recorded document task with a real-world trial (`T-GUIDE`)

Suppose you are publishing a customer onboarding guide (`standard` rigor) with exact required refund wording and a mandatory newcomer walkthrough (`AC-6`).

1. **Load focused context:** `python3 tools/chimera.py context T-GUIDE` prints only the governing rules, contracts, and the exact 3 playbook sections (`build.md##produce`, `verify.md##review`, `knowledge.md##maintain`).
2. **Lock baseline:** `python3 tools/chimera.py start T-GUIDE` snapshots the requirements, check definitions, and starting files.
3. **Edit & run first finish:** `python3 tools/chimera.py finish T-GUIDE` runs 5 automated built-in checks (`sections`, `phrases`, `links`, `words`, plus a known-bad sample `no-refund.md` that must fail). All 5 pass, and Chimera returns **`UNVERIFIED` (exit 1)** because `AC-6` still needs a real walkthrough.
4. **Record real trial & finish:** After a real person walks through the guide:
   ```sh
   python3 tools/chimera.py observe T-GUIDE AC-6 pass "Newcomer completed setup in 8 minutes" --by sam
   python3 tools/chimera.py finish T-GUIDE
   # VERIFIED (exit 0) -> task status becomes accepted
   ```
5. **Later edit protection:** If someone edits `guide/onboarding.md` afterward, `status T-GUIDE` immediately reports **STALE** and `finish` flips back to **UNVERIFIED** until the observation is repeated on the new revision.

### Example C — Team software & protected GitHub gate (`workflow: github`)

When bypass resistance matters (shared repos or autonomous agents), switch `chimera.yml` to `workflow: github` and copy [chimera-gate.yml](integrations/github/chimera-gate.yml) into `.github/workflows/chimera-gate.yml`.

On every pull request, GitHub Actions checks out the **trusted engine and `chimera.yml` from the base branch** and evaluates the candidate pull request against it:
- **Agent approves its own PR:** `BLOCKED` (self-approval never counts).
- **Agent breaks a rule and commits a forged pass file:** `BLOCKED` (the gate ignores committed evidence and reruns checks itself).
- **Agent weakens an acceptance test:** `BLOCKED` (requires `verifier` approval, and the sensitivity mutant passes instead of failing, proving the test is blind).
- **Agent edits a business rule instead of the code:** `BLOCKED` (requires `product-owner` approval under `authority.intent`).
- **Honest code change reviewed by an independent reviewer (`verifier`):** `PASS`.

---

## 5. What each verdict guarantees

| Verdict | Exit code | What it proves | Common cause | What it does **not** prove |
|---|---|---|---|---|
| **VERIFIED** | `0` | All applicable checks ran and passed, sensitivity checks caught their known defects, changed deliverables are covered, and manual observations are current. | Honest, complete work. | That your test suite itself is exhaustive or that subjective prose is brilliant. |
| **UNVERIFIED** | `1` | Nothing failed, but required proof is missing. | Uncovered file, missing `covers:`, component/process drift, or missing/stale `observe`. | Does not mean your code is broken — it means evidence is incomplete. |
| **FAILED** | `1` | An acceptance criterion, project check, sensitivity check, or observation failed. | Broken behavior, missing required phrase/section, weakened check, or failed trial. | Does not auto-fix the issue; fix the root cause and rerun `finish`. |

---

## 6. Lean context: 12 playbooks & 17 steering principles

Agents load `SKILL.md` first, then open **only** the single branch playbook and `## <leaf>` section the current step needs — never all files at once.

| Branch playbook | Load when |
|---|---|
| [knowledge.md](.agents/skills/chimera/references/knowledge.md) | Entering/resuming, retrieving context, recording decisions, reconciling records |
| [product.md](.agents/skills/chimera/references/product.md) | Value, scope, prioritization, estimates, user experience |
| [design.md](.agents/skills/chimera/references/design.md) | Rules, processes, contracts, state transitions, architecture choices |
| [security.md](.agents/skills/chimera/references/security.md) | Threats, privacy, secrets, dependencies, permissions, compliance |
| [plan.md](.agents/skills/chimera/references/plan.md) | Splitting work, dependencies, acceptance contracts |
| [build.md](.agents/skills/chimera/references/build.md) | Coding, producing documents/deliverables, refactoring, migrating, automating |
| [verify.md](.agents/skills/chimera/references/verify.md) | Automated tests, runtime trials, reviews, formal checks, impact |
| [diagnose.md](.agents/skills/chimera/references/diagnose.md) | Root-cause debugging, benchmarking, 5-point number audit |
| [coordinate.md](.agents/skills/chimera/references/coordinate.md) | Delegating, competing prototypes, unattended runs |
| [deliver.md](.agents/skills/chimera/references/deliver.md) | Integration, releases, rollouts, handovers |
| [operate.md](.agents/skills/chimera/references/operate.md) | Readiness, monitoring, incidents, recovery, postmortems, outcomes |
| [improve.md](.agents/skills/chimera/references/improve.md) | Repeated mistakes, weak tooling, encoding lessons in structure |

### 17 named steering principles ([principles.md](.agents/skills/chimera/references/principles.md))

Use a principle name to steer an agent mid-task in one sentence (for example, *"use Subtract Before You Add"* or *"apply Attack the Premise"*). **Rule:** cite a principle only when it actually changed a non-trivial decision.

- **Scope & design:** Laziness Protocol · Subtract Before You Add · Foundational Thinking · Redesign from First Principles · Attack the Premise · Minimize Reader Load · Experience First · Exhaust the Design Space · Build the Lever
- **Architecture & state:** Model the Domain · Boundary Discipline · Make Operations Idempotent · Separate Before Serializing
- **Verification & improvement:** Prove It Works · Fix Root Causes · Explain the Number · Encode Lessons in Structure

---

## 7. Quick start

Requires **Python 3.10+** and **`PyYAML>=6.0,<7.0`**.

### Verify this repository directly

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/chimera.py doctor
.venv/bin/python tools/chimera.py finish
```

If `PyYAML` is already installed in your `python3`, run `python3 tools/chimera.py ...` directly. On Windows, use `py -3` or `python` if `python3` is unavailable.

### Use Chimera in a new project

1. Copy `.agents/skills/chimera/`, `engine/chimera_engine/`, and `tools/chimera.py` into your project.
2. Initialize a starter policy and cross-agent bridges (choose `software`, `document`, `process`, `research`, or `general`):
   ```sh
   python3 tools/chimera.py init --kind software
   ```
3. Describe your project in `PROJECT.md` and configure real checks (with explicit `covers:` paths) under `checks` and `always` in `chimera.yml`.
4. Run a read-only health check:
   ```sh
   python3 tools/chimera.py doctor
   ```
5. Open the project in Codex, Claude Code, or Antigravity and ask for work.

### Add bridges to an existing Chimera project

Do not run `init --kind` on a project that already has `chimera.yml`. Run:

```sh
python3 tools/chimera.py init --bridges
python3 tools/chimera.py doctor
```

`init --bridges` adds missing `AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`, and `.gitignore` entries without touching `chimera.yml`.

### Optional GitHub protected gate

```sh
python3 tools/chimera.py init --workflow github --kind software   # or --solo YOUR_GITHUB_LOGIN
python3 tools/chimera.py codeowners > .github/CODEOWNERS
```

Copy [integrations/github/chimera-gate.yml](integrations/github/chimera-gate.yml) to `.github/workflows/chimera-gate.yml`, configure branch protection on GitHub, and see the [GitHub guide](.agents/skills/chimera/references/guide.md).

---

[Agent entry point](AGENTS.md) · [CLI commands](.agents/skills/chimera/references/cli.md) · [Steering principles](.agents/skills/chimera/references/principles.md) · [Record model](.agents/skills/chimera/references/records.md) · [Project kinds](.agents/skills/chimera/references/kinds.md)
