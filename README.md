# Chimera

**Chimera helps your AI coding agent plan, build and verify product changes.** It keeps requirements, decisions and checks in your project so you can resume work in a new session.

[Download 2.0.0](https://github.com/laikrodiz/chimera/releases/download/v2.0.0/chimera-2.0.0.zip) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Verification](#verification) · [Resume work](#resume-work) · [Project documentation](#project-documentation) · [Upgrade](#upgrade-a-1x-project)

Describe the outcome you want and what must stay the same. Your agent handles the project commands and keeps the documentation current. You make the product decisions and choose when to publish.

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

Chimera 2.0 can apply extra checks to individual tasks through [project risk rules](docs/upgrade20.md#match-risk-to-the-work). Each affected task must provide its own evidence. A project-wide rule still applies across its full scope.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="Both playlist tasks check order and privacy. Only the download needs rigorous access checks. The whole request receives independent plan and result reviews.">
</picture>

## Parallel work

The Lead gives each useful outcome its own task, with clear instructions, files and checks. Once the two tasks agree on the song format, each can use sample songs for its own tests.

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

Chimera checks whether the evidence is still current after a change to the code, tests or required inputs. Updating an unrelated task or an excluded report can leave approval in place. A report that a check uses still counts as an input. [What affects approval](docs/upgrade20.md#when-result-approval-carries-over)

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
- **Rules.** When a replacement rule takes effect, existing links lead to the current rule. Use `history ID` to see the earlier decisions. [How to preserve history](docs/upgrade20.md#preserve-history)

| Where to look | What you will find |
|---|---|
| `PROJECT.md` | Who the product serves, what it does and how to verify it. |
| `knowledge/` | Features, rules, decisions, component descriptions and task records. |
| `chimera.yml` | Project checks, the files they cover and review settings. |
| `.chimera/local/` | Local work history and verification evidence. |

## Resume work

Give a new Lead one task ID in the same project directory. For example, try this prompt.

> Resume TASK-002 with Chimera. Check the original request and the current evidence. Tell me what remains before the playlist is verified.

The Lead runs `python3 .chimera/chimera.py status TASK-002 --handoff`. Chimera checks the whole request, including the other tasks and required approvals.

<picture>
  <source media="(max-width: 600px)" srcset="docs/handoff-mobile.svg">
  <img src="docs/handoff.svg" alt="Both playlist tasks have passed. Without a result approval the next step is independent review. With current approval the Lead runs the final combined check, then confirms the request verdict.">
</picture>

Keep the private `.chimera/local/` directory available. A new Git clone alone does not include that evidence. Your agent application controls when to open a new session.

## Quick start

You need Python 3.10 or later and an agent that can read project files and run commands. For parallel work and independent review, use an agent application that supports separate agent sessions. The steps below install Chimera's Python dependency in a separate environment.

If your agent already has the Chimera skill installed, ask it to set up a new project with Chimera 2.0.0 and run `doctor`. Once setup passes, go to [step 3](#3-connect-your-project-checks). If the project already uses Chimera, follow the [upgrade instructions](#upgrade-a-1x-project).

### 1. Download Chimera

Download the [2.0.0 ZIP](https://github.com/laikrodiz/chimera/releases/download/v2.0.0/chimera-2.0.0.zip). On macOS or Linux, run these commands in the download directory.

```sh
python3 -m zipfile -e chimera-2.0.0.zip chimera-2.0.0
PACKAGE="$PWD/chimera-2.0.0/chimera"
python3 -m venv chimera-2.0.0/.venv
. chimera-2.0.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
```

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

## Upgrade a 1.x project

Chimera 2.0.0 follows 1.9.0. Read the [2.0 upgrade guide](docs/upgrade20.md) for risk rules, documentation coverage and handoffs. If you are upgrading from before 1.9, also check the [regression test requirements](docs/upgrade19.md).

Finish open plans under the current version. Test the upgrade on a copy first. Complete step 1 above to set `PACKAGE`, then run these commands from the project root.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py doctor
```

The installer preserves project settings, records and existing agent instructions. Compare your instructions with [AGENTS.md](AGENTS.md). If an older local policy lacks `planning: required`, add it to enforce planning for new tasks.

**Earlier experimental builds.** If your project came from the archived 2.x or 3.x development line, keep that installation separate. Those builds use different formats. The upgrade procedure above is for the maintained 1.x line.

## Guides

- [Chimera 2.0 validation and limitations](docs/validation20.md)
- [Software regression checks](.agents/skills/chimera/references/cli.md#software-regression-checks) and [1.9 upgrade notes](docs/upgrade19.md)
- [Project types](.agents/skills/chimera/references/kinds.md) and [record types](.agents/skills/chimera/references/records.md)
- [Routing](.agents/skills/chimera/references/routing.md#common-routes) and [coordinating multiple agents](.agents/skills/chimera/references/coordinate.md#delegate)
- [Command reference](.agents/skills/chimera/references/cli.md) and [engineering principles](.agents/skills/chimera/references/principles.md)
- [GitHub branch protection](.agents/skills/chimera/references/guide.md) and [gate workflow](integrations/github/chimera-gate.yml). For a new GitHub project, add `--workflow github` to the install command.
