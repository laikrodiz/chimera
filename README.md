# Chimera

**Give your coding agent a product request. Get a working change, a record of the decisions, and evidence for each requirement.**

[Quick start](#quick-start) · [How it works](#how-it-works) · [Routing](#routing) · [Parallel checks](#parallel-checks) · [Upgrade to 2.4.1](#upgrade-an-existing-project) · [Download main](https://github.com/laikrodiz/chimera/archive/refs/heads/main.zip)

Chimera pairs an **agent skill** with a **Python verification tool**. The skill guides your agent through the work. The tool runs your project’s checks and records which requirements passed, which still need review, and what changed since the last run.

Use it with a single coding agent or a team. A small edit can go straight to your existing checks. A product change can span several tasks, independent reviews and multiple sessions. The project keeps the requirements and decisions in readable Markdown.

**New in 2.4.1** · Chimera checks for missing evidence before it starts a long test run. Independent local checks can run together. Upgrade previews flag documentation that needs attention. [See the changes](docs/upgrade241.md)

## Quick start

If your agent already has the Chimera skill, open your project and ask it to set up the workflow.

> Use Chimera for this project. Check the installed version, read the project instructions and find the existing tests. Help me describe the product in PROJECT.md. Connect the checks in chimera.yml and show me what they cover.

If the project already contains `chimera.yml`, use the [upgrade instructions](#upgrade-an-existing-project). For a new installation, follow [Install from source](#install-from-source).

Then describe a change in terms of what the user should experience. Here is one request for a music app.

> Add a public playlist page. If I switch playlists while one is loading, keep my latest selection on screen.
>
> Let only the owner download a list of song titles. Keep the songs in order, including repeats. Keep private notes out of the page, the file and the logs.

## How it works

The **Lead** is the agent you talk to. It reads your project’s rules, checks the current behavior and asks you to resolve open product decisions. For planned work, it connects each requirement to a task and a way to verify the result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead answers questions without edits, asks you about open decisions, runs existing checks for small covered changes and prepares a plan for new behavior or risk.">
</picture>

| Your request | What happens |
|---|---|
| Explain how the player works | The Lead investigates and answers without editing files. |
| Correct a label covered by an existing check | The Lead makes the edit and runs the project checks. |
| Add the public page and owner download | The Lead defines two outcomes and a check that exercises them together. |
| Repair a download that loses repeated songs | The Lead reproduces the defect and tests whether the new check catches the old behavior. |

The same workflow supports [documents, processes and research](.agents/skills/chimera/references/kinds.md). A check can validate a file, run a program or require a named person to confirm an observation.

## Routing

A **route** defines what evidence a change needs. The Lead selects the routes that match your request. Chimera adds requirements from project rules and affected paths. Routes combine, so one request can have several obligations.

In the playlist example, both tasks must preserve song order, retain repeats and exclude private notes. Only the page has to handle late replies. The download has an extra access rule. Its tests must show that the owner can download the file and another user cannot.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="The page and download both check song order, repeats and privacy. Only the page checks late replies. Only the download checks owner access.">
</picture>

A check on one task cannot satisfy a rule that requires evidence on another. For an automated check of a critical rule, the plan must also identify a known defect that the check can detect. [Routes and evidence](.agents/skills/chimera/references/routing.md#common-routes)

### Sequence checks

Open **Morning**, then switch to **Evening**. Evening loads first. When the slower Morning reply arrives, the page must still show Evening.

<picture>
  <source media="(max-width: 600px)" srcset="docs/sequence-mobile.svg">
  <img src="docs/sequence.svg" alt="Morning starts loading first. Evening starts second and finishes first. The test checks that Evening stays visible when Morning finishes late.">
</picture>

A test that opens each playlist separately could miss this problem. A sequence check runs the actions together and checks the screen immediately after the late reply. The same technique works for duplicate submissions, interrupted uploads and recovery after a restart.

The Lead marks the affected criterion with `proves: [sequence]`. For software, Chimera requires a passing command that covers the affected code. [How to require a sequence check](docs/upgrade23.md#how-to-enforce-an-existing-rule)

## Parallel work

Chimera separates two decisions. **Who builds the change?** **Which tests can run at the same time?** You can use parallel tests even when one agent does all the work.

### Engineers

The Lead gives each outcome its own task, files, dependencies and checks. Once the song format is clear, the page and the download can each be tested with sample songs.

The Lead can build both tasks in order. When working concurrently saves time, it can assign independent tasks to **Engineers** in separate project copies. Tasks that change the same file run in order. The Lead combines the work and verifies the result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="One Verifier reviews the plan. The page and download can be built in parallel. The Lead checks them together. A different Verifier reviews the result before the final check.">
</picture>

### Parallel checks

A test worker is a local process. It needs no additional AI session. In `chimera.yml`, mark adjacent independent commands with `parallel_safe: true`. The default limit is four workers. Set `check_workers: 1` to run commands in the declared order.

<details>
<summary>Example with two independent tests and one combined check</summary>

For a Python project with these test directories, the page and download tests can overlap. The combined check waits for both. Adjust the commands and file coverage to match your project.

```yaml
check_workers: 4
checks:
  page:
    command: [python3, -m, unittest, discover, -s, tests/page]
    covers: ["src/page/**"]
    parallel_safe: true
  download:
    command: [python3, -m, unittest, discover, -s, tests/download]
    covers: ["src/download/**"]
    parallel_safe: true
  combined:
    command: [python3, -m, unittest, discover, -s, tests/integration]
    covers: ["src/page/**", "src/download/**"]
always: [page, download, combined]
```

Chimera schedules whole commands. Use your test runner to split a single large suite. The local worker limit accepts 1 through 8. Previous durations help Chimera start longer checks early. Unmarked commands, built-in checks and checks against known defects run separately.

</details>

Your project decides which commands are independent. Keep timing measurements and checks that share a database, output folder, port or graphics device in sequence. [Worker limits and isolation](docs/upgrade241.md#choose-independent-checks)

## Verification

Before running a planned set of checks, Chimera looks for blockers across all named tasks. For example, if the download changes a documented rule, the Lead must update the description or explain why it still applies. Chimera reports missing evidence before it spends time running the suite.

When independent review applies, one **Verifier** reviews the plan before implementation. A different Verifier checks the combined result against your request. For the playlist, the Verifier can try new songs, change the reply order and attempt a download from another account.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-mobile.svg">
  <img src="docs/verification.svg" alt="The original playlist, page and download put Blue in positions one and three. After review, the Lead runs finish for both tasks. Chimera records the verified request.">
</picture>

After approval, the Lead runs `finish` with every task ID. Chimera runs the required checks again on the final files. Long commands report elapsed time and their time limits every 30 seconds. A check that recovers on unchanged recorded inputs gets an instability warning.

| Result | What you know |
|---|---|
| `VERIFIED` | One task or a small edit passed its checks. |
| `REQUEST PENDING` | The request still needs work, review or the final combined check. |
| `REQUEST VERIFIED` | The full request passed the required checks and reviews. Chimera saved a completion receipt. |

**Verification and delivery are separate.** A verified request is ready for your delivery decision. Delivery requires current evidence and a reference such as a release version. If you want a real device trial, include it in your request. The Lead records the observation separately.

<details>
<summary>Choose when to require independent review</summary>

Set `independent_review` in `chimera.yml`. Your agent application must support separate sessions for independent reviews and parallel Engineers.

| Setting | When both reviews apply |
|---|---|
| `auto` (default) | Products, multiple tasks, rigorous work, sensitive or critical changes, incidents, releases and features without a specific implementation path. |
| `"on"` | Every change needs a plan and independent review. |
| `"off"` | Only when explicitly requested with `--review`. |

A sequence check alone does not trigger independent review. Project checks apply with every setting. [Review rules](.agents/skills/chimera/references/cli.md#review-selection)

</details>

**Run only trusted code.** Local commands use your operating system privileges. The temporary copies used for independent tests do not isolate the filesystem or network. A passing result covers the checks and observations you configured.

### How Chimera verifies a repair

Suppose a playlist download keeps only the first copy of a repeated song. You also want to know whether the release package contains the corrected code. These are separate checks.

<picture>
  <source media="(max-width: 600px)" srcset="docs/repair-mobile.svg">
  <img src="docs/repair.svg" alt="The behavior check confirms that restoring the earlier code reproduces the missing repeat. A separate integrity check confirms the package matches the tested files. Both feed the repair report.">
</picture>

For a recorded software repair, Chimera restores changed files one at a time in temporary copies. It checks that the regression test detects the original defect. Your working files stay in place. [Regression and package checks](.agents/skills/chimera/references/cli.md#software-regression-checks)

## Project documentation

The Lead updates the affected records alongside the work. A new session can recover the product rules, decisions and reasons behind a change.

| Location | What it contains |
|---|---|
| `PROJECT.md` | Who the product serves, what it does and how to verify it. |
| `knowledge/` | Features, rules, decisions, component descriptions and tasks. |
| `chimera.yml` | Project checks, file coverage, review settings and environment inputs. |
| `.chimera/local/` | Private work history, observations and verification evidence. |

If a new instruction changes the current result, the Lead amends the request and retains the other obligations. If you approve a rule for a future edition, the Lead records its wording, authority and effective conditions separately. The current task keeps its original scope. [How project history works](docs/upgrade22.md#keep-the-project-current)

## Resume work

Open the same project in a new conversation and ask the Lead to continue.

> Continue the playlist work. Check what changed since verification and tell me what still needs review.

The Lead runs `python3 .chimera/chimera.py status --handoff`. If several requests are open, it can select one with `status TASK-002 --handoff`.

<picture>
  <source media="(max-width: 600px)" srcset="docs/handoff-mobile.svg">
  <img src="docs/handoff.svg" alt="The handoff distinguishes a missing final check, changed files and a completed request. It tells the Lead which action to take next.">
</picture>

Keep `.chimera/local/` available. A fresh Git clone does not contain this private evidence. Changes to recorded files, interpreters, dependencies or declared tool versions can require fresh verification. Status reads saved information without running configured version commands. [Environment checks and limits](docs/upgrade24.md)

## Maintenance

Run `python3 .chimera/chimera.py doctor` to check the installation, task records, scripts and component map. If a recorded change removes the last file at a component path, correct or remove that mapping. A migration scan flags gaps and leaves the business records for the Lead to review.

Use `doctor --storage` to inspect local evidence and working copies. Check for uncollected edits before removing any files.

### Updates

The shared skill helps agents create and maintain projects. Each project keeps its own copy of Chimera. Updating the shared skill leaves existing projects on their installed versions.

<picture>
  <source media="(max-width: 600px)" srcset="docs/updates-mobile.svg">
  <img src="docs/updates.svg" alt="Pinned skips remote updates. Notify announces an available release. Auto can apply a compatible release when work is clear and the managed files are intact. Major upgrades and custom edits need review.">
</picture>

Set a workstation preference with `update --mode pinned`, `update --mode notify` or `update --mode auto`. The default is `notify`. Set `updates: pinned` in a project’s `chimera.yml` to keep that project fixed. Automatic checks use published releases. [Updates and recovery](docs/upgrade22.md)

## Install from source

You need Python 3.10 or later and an agent that can read project files and run commands. The following commands use macOS or Linux.

### 1. Download Chimera

[Download the main branch ZIP](https://github.com/laikrodiz/chimera/archive/refs/heads/main.zip). In the download directory, extract the package and install its Python dependency in a virtual environment.

```sh
python3 -m zipfile -e chimera-main.zip chimera-source
PACKAGE="$PWD/chimera-source/chimera-main"
python3 -m venv chimera-source/.venv
. chimera-source/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
python3 "$PACKAGE/tools/chimera.py" --version
```

This README describes **2.4.1**. The `main` download follows the current branch. To install the shared skill for agents that read `~/.agents/skills`, run the following command.

```sh
python3 "$PACKAGE/tools/chimera.py" update --install
```

### 2. Add Chimera to a project

For an existing Chimera installation, use the [upgrade procedure](#upgrade-an-existing-project). Otherwise, replace the example path with your project directory.

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

Keep the environment active when running the agent. You can also use `document`, `process`, `research` or `general` as the project type.

### 3. Connect your project checks

Use the [setup request](#quick-start) to describe the product and configure the checks. Confirm that each command discovers real tests and that `covers` matches the files it exercises. A software project needs a working test command before Chimera can verify code changes.

### 4. Make your first request

> Use Chimera to add search to the song list. Keep the current sort order. Show me what happens if I change the search before the first reply arrives. Then clear the search and check that all songs return.

## Upgrade an existing project

Finish pending work and back up the project and its private evidence. Use [step 1](#1-download-chimera) to set `PACKAGE`. From the project root, preview the changes.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

Review any documentation findings. Preserve custom edits before you continue. When the preview matches your intent, apply the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

The installer preserves project settings and knowledge records. Keep the runtime and `.chimera/install.json` in Git. Review the [2.4.1 upgrade guide](docs/upgrade241.md) for existing projects and the [2.0 migration notes](docs/upgrade20.md) for older 1.x installations.

## Guides

- [2.4.1 verification and model trials](docs/validation241.md) · [2.4 environment verification](docs/validation24.md)
- [Project types](.agents/skills/chimera/references/kinds.md) · [Record types](.agents/skills/chimera/references/records.md)
- [Routing](.agents/skills/chimera/references/routing.md#common-routes) · [Coordinating agents](.agents/skills/chimera/references/coordinate.md#delegate)
- [Command reference](.agents/skills/chimera/references/cli.md) · [Engineering principles](.agents/skills/chimera/references/principles.md)
- [GitHub branch protection](.agents/skills/chimera/references/guide.md) · [Gate workflow](integrations/github/chimera-gate.yml). Use `--workflow github` for a new project with protected-branch checks.
