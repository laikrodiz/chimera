# Chimera

**Chimera helps your AI coding agent plan, build and verify product changes.** It keeps requirements, decisions and checks in your project so you can resume work in a new session.

[Download 2.2.0](https://github.com/laikrodiz/chimera/releases/download/v2.2.0/chimera-2.2.0.zip) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Verification](#verification) · [Resume work](#resume-work) · [Maintenance](#maintenance) · [Upgrade](#upgrade-an-existing-project)

Describe what you want to change and what must stay the same. Your agent records the requirements, tests the result and shows you the evidence. You decide what to ship.

**New in 2.2** · [Resume without a task ID](#resume-work) · [Check project health](#maintenance) · [Choose an update policy](#updates)

| You want to… | Chimera helps your agent… |
|---|---|
| Build a feature | Define what users can do, split the work into tasks and test the complete experience. |
| Fix a bug | Reproduce the problem, find its cause and add a test that protects the fix. |
| Improve performance | Measure the starting point and compare the result under the same conditions. |
| Write a guide or design a process | Check required content, document exceptions and record feedback from a trial. |
| Research a decision | Connect the recommendation to its sources, method and findings. |

## How it works

After [setup](#quick-start), describe a change in plain language. Imagine you’re building a music app.

> Add a public playlist page. Let only the playlist owner download a list of song titles. Keep the songs in order, including repeats. Keep private notes out of the page, the file and the logs.

Your main agent is the **Lead**. It reads the project rules and checks how the app works today. If a product choice is open, the Lead asks you to decide. Once the outcome is clear, the Lead decides how to split the work and how to check it.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead answers questions without edits, asks you about open decisions, runs existing checks for small covered changes and prepares a plan for new behavior or risk.">
</picture>

## Routing

A **route** defines what the agent needs to check. The Lead chooses routes based on your request. Chimera can add requirements based on the files involved and the project's recorded rules.

A small, reversible edit such as a spelling correction can go straight to existing checks. New behavior needs a plan. The Lead connects each requirement to a task and a way to check it, including anything you want to keep unchanged.

For the playlist, the **product** route requires separate checks for the page and the download, plus a check that they work together. **Privacy** applies to both tasks. **Security** adds an access check to the download. The owner can download the list. Other users cannot.

Chimera can apply extra checks to individual tasks through [project risk rules](docs/upgrade20.md#match-risk-to-the-work). Each affected task must provide its own evidence. A project-wide rule still applies across its full scope.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="Both playlist tasks check order and privacy. Only the download needs rigorous access checks. The whole request receives independent plan and result reviews.">
</picture>

## Parallel work

The Lead gives each useful outcome its own task, with clear instructions, files and checks. Once the Lead defines the song format, each task can use sample songs for its own tests.

The Lead can complete both tasks alone. When parallel work saves time, the Lead can assign each independent task to an **Engineer** in a separate project copy. Tasks that change the same file run in order. Either way, the Lead combines the work and checks the final result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="After plan review, one task builds the playlist page and another builds the download. The Lead checks both together. A different Verifier reviews the finished work.">
</picture>

## Verification

Chimera runs the checks you configure for your project. When independent review applies, a **Verifier** reviews the plan before work begins. A different Verifier tests the finished work against your original request.

The Verifier tries a playlist with a repeated song and a private note. The page and the owner’s download must preserve both copies in the right positions. The Verifier also tries the download from another account.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-mobile.svg">
  <img src="docs/verification.svg" alt="The original playlist, public page and download all show Blue, Echo, Blue, Rain. The privacy checks and independent review pass. Chimera verifies the complete request.">
</picture>

The Lead checks the page and the download together after approval. Marking the page delivered keeps the download’s approval valid. Changing the code, an input used by a check or the delivery reference can require a fresh review. [What affects approval](docs/upgrade20.md#when-result-approval-carries-over)

| Result | What it means |
|---|---|
| `VERIFIED` | One task or small edit passed its checks. |
| `REQUEST PENDING` | The request still needs work, a combined check or a required review. |
| `REQUEST VERIFIED` | All required checks and approvals apply to the final files. |

**Need to check the real application?** Say so in your request. For example, “I’ll open the download on my phone. Wait for me to confirm the song order.” The Lead records that as a manual check. The request stays open until you confirm it. Chimera identifies recorded live observations in the final report.

<details>
<summary>Choose when to use independent review</summary>

Set `independent_review` in `chimera.yml`. The default local setting is `auto`.

| Setting | When both reviews apply |
|---|---|
| `auto` | Products, multiple tasks, rigorous work, sensitive or critical changes, incidents, releases and features without a specific implementation path. |
| `"on"` | Every change requires a plan and independent review. |
| `"off"` | Only when explicitly requested with `--review`. |

Project checks apply with every setting. Your agent application provides the separate sessions for reviewers. If a required review is outstanding, Chimera reports `REQUEST PENDING`.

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

<picture>
  <source media="(max-width: 600px)" srcset="docs/handoff-mobile.svg">
  <img src="docs/handoff.svg" alt="The Lead checks the playlist request. With current evidence, it can report the verified result. A file edited after verification needs new checks and any required review.">
</picture>

Keep `.chimera/local/` available. A fresh Git clone does not contain this private evidence. Your agent application controls when to open a new session.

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

If your agent already has the Chimera skill installed, ask it to set up a new project with Chimera 2.2.0 and run `doctor`. Once setup passes, go to [step 3](#3-connect-your-project-checks). If the project already uses Chimera, follow the [upgrade instructions](#upgrade-an-existing-project).

### 1. Download Chimera

Download the [2.2.0 ZIP](https://github.com/laikrodiz/chimera/releases/download/v2.2.0/chimera-2.2.0.zip). On macOS or Linux, run these commands in the download directory.

```sh
python3 -m zipfile -e chimera-2.2.0.zip chimera-2.2.0
PACKAGE="$PWD/chimera-2.2.0/chimera"
python3 -m venv chimera-2.2.0/.venv
. chimera-2.2.0/.venv/bin/activate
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

> Use Chimera to add a search field to the existing list. Keep the current sort order. Show me the results for a partial match, no matches and an empty search.

## Upgrade an existing project

Finish open work first. Keep a backup of the project and its private evidence. Use [step 1](#1-download-chimera) to set `PACKAGE` to the new release. From the project root, preview the changes.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

If the preview reports custom edits, preserve them before you continue. Once the preview matches your intent, apply the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Expect `2.2.0`. Keep the runtime and `.chimera/install.json` in Git. Review any warnings before starting new work. The installer preserves project settings and knowledge records. See [upgrade and recovery instructions](docs/upgrade22.md#preserve-custom-work).

If you use an older 1.x project, also read the [2.0 migration notes](docs/upgrade20.md) and [1.9 regression requirements](docs/upgrade19.md). The archived experimental 2.x and 3.x builds use different formats. Keep those installations separate.

## Guides

- [Chimera 2.2 validation and limitations](docs/validation22.md) and [maintenance guide](docs/upgrade22.md)
- [Software regression checks](.agents/skills/chimera/references/cli.md#software-regression-checks) and [1.9 upgrade notes](docs/upgrade19.md)
- [Project types](.agents/skills/chimera/references/kinds.md) and [record types](.agents/skills/chimera/references/records.md)
- [Routing](.agents/skills/chimera/references/routing.md#common-routes) and [coordinating multiple agents](.agents/skills/chimera/references/coordinate.md#delegate)
- [Command reference](.agents/skills/chimera/references/cli.md) and [engineering principles](.agents/skills/chimera/references/principles.md)
- [GitHub branch protection](.agents/skills/chimera/references/guide.md) and [gate workflow](integrations/github/chimera-gate.yml). For a new GitHub project, add `--workflow github` to the install command.
