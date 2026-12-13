# Chimera 1.8.2

**A product development framework for AI agents.** Describe what you want in ordinary language. Chimera helps your agent decide what to build, divide the work, keep the project documentation current and show what passed.

[Download 1.8.2](https://github.com/laikrodiz/chimera/releases/download/v1.8.2/chimera-1.8.2.zip) · [Quick start](#quick-start) · [Routing](#routing) · [Parallel work](#parallel-work) · [Verification](#verification) · [Test results](#test-results)

> **Already using 2.x or 3.x?** Keep your current installation. The formats and commands differ. We have no tested in-place migration from those versions. [Archived 3.7 guide](https://github.com/laikrodiz/chimera/blob/v3.7.0/README.md)

Chimera supports software, documents, processes and research. The examples below use the default local workflow.

## How it works

Imagine you ask your agent for this change.

> Let people view a shared playlist and download its songs in the same order. Keep my private notes out of both.

The agent needs to answer three questions. What can visitors see? Does the download match the playlist, including repeated songs? Can a private note appear in the page, file or logs?

Chimera gives the agent **instructions** for making those decisions and a **Python engine** for checking the work. The engine runs your project's tests, checks the required evidence and saves the result. You can ask the agent to handle the commands.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead checks the request. Questions stay read-only. A choice that changes the product goes back to you. A small covered edit goes to project checks. Recorded work goes through planning, any required reviews, implementation and combined verification.">
</picture>

## Who does the work?

| Role | Responsibility |
|---|---|
| **You** | Set the outcome, make product decisions and authorize actions such as publishing a release. |
| **Lead** | The main agent investigates the project, makes a plan, builds or delegates the work, updates documentation and reports the result. |
| **Engineer TASK-001** | An optional agent works on one assigned task in an isolated copy. The number identifies the task. |
| **Verifier** | A fresh agent challenges the plan or tests the result independently. The Lead cannot approve its own work. |

The application running your agent starts any additional agents. If it cannot start Engineers, the Lead can build sequentially. If it cannot provide a required Verifier, the request stays pending.

## Routing

A **route** tells the agent what it must establish for this kind of work. The Lead reads the project and chooses all applicable routes. The engine can add requirements from recognized file paths, project records and declared skills.

**Small changes have a short path.** For a reversible edit covered by unchanged checks, the Lead can make the edit and run `finish`. This reports project checks only. A spelling fix can qualify. A new function in an already tested file still needs a plan. So does a repair that needs a new regression test.

For recorded work, the Lead gives the engine the complete request. Each nonblank line must connect to a condition for accepting the work. This includes instructions about what must stay unchanged.

| What you ask for | Routes | What to check |
|---|---|---|
| Add a feature or build a product | `feature` · `product` | Check each useful outcome. Test the combined result when there are several. |
| Fix a bug | `bug` | Reproduce it, identify the cause and show that a test catches the original defect. |
| Make a change without altering behavior | `refactor` | Show that the behavior stays the same. |
| Make something faster | `performance` | Compare measurements before and after the change. |
| Change a rule or permissions | `rule` · `security` | Check what is allowed and what must be denied. |
| Protect data or change a dependency | `privacy` · `secrets` · `dependency` | Test exclusions, check for exposure or review the dependency change. |
| Move data or handle an outage | `migration` · `incident` | Show preservation and recovery, or containment, recovery and prevention. |
| Write a guide, design a process or do research | `document` · `process` · `research` | Check the deliverable, pilot normal and exceptional cases, or support findings with sources and a method. |
| Review critical work or prepare a release | `critical` · `release` | Apply the review policy. For a release, establish readiness and authorization. |

Routes combine. For example, suppose an existing download exposes private notes. Fixing the bug also requires evidence that private data stays out of every output.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="A playlist download leaks private notes. The bug route requires reproduction, cause and regression evidence. Privacy adds exclusion evidence for the page, file and logs. Automatic review requires two independent decisions.">
</picture>

If the work changes, the Lead runs `impact --changed`. New risks or changed requirements can require an amended plan. Earlier requirements remain unless you explicitly replace them. [Routing guide](.agents/skills/chimera/references/routing.md#common-routes) · [Changing a plan](.agents/skills/chimera/references/cli.md#amend-a-request)

## Parallel work

The Lead splits a product by **useful outcomes**. Each task gives a new Engineer enough information to work without the original conversation. It names the files the task can change, its inputs, expected output, constraints and checks. A repair with one root cause can stay together even when several files are involved.

For the playlist, the page and the download can each use sample songs. The combined test needs both. Both tasks can start as soon as the plan is approved.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="A Verifier checks the plan. Task 001 builds the playlist page and task 002 builds the download. Each has a separate test. The Lead combines them, checks order and privacy and sends the result to a different Verifier.">
</picture>

The task boundaries stay the same when the Lead works alone. Two tasks that change the same file need an explicit order. Independent tasks can run together when their interfaces are clear and the expected time savings justify setup, integration and retesting.

For multiple tasks, `ready` identifies work whose prerequisites are complete. Only `start` authorizes task work. The Lead can use `wave` to prepare separate copies and `collect` to test each result against the latest combined files. Work that requires Git history can use worktrees. [Coordination guide](.agents/skills/chimera/references/coordinate.md#delegate)

## What happens to documentation?

Chimera keeps project knowledge in Markdown files that you can read and track in Git. These records let another agent resume work without relying on the previous conversation.

| Record | Example from the playlist |
|---|---|
| Business objective and feature | Visitors can save a playlist for offline use. |
| Rule and decision | Private notes belong to the owner. Public downloads include only approved fields. |
| Component or process | The page and the download read the same ordered song list. |
| Task and evidence | The download preserves repeated songs. A test compares it with the original playlist. |

When a change affects a recorded description, the Lead updates it or uses `reconcile` to explain why it remains accurate. Relevant changes invalidate old explanations. The engine stores local verification evidence separately under `.chimera/local/`. [Record types](.agents/skills/chimera/references/records.md) · [Documentation checks](.agents/skills/chimera/references/cli.md#documentation-evidence)

## Verification

A task can pass while the **request remains pending**. The Lead must check the final files together and obtain every required approval. For example, a test with three different songs cannot show what happens when one song appears twice.

<picture>
  <source media="(max-width: 600px)" srcset="docs/verification-mobile.svg">
  <img src="docs/verification.svg" alt="The project tests pass on unique songs. A Verifier tries Blue, Echo, Blue, Rain. The download moves the second Blue to the end. The request stays pending until the Lead fixes it, reruns the tests and obtains approval for the revised files.">
</picture>

### When does a Verifier get involved?

The local policy uses `independent_review: auto` in `chimera.yml` by default. This setting controls independent review. The project checks and task requirements still apply under every setting.

| Setting | When Chimera requires both reviews |
|---|---|
| `auto` | Products, multiple tasks, rigorous work, sensitive or critical routes, incidents and releases. A feature without a specific implementation path also triggers review. |
| `"on"` | Every change needs a recorded plan, including small edits. |
| `"off"` | Only when explicitly requested with `--review`. |

When review is required, one fresh Verifier checks the plan before work starts. A different fresh Verifier checks the combined result. For software, approval requires independent Python assertions through `witness`. Chimera runs these in a temporary project copy with local privileges. Run only trusted code.

A rejection stays in force for that revision. Repeating `finish` or changing the reviewer cannot clear it. Fix the issue and submit the revised work. For a manual requirement, record a real observation against the current revision. Only you can provide product-owner sign-off.

### What the verdict means

| Result | Meaning |
|---|---|
| `FAILED` | A check found a failure. Inspect its evidence. |
| `UNVERIFIED` | Evidence is missing. For example, a changed file has no check. |
| `VERIFIED` | A task or direct change passed its applicable checks. |
| `REQUEST PENDING` | Tasks, combined checks or required approvals remain incomplete. |
| `REQUEST VERIFIED` | The complete recorded request passed on the final files. |

**Limits.** The engine can check only the request it receives. It cannot detect an omitted message, guarantee a useful task split or decide whether a test is meaningful. A file name like `export.py` may give no clue that it handles personal data. Local reviewer names record attribution. The host must provide independent sessions. The optional GitHub workflow has separate approval rules.

## Quick start

Use Python 3.10 or later, PyYAML 6 and an agent that can read project files and run commands. On macOS or Linux, run these commands in the directory containing the [1.8.2 release ZIP](https://github.com/laikrodiz/chimera/releases/download/v1.8.2/chimera-1.8.2.zip).

```sh
python3 -m zipfile -e chimera-1.8.2.zip chimera-1.8.2
PACKAGE="$PWD/chimera-1.8.2/chimera"
python3 -m venv chimera-1.8.2/.venv
. chimera-1.8.2/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
```

### Install in a new project

Set `PROJECT` to an existing project directory. Keep the environment active when running the agent. Choose `software`, `document`, `process`, `research` or `general`.

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

Describe the project in `PROJECT.md`. In `chimera.yml`, register your real checks and the files each check covers. For example, if you have Python unit tests in `tests/`, replace the starter `checks` and `always` entries with the following.

```yaml
checks:
  unit-tests:
    command: [python3, -m, unittest, discover, -s, tests]
    covers: ["src/**", "tests/**"]
always: [unit-tests]
```

Confirm that the command discovers your tests and catches a known failure. A successful command that ran zero tests gives little evidence. Open the project with your agent and ask it to follow `AGENTS.md`. Use `python3 .chimera/chimera.py status` to resume work.

### Upgrade a 1.x project

Finish open plans under the original version. Test the upgrade on a copy first. From the project root, use the same `PACKAGE` variable as above.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py doctor
```

The installer preserves your project policy, records and existing agent instructions. Compare your instructions with [AGENTS.md](AGENTS.md). If an older local policy lacks `planning: required`, add it to enforce planning for new tasks. We tested the upgrade from 1.7.1 and 1.8.1 to 1.8.2 for all five project types.

### Protect a GitHub branch

For a new project, add `--workflow github` to the install command. Follow the [GitHub guide](.agents/skills/chimera/references/guide.md) to set up file owners and the [gate workflow](integrations/github/chimera-gate.yml). Require both `gate-governance` and `gate-checks` on the protected branch.

## Test results

The 1.8.2 release passed 220 unit and command tests and 48 adversarial tests. We also tested fresh installation and repeated upgrades for all five project types.

### What the agent reads

The Lead starts with short instructions for scope, routing, escalation and review. Before it creates recorded tasks, it reads the relevant planning and routing sections. A Verifier reads the review procedure. A small covered edit can skip both procedures.

<picture>
  <source media="(max-width: 600px)" srcset="docs/reading-mobile.svg">
  <img src="docs/reading.svg" alt="Compared with the local 1.8.1 build, startup instructions fell from 1,650 to 914 tokens. Startup plus the implementation section fell from 1,887 to 1,151. Planning fell from 2,349 to 2,250 and review from 2,178 to 1,483.">
</picture>

These counts measure selected instructions in a new software project using `o200k_base`. They exclude model reasoning, tool output and most project reading. They do not measure total cost or elapsed time.

### What the tests missed

We compared 1.8.2 with the local 1.8.1 build on 12 matched Python requests using Sol 6.2. Both versions split all 12 requests into two tasks and selected the privacy route for all four requests that needed it. Version 1.8.2 kept all six independent pairs free of unnecessary dependencies. Version 1.8.1 did so for two.

After follow-up sessions supplied deferred tests, individual tests from each version caught **92 of 96 behavior defects**. Both missed the same four ordering errors. The 1.8.2 tests caught 11 of 12 missing function descriptions and just 1 of 12 contradictory ones. In separate trials, independent reviewers caught both the reversed output and the misleading description.

These examples show why the reviewer still matters. The study used one initial run per version per request. It cannot establish equal precision across projects.

[Paired study and limits](docs/study182.md) · [Startup and validation](docs/validation182.md) · [1.8.1](docs/validation181.md) · [1.8.0](docs/validation18.md) · [1.7.1](docs/validation171.md) · [1.7](docs/validation17.md) · [1.6](docs/validation16.md) · [1.5](docs/validation15.md)

### Run the checks from source

```sh
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests/adversarial
```

## Reference

[Agent instructions](.agents/skills/chimera/SKILL.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Engineering principles](.agents/skills/chimera/references/principles.md) · [Record types](.agents/skills/chimera/references/records.md) · [Project types](.agents/skills/chimera/references/kinds.md) · [Router evaluation](evals/router_eval.py)
