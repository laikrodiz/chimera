# Chimera

**Give a coding agent a product request. Keep the requirements, decisions and evidence as the work changes.**

[Download 2.6.0](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/chimera-2.6.0.zip) · [Install](#install-chimera) · [Upgrade](#upgrade-an-existing-project) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v2.6.0)

Chimera pairs an **agent skill** with a **Python verification tool**. The agent plans the work, chooses an implementation and maintains your project documentation. The tool runs your checks, records the evidence and tells you which requirements still need work or review.

You can use one agent or a team. A small edit can go straight to existing checks. A larger request can span several tasks and sessions. The project keeps its knowledge in Markdown so you can read it, version it and continue with another agent.

**New in 2.6** · [Change a requirement mid-project](#change-a-requirement). Preview the impact, keep independent work in progress and verify the revised result. Existing tasks keep their IDs and files.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Routing](#routing) · [Parallel work](#parallel-work) · [Verification](#verification) · [Project documentation](#project-documentation)

## Quick start

If the shared skill is available, open a project and ask your agent to set it up.

> Use Chimera for this project. Check the installed version, read the project instructions and find the existing tests. Help me describe the product in PROJECT.md. Connect the checks in chimera.yml and show me what they cover.

For a new installation, [download and install Chimera](#install-chimera). If the project already contains `chimera.yml`, [upgrade the project](#upgrade-an-existing-project).

Then describe what the user should experience. We’ll use this music app request throughout the guide.

> Add a public playlist page. Keep the songs in playlist order, including repeats. If I switch playlists while one is loading, keep my latest selection on screen.
>
> Let me download the song titles in playlist order. Keep repeated songs in the file.
>
> Only the owner may download the file. Keep private notes out of the page, file and logs.

## How it works

The **Lead** is the agent you talk to. It checks the current behavior, reads the relevant project rules and asks you to resolve open product decisions. For authorized work, it chooses the smallest workflow that covers the request.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead answers questions without edits, asks about open decisions, runs existing checks for small changes, plans new behavior and previews corrections to existing work.">
</picture>

The page and download can fail independently, so the Lead gives each its own task. A combined check tests them together. The same split applies when one agent does all the work.

The Lead can submit the full request, tasks and checks in one command. Chimera assigns IDs, creates task records and checks that every request line has an acceptance criterion.

If the plan needs independent review, a fresh agent called a **Verifier** checks it before implementation. Within the approved scope, the Lead can try a small working version early and refine the design.

Chimera also supports [documents, processes and research](.agents/skills/chimera/references/kinds.md). Evidence can come from a file check, a test command or an observation by a named person.

## Routing

A **route** defines what evidence a change needs. The Lead selects all routes that apply. Chimera adds requirements from linked records, file paths and declared actions or resources. A rule for `playlist-export` can follow the download even if its code moves to a different folder.

In our example, both tasks must keep repeats and exclude private notes. The page also needs a test for late replies. The download needs access checks for both the owner and another user.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="Both tasks preserve playlist order and repeats and exclude private notes. The page handles late replies. The download must allow the owner and deny other users.">
</picture>

A passing page test cannot satisfy an access rule on the download. For a critical rule, each automated check needs a test that shows it can catch a known defect. [Routes and evidence](.agents/skills/chimera/references/routing.md#common-routes)

### Sequence checks

Open **Morning**, then switch to **Evening**. Evening loads first. When the slower Morning reply arrives, the page must still show Evening.

<picture>
  <source media="(max-width: 600px)" srcset="docs/sequence-mobile.svg">
  <img src="docs/sequence.svg" alt="Morning starts first and finishes last. The test checks that Evening stays visible after the late reply.">
</picture>

Testing each playlist separately could miss this problem. A sequence check exercises the actions together and checks the result at the moment it could go wrong. This also works for duplicate submissions, interrupted uploads and recovery after a restart.

The Lead marks the affected criterion with `proves: [sequence]`. For software, Chimera requires a passing command that covers the affected code. [How to require a sequence check](docs/upgrade23.md#how-to-enforce-an-existing-rule)

## Parallel work

Chimera separates **who builds the change** from **which checks can run together**. One agent can use parallel tests.

### Engineers

When parallel work saves time, the Lead can assign independent tasks to **Engineers** in isolated project copies. Each Engineer gets a task ID, the files they can edit, the relevant rules and the checks to run. The Lead coordinates shared interfaces and combines the results.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="After plan approval, separate Engineers can build the page and download. The Lead checks the outputs together and a different Verifier reviews the result.">
</picture>

Tasks that edit the same file run in order. With rolling work, the Lead can collect one completed task and start dependent work while other Engineers continue. [How to coordinate agents](.agents/skills/chimera/references/coordinate.md#delegate)

### Parallel checks

A test worker is a local process. It needs no additional AI session. In `chimera.yml`, mark independent commands with `parallel_safe: true`. The default limit is four workers. Set `check_workers: 1` to run the commands in order.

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

Chimera schedules whole commands. Use your test runner to split a single large suite. The local worker limit accepts 1 through 8. Only adjacent eligible commands in the same phase can overlap. Unmarked commands, built-in checks and checks against known defects run separately.

</details>

Keep timing measurements and checks that share a database, output folder, port or device in sequence. [Worker limits and isolation](docs/upgrade241.md#choose-independent-checks)

## Change a requirement

While the two tasks are in progress, you change how the download should look.

> Sort the downloaded titles alphabetically. Keep all duplicates. Leave the page in playlist order. Keep the access and privacy rules.

The Lead previews the amendment before pausing any Engineers. If the two tasks are independent, the page Engineer can keep working. The download keeps its task ID and files while the Lead revises the expected result.

<picture>
  <source media="(max-width: 600px)" srcset="docs/amendment-mobile.svg">
  <img src="docs/amendment.svg" alt="The page keeps Blue, Echo, Blue, Rain. The amended download sorts to Blue, Blue, Echo, Rain. Both still keep repeats and exclude private notes.">
</picture>

| Preview | What happens |
|---|---|
| **Keep** | Independent work continues. Evidence stays valid if its inputs still match. |
| **Revise** | The Lead changes the affected requirements and checks under the same task ID. |
| **Recheck** | Related work needs fresh evidence. For example, both tasks might use a shared ordering function. |
| **Add** | A new independent outcome gets its own task and check. |

Chimera follows declared dependencies, file ownership, shared resources and check coverage. The Lead must also check for connections missing from the records. The preview runs no tests.

The amendment records the reason and the original request. Previous approval applies only to the earlier plan. The Lead obtains any required fresh reviews and checks the full request on the final files. [Preview and apply an amendment](docs/upgrade26.md#preview-a-correction)

## Verification

During development, `check TASK-002` can test the download on its own. The result is **provisional**. It leaves the task open and preserves pending reviews and live trials.

When the work is ready, the Lead runs `finish` with all task IDs. Chimera checks for missing evidence across the request before starting expensive commands.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-mobile.svg">
  <img src="docs/verification.svg" alt="A focused check gives provisional feedback. In this reviewed request, the Lead checks both tasks, a fresh Verifier tests the result, and a final combined run records completion.">
</picture>

When independent review applies, one **Verifier** reviews the plan before implementation. A different Verifier checks the combined result against your request. For the playlist, the Verifier can try new songs, change the reply order and attempt a download from another account. After approval, the Lead runs `finish` again on the final files.

| Result | What you know |
|---|---|
| `VERIFIED` | One task or a small edit passed its checks. |
| `REQUEST PENDING` | The request still needs work, review or the final combined check. |
| `REQUEST VERIFIED` | The full request passed the required checks and reviews. Chimera saved a completion receipt. |

Long checks report elapsed time and their time limits every 30 seconds. A check that recovers on unchanged recorded inputs gets an instability warning.

**You decide when to deliver.** Delivery requires current evidence and a reference such as a release version. If you need a real device trial, include it in the request. The Lead records the observation separately.

<details>
<summary>Choose when to require independent review</summary>

Set `independent_review` in `chimera.yml`. Your agent application must support separate sessions for independent reviews and parallel Engineers.

| Setting | When both reviews apply |
|---|---|
| `auto` (default) | Products, multiple tasks, rigorous work, sensitive or critical changes, incidents, releases and features without a specific implementation path. |
| `"on"` | Every change needs a plan and independent review. |
| `"off"` | Disables automatic review for new plans. Use `--review` to require both reviews. |

A sequence check alone does not trigger review. An amendment retains earlier review requirements. Changed governing records or an explicitly revised test can require fresh independent review even with automatic selection off. [Review rules](.agents/skills/chimera/references/cli.md#review-selection)

</details>

**Run only trusted code.** Local commands use your operating system privileges. Temporary copies do not isolate the filesystem or network. A passing result covers the checks and observations you configured.

### How Chimera verifies a repair

Suppose a download loses the second copy of a song. You also want to know whether the release package contains the corrected code. These are separate checks.

<picture>
  <source media="(max-width: 600px)" srcset="docs/repair-mobile.svg">
  <img src="docs/repair.svg" alt="A behavior test catches the missing repeat when earlier code is restored. A separate integrity check detects a package that differs from the tested code.">
</picture>

For a recorded software repair, Chimera restores changed files one at a time in temporary copies. It checks that the regression test detects the original defect. Your working files stay in place. [Regression and package checks](.agents/skills/chimera/references/cli.md#software-regression-checks)

## Project documentation

The Lead updates the affected records alongside the work. When an existing description remains accurate, the Lead records a specific reason. A new session can recover the product rules, decisions and reasons behind a change.

| Location | What it contains |
|---|---|
| `PROJECT.md` | Who the product serves, what it does and how to verify it. |
| `knowledge/` | Features, rules, decisions, component descriptions and tasks. |
| `chimera.yml` | Project checks, file coverage, review settings and environment inputs. |
| `.chimera/local/` | Private work history, observations, archived amendments and verification evidence. |

If you approve a rule for a future edition, the Lead records its wording, authority and effective conditions separately. The current task keeps its original scope. [How project history works](docs/upgrade22.md#keep-the-project-current)

## Resume work

Open the same project in a new conversation and ask the Lead to continue.

> Continue the playlist work. Check what changed since verification and tell me what still needs review.

For a known task, the Lead can go straight to `python3 .chimera/chimera.py status TASK-002 --handoff`. Otherwise, `status --handoff` finds pending requests or the most recent completion.

<picture>
  <source media="(max-width: 600px)" srcset="docs/handoff-mobile.svg">
  <img src="docs/handoff.svg" alt="The handoff identifies a pending plan review, changed files, a missing final check or current evidence. It shows the next action.">
</picture>

Keep `.chimera/local/` available. A fresh Git clone does not contain this private evidence. Changes to recorded files, interpreters, dependencies or declared tools can require fresh verification. Status reads saved information without running configured version commands. [Environment checks and limits](docs/upgrade24.md)

## Maintenance

Run `python3 .chimera/chimera.py doctor` to check the installation, task records, scripts and component map. Upgrade previews flag documentation that needs attention. Use `doctor --storage` to inspect local evidence and working copies. Check for uncollected edits before removing files.

### Updates

The shared skill helps agents create and maintain projects. Each project keeps its own copy of Chimera. Updating the shared skill leaves existing projects on their installed versions.

<picture>
  <source media="(max-width: 600px)" srcset="docs/updates-mobile.svg">
  <img src="docs/updates.svg" alt="Pinned keeps the current version. Notify announces a release. Auto applies eligible updates after checking compatibility, pending work and local edits.">
</picture>

Set a workstation preference with `update --mode pinned`, `update --mode notify` or `update --mode auto`. The default is `notify` for a managed shared installation. Set `updates: pinned` in a project’s `chimera.yml` to keep that project fixed. [Updates and recovery](docs/upgrade22.md)

## Install Chimera

You need Python 3.10 or later and an agent that can read project files and run commands. The following commands use macOS or Linux.

### 1. Download Chimera

Download [chimera-2.6.0.zip](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/chimera-2.6.0.zip) and [SHA256SUMS](https://github.com/laikrodiz/chimera/releases/download/v2.6.0/SHA256SUMS) into the same directory. Run these commands there to verify the archive, extract it and install its Python dependency.

```sh
shasum -a 256 -c SHA256SUMS
python3 -m zipfile -e chimera-2.6.0.zip chimera-2.6.0
PACKAGE="$PWD/chimera-2.6.0/chimera"
python3 -m venv chimera-2.6.0/.venv
. chimera-2.6.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
python3 "$PACKAGE/tools/chimera.py" --version
```

Check that the version is `2.6.0`. Keep this shell open for the following steps. To install the shared skill for agents that read `~/.agents/skills`, run the following command.

```sh
python3 "$PACKAGE/tools/chimera.py" update --install
```

### 2. Add Chimera to a project

For an existing installation, use the [upgrade procedure](#upgrade-an-existing-project). Otherwise, replace the example path with your project directory.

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

The installer preserves project settings and knowledge records. Keep the runtime and `.chimera/install.json` in Git. Review the [2.6 upgrade guide](docs/upgrade26.md) for existing projects and the [2.0 migration notes](docs/upgrade20.md) for older 1.x installations.

## Guides

- [2.6 verification and model trials](docs/validation26.md) · [2.5 verification](docs/validation25.md) · [2.4.1 verification](docs/validation241.md) · [2.4 environment verification](docs/validation24.md)
- [Project types](.agents/skills/chimera/references/kinds.md) · [Record types](.agents/skills/chimera/references/records.md)
- [Routing](.agents/skills/chimera/references/routing.md#common-routes) · [Coordinating agents](.agents/skills/chimera/references/coordinate.md#delegate)
- [Command reference](.agents/skills/chimera/references/cli.md) · [Engineering principles](.agents/skills/chimera/references/principles.md)
- [GitHub branch protection](.agents/skills/chimera/references/guide.md) · [Gate workflow](integrations/github/chimera-gate.yml). Use `--workflow github` for a project with protected-branch checks.
