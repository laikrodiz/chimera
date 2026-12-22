# Chimera

**Chimera helps your AI coding agent plan, build and verify product changes.** Describe the outcome you want and what must stay the same. Your agent shows you what passed and what still needs work.

[Download 2.3.0](https://github.com/laikrodiz/chimera/releases/download/v2.3.0/chimera-2.3.0.zip) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Verification](#verification) · [Resume work](#resume-work) · [Maintenance](#maintenance) · [Upgrade](#upgrade-an-existing-project)

Chimera pairs an **agent skill** that guides the work with a **Python tool** that runs your checks. Requirements, decisions and evidence stay in your project so a new session can pick up the work. You decide what to ship.

**New in 2.3** · [Test events that arrive out of order](#sequence-checks) · [See when a request is ready to deliver](#verification) · [Resume after approval](#resume-work)

| You want to… | Chimera helps your agent… |
|---|---|
| Build a feature | Define what users can do, split the work into tasks and test the complete experience. |
| Fix a bug | Reproduce the problem, find its cause and add a test that protects the fix. |
| Handle interruptions | Test what happens when an operation repeats, stops early or finishes late. |
| Improve performance | Measure the starting point and compare the result under the same conditions. |
| Write a guide or design a process | Check required content, document exceptions and record feedback from a trial. |
| Research a decision | Connect the recommendation to its sources, method and findings. |

## How it works

After [setup](#quick-start), you can give your agent a request like this one for a music app.

> Add a public playlist page. If I switch playlists while one is loading, keep my latest selection on screen.
>
> Let only the owner download a list of song titles. Keep the songs in order, including repeats. Keep private notes out of the page, the file and the logs.

Your main agent is the **Lead**. It reads the project rules and checks how the app works today. If a product decision is open, the Lead asks you to settle it. Once the outcome is clear, the Lead chooses the tasks and checks.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead answers questions without edits, asks you about open decisions, runs existing checks for small covered changes and prepares a plan for new behavior or risk.">
</picture>

## Routing

A **route** defines what the agent needs to check. The Lead chooses routes from the behavior you request. Chimera adds requirements from project rules and the files each task will change.

A spelling correction can go straight to existing checks. For new behavior, the Lead maps each requirement to a task and a way to test it. Several routes can apply to one request.

- **Product** gives the page and the download separate tasks. A combined check tests them together.
- **Privacy** applies to both tasks. The checks look for private notes in the page, the file and the logs.
- The project’s **security** rule adds rigorous checks to the download. The owner can get the file. Other users cannot.

The page also needs a check for late replies. Each task must supply its own evidence for [rules that apply to its files](docs/upgrade20.md#match-risk-to-the-work).

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="The page and download both check song order, repeats and privacy. Only the page checks late replies. Only the download checks owner access.">
</picture>

## Sequence checks

Open **Morning**, then switch to **Evening**. Evening loads first. When the slower Morning reply arrives, the page must still show Evening.

<picture>
  <source media="(max-width: 600px)" srcset="docs/sequence-mobile.svg">
  <img src="docs/sequence.svg" alt="Morning starts loading first. Evening starts second and finishes first. The test checks that Evening stays visible when Morning finishes late.">
</picture>

A test that opens each playlist separately could pass even if the page switches back. A **sequence check** runs the actions together. It checks the screen immediately after the late reply, before another action can hide the error.

The Lead records the expected behavior in the page task and marks its test with `proves: [sequence]`. Chimera requires a passing command that covers the affected code. The download keeps its own checks. This needs no extra task, library or review stage.

The same technique works for duplicate submissions, interrupted uploads and recovery after a restart. If a project always needs this protection in certain files, [declare it in a rule or policy](docs/upgrade23.md#how-to-enforce-an-existing-rule).

## Parallel work

The Lead gives each useful outcome its own task, with clear instructions, files and checks. Once the Lead defines the song format, each task can use sample songs for its own tests.

The Lead can complete both tasks alone. When parallel work saves time, the Lead can assign each independent task to an **Engineer** in a separate project copy. Tasks that change the same file run in order. Either way, the Lead combines the work and checks the final result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="One Verifier reviews the plan. The page and download can be built in parallel. The Lead checks them together. A different Verifier reviews the result before the final check.">
</picture>

## Verification

Chimera runs your project checks. When independent review applies, a **Verifier** reviews the plan before work begins. A different Verifier tests the finished work against your original request.

For the playlist, the Verifier can try a new order of replies, add a repeated song and a private note, and attempt a download from another account.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-mobile.svg">
  <img src="docs/verification.svg" alt="The original playlist, page and download put Blue in positions one and three. After review, the Lead runs finish for both tasks. Chimera records the verified request.">
</picture>

**After approval, the Lead runs `finish` with every task ID.** Chimera checks the final files together and saves a completion receipt. Delivery requires current evidence for the entire plan, the receipt and a delivery reference. If a file changes after approval, Chimera can require fresh checks and review. [How completion works](docs/upgrade23.md#resume-and-deliver)

| Result | What it means |
|---|---|
| `VERIFIED` | One task or small edit passed its checks. |
| `REQUEST PENDING` | The request still needs work, a required review or the final combined check. |
| `REQUEST VERIFIED` | The final files passed the required checks and reviews. Chimera recorded completion. |

**To check the real application**, include the trial in your request. For example, “I’ll open the download on my phone. Wait for me to confirm the song order.” The Lead records a manual check. The request stays open until you confirm it. Chimera reports recorded live observations separately.

<details>
<summary>Choose when to use independent review</summary>

Set `independent_review` in `chimera.yml`. The default local setting is `auto`.

| Setting | When both reviews apply |
|---|---|
| `auto` | Products, multiple tasks, rigorous work, sensitive or critical changes, incidents, releases and features without a specific implementation path. |
| `"on"` | Every change requires a plan and independent review. |
| `"off"` | Only when explicitly requested with `--review`. |

A sequence check alone does not trigger independent review. Project checks apply with every setting. Your agent application provides the separate sessions for reviewers. If a required review is outstanding, Chimera reports `REQUEST PENDING`.

For software, the Verifier runs independent Python checks in a temporary project copy with local privileges. Run only trusted code.

</details>

### How Chimera verifies a repair

Suppose a playlist download keeps only the first copy of a repeated song. Try this request.

> Fix the download so it keeps every song in order. Check that the release package contains the corrected code.

Chimera tracks two separate questions. Does the download keep both copies? Does the package contain the files you tested?

<picture>
  <source media="(max-width: 600px)" srcset="docs/repair-mobile.svg">
  <img src="docs/repair.svg" alt="The behavior check confirms that restoring the earlier code reproduces the missing repeat. A separate integrity check confirms the package matches the tested files. Both feed the repair report.">
</picture>

For a recorded bug fix, Chimera restores changed files one at a time in temporary copies. It checks that the test identifies the original problem. During each task’s verification run, Chimera can reuse the same successful starting check across files. Your working files stay in place.

## Project documentation

Chimera keeps project knowledge in Markdown files you can read, edit and track in Git. The Lead updates affected records or explains why the current description still applies.

- **Components.** If the download code moves, `doctor` can flag the old path and show files without a component record. Use [component coverage](docs/upgrade20.md#keep-the-component-map-current) to require a mapping before a change can pass.
- **Roadmap.** If the two playlist tasks replace an unplanned proposal, the Lead can link both to the proposal. Once the plan passes validation, Chimera closes the proposal as canceled. Partial work keeps it open.
- **Requirements.** Suppose downloads were once open to everyone. When an owner-only policy replaces the old one, existing links lead to the new policy. The original stays available through `history ID`. The same applies to features, rules and decisions. [How to preserve history](docs/upgrade22.md#keep-the-project-current)

| Where to look | What you will find |
|---|---|
| `PROJECT.md` | Who the product serves, what it does and how to verify it. |
| `knowledge/` | Features, rules, decisions, component descriptions and task records. |
| `chimera.yml` | Project checks, the files they cover and review settings. |
| `.chimera/local/` | Local work history and verification evidence. |

## Resume work

Open the same project in a new conversation. You can ask the next Lead to pick up where you left off.

> Continue the playlist work. Check what changed since verification and tell me what still needs review.

The Lead runs `python3 .chimera/chimera.py status --handoff`. Chimera finds pending requests or the most recent recorded completion. If several requests are open, the Lead can select one with `status TASK-002 --handoff`.

Suppose the previous session ended just after the Verifier approved the result. If the files still match, the next Lead can run `finish TASK-001 TASK-002` to record completion. If the download changed, the Lead checks the revised files and obtains any required approval again.

<picture>
  <source media="(max-width: 600px)" srcset="docs/handoff-mobile.svg">
  <img src="docs/handoff.svg" alt="The handoff distinguishes a missing final check, changed files and a completed request. It tells the Lead which action to take next.">
</picture>

Keep `.chimera/local/` available. A fresh Git clone does not contain this private evidence. Your agent application controls when to open a new session.

For new work after delivery or cancellation, create a new task. [How approval carries over between related tasks](docs/upgrade20.md#when-result-approval-carries-over)

## Maintenance

A project can change faster than its documentation. The Lead can run `doctor` to find missing check scripts, obsolete component paths and open tasks that still need a retired check.

For example, if you move the playlist export code, ask the Lead to check which records still point to the old folder. The Lead can update the component map, identify the affected tasks and verify the new paths. Historical check definitions can stay in `archived_checks` for reference.

Use `doctor --storage` to see how much space local work and evidence take. The report leaves files in place. Check for uncollected Engineer edits before removing any working copies.

### Updates

The shared skill helps agents create and maintain projects. Each project keeps its own copy of Chimera so you can choose when to upgrade it.

<picture>
  <source media="(max-width: 600px)" srcset="docs/updates-mobile.svg">
  <img src="docs/updates.svg" alt="Pinned skips remote updates. Notify announces an available release. Auto can apply a compatible release when work is clear and the managed files are intact. Major upgrades and custom edits need review.">
</picture>

Ask your agent to set a workstation preference with `update --mode pinned`, `update --mode notify` or `update --mode auto`. The default for a managed shared installation is `notify`. Set `updates: pinned` in a project’s `chimera.yml` to keep that project fixed.

Automatic checks run before new records or plans, with a daily cache. An unavailable release service leaves your local tools usable. See the [maintenance guide](docs/upgrade22.md) for offline work, upgrade previews and recovery.

## Quick start

You need Python 3.10 or later and an agent that can read project files and run commands. For parallel work and independent review, use an agent application that supports separate agent sessions. The steps below install Chimera's Python dependency in a separate environment.

If your agent already has the Chimera skill installed, ask it to set up a new project with Chimera 2.3.0 and run `doctor`. Once setup passes, go to [step 3](#3-connect-your-project-checks). If the project already uses Chimera, follow the [upgrade instructions](#upgrade-an-existing-project).

### 1. Download Chimera

Download the [2.3.0 ZIP](https://github.com/laikrodiz/chimera/releases/download/v2.3.0/chimera-2.3.0.zip) from the [release page](https://github.com/laikrodiz/chimera/releases/tag/v2.3.0). On macOS or Linux, run these commands in the download directory.

```sh
python3 -m zipfile -e chimera-2.3.0.zip chimera-2.3.0
PACKAGE="$PWD/chimera-2.3.0/chimera"
python3 -m venv chimera-2.3.0/.venv
. chimera-2.3.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
```

To make the skill available to agents that read `~/.agents/skills`, you can also run `python3 "$PACKAGE/tools/chimera.py" update --install`. The shared skill and the project copy have separate versions.

### 2. Add Chimera to your project

Replace the example path with your project directory. Keep the environment active when running the agent. For other project types, replace `software` with `document`, `process`, `research` or `general`.

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

### 3. Connect your project checks

Open the project in your agent application. Ask the agent to help with setup.

> Follow AGENTS.md. Help me describe this project in PROJECT.md. Find the existing project checks, configure them in chimera.yml and run them. Show me what they cover.

<details>
<summary>Example configuration for Python unit tests</summary>

If your tests live in `tests/`, replace the starter `checks` and `always` entries in `chimera.yml` with the following.

```yaml
checks:
  unit-tests:
    command: [python3, -m, unittest, discover, -s, tests]
    covers: ["src/**", "tests/**"]
always: [unit-tests]
```

Confirm that the command discovers and runs your tests. Adjust `covers` to match the files they exercise.

</details>

### 4. Make your first request

Choose a real change. State the outcome, any constraints and how you want the agent to demonstrate the result.

> Use Chimera to add search to the song list. Keep the current sort order. Show me what happens if I change the search before the first reply arrives. Then clear the search and check that all songs return.

## Upgrade an existing project

Finish open work first. Keep a backup of the project and its private evidence. If you already use 2.2, your existing project settings and task records still work. [Read the 2.3 changes](docs/upgrade23.md).

Use [step 1](#1-download-chimera) to set `PACKAGE` to the new release. From the project root, preview the changes.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

If the preview reports custom edits, preserve them before you continue. Once the preview matches your intent, apply the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Expect `2.3.0`. Keep the runtime and `.chimera/install.json` in Git. Review any warnings before starting new work. The installer preserves project settings and knowledge records. See [upgrade and recovery instructions](docs/upgrade22.md#preserve-custom-work).

If you use an older 1.x project, also read the [2.0 migration notes](docs/upgrade20.md) and [1.9 regression requirements](docs/upgrade19.md). The archived experimental 2.x and 3.x builds use different formats. Keep those installations separate.

## Guides

- [2.4 source preview and upgrade notes](docs/upgrade24.md) · [Engineering and validation report](docs/validation24.md)
- [Chimera 2.3 and sequence checks](docs/upgrade23.md) · [Validation, instruction sizes and limits](docs/validation23.md)
- [Chimera 2.2 validation and limitations](docs/validation22.md) and [maintenance guide](docs/upgrade22.md)
- [Software regression checks](.agents/skills/chimera/references/cli.md#software-regression-checks) and [1.9 upgrade notes](docs/upgrade19.md)
- [Project types](.agents/skills/chimera/references/kinds.md) and [record types](.agents/skills/chimera/references/records.md)
- [Routing](.agents/skills/chimera/references/routing.md#common-routes) and [coordinating multiple agents](.agents/skills/chimera/references/coordinate.md#delegate)
- [Command reference](.agents/skills/chimera/references/cli.md) and [engineering principles](.agents/skills/chimera/references/principles.md)
- [GitHub branch protection](.agents/skills/chimera/references/guide.md) and [gate workflow](integrations/github/chimera-gate.yml). For a new GitHub project, add `--workflow github` to the install command.
