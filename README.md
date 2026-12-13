# Chimera 1.7.1

Chimera helps AI agents turn a request into work you can verify. It connects each requirement to a task, runs your project checks and records what still needs proof. It works with software, documents, processes and research.

**[Download 1.7.1](https://github.com/laikrodiz/chimera/releases/download/v1.7.1/chimera-1.7.1.zip)** · [Quick start](#quick-start) · [Routing](#routing) · [Parallel work](#parallel-work) · [Verification](#verification) · [Test results](#test-results)

> **Which version should I use?** This release returns to the 1.x product development workflow. Start new projects here. If your project uses 2.x or 3.x, keep its existing installation. The formats and commands differ. We have no tested in-place migration from those versions. [3.7.0 release](https://github.com/laikrodiz/chimera/releases/tag/v3.7.0) · [3.7 guide](https://github.com/laikrodiz/chimera/blob/v3.7.0/README.md)

## How it works

Suppose you ask for a public event list. Visitors need to search events and download the results. Private organizer notes must stay private. Chimera gives the agent a way to track all three obligations through planning, implementation and review.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-tree-mobile.svg">
  <img src="docs/decision-tree.svg" alt="The Lead checks the request. Ambiguity pauses work. Small covered edits go to project checks. Recorded work goes through routing, task planning, any required plan review, implementation and combined checks. A required result review must pass before completion.">
</picture>

1. **Agree on the outcome.** The Lead reads the project and states the scope and checks. If a choice could change the product, the Lead asks for a decision with recommended defaults. For example, should a download include every event or only the filtered results?
2. **Choose the work and risk routes.** The Lead reads the [routing guide](.agents/skills/chimera/references/routing.md#common-routes) and [planning rules](.agents/skills/chimera/references/plan.md#decompose) before writing tasks. For this request, the Lead selects `product` and `privacy`.
3. **Plan measurable outcomes.** Search and download each get a task and a check. A combined check compares the download with the search results. The privacy criteria check both outputs for private notes.
4. **Build and verify.** Chimera checks dependencies, file ownership, evidence and required approvals. If a check fails, the Lead fixes the cause and runs it again. A passing task can still leave the request pending.

**What changed in 1.7.1?** The shorter startup guide keeps the engineering rules in view. Detailed routes load when needed. The Lead weighs the cost of parallel work. Reviewers receive a compact summary with links to omitted records. They still inspect the actual tests and deliverables.

## Routing

A small, reversible change covered by existing checks can go directly to `finish`. For example, a spelling correction can use an existing document check. If a repair needs a new regression test, the Lead records a bug task even when only one file changes.

For recorded work, the Lead supplies the complete request to `plan`. Each nonblank line must map to acceptance criteria, including exclusions. Routes add requirements together. A bug involving personal data needs all the evidence for both routes.

<picture>
  <source media="(max-width: 600px)" srcset="docs/routing-mobile.svg">
  <img src="docs/routing.svg" alt="A bug that exposes private notes requires reproduction, cause, regression and exclusion evidence. Automatic review adds a plan review and a result review.">
</picture>

| Route | What to establish |
|---|---|
| `feature` · `product` | One coherent feature, or multiple useful outcomes with separate tasks and a combined check |
| `bug` · `refactor` · `performance` | Reproduce and prevent a defect, show equivalent behavior, or compare measurements with a baseline |
| `rule` · `security` | Check allowed and denied behavior |
| `privacy` · `secrets` · `dependency` | Check exclusions, exposure or a dependency change |
| `migration` · `incident` | Show preservation and recovery, or containment, recovery and prevention |
| `document` · `process` · `research` | Check the deliverable, pilot the process including exceptions, or support findings with sources and a method |
| `critical` · `release` | Review critical work, or establish release readiness and authorization |

The engine can add routes from recognized paths, declared skills and project records. For example, a change under `permissions/` can trigger security checks. A generic name like `export.py` tells the engine little about privacy. The Lead must identify risks from the request too.

If the scope changes, the Lead stops and runs `impact --changed`. A correction uses [amend](.agents/skills/chimera/references/cli.md#amend-a-request) with fresh task IDs. Earlier requirements remain unless the user replaces them explicitly. [Evidence required for each route](.agents/skills/chimera/references/cli.md#evidence-and-reviews)

## Parallel work

The Lead builds a single task directly. With multiple tasks, `ready` identifies work whose prerequisites are complete. Two tasks that edit the same file need an explicit order. Independent tasks can run together when their interfaces are settled and the expected time savings justify setup, integration and retesting.

<picture>
  <source media="(max-width: 600px)" srcset="docs/parallel-waves-mobile.svg">
  <img src="docs/parallel-waves.svg" alt="Two Engineers implement search and export separately. The Lead collects each result against the current files, then checks the combined product. Sequential work keeps both tasks and the same checks.">
</picture>

| Role | Responsibility |
|---|---|
| **Lead** | Owns scope, task boundaries, design decisions, integration and the final report. |
| **Engineer TASK-001** | Builds one assigned task in an isolated copy. The task ID identifies the assignment. |
| **Scout** | Investigates a specific question and reports evidence. |
| **Maintainer** | Updates assigned records or documentation outside active implementation files. |
| **Verifier** | Independently inspects the plan, tests a result or records a real observation. |

The host starts the agents. For [rolling work](.agents/skills/chimera/references/cli.md#rolling-work), `wave` prepares separate copies and `collect` tests each change against the latest combined files. The Lead checks readiness after each result. Work that requires Git history can use worktrees with `integrate` and `land`. [Role and model guidance](.agents/skills/chimera/references/coordinate.md#delegate)

## Verification

The default setting is `independent_review: auto` in `chimera.yml`. It applies to recorded local work.

| Setting | When two independent reviews are required |
|---|---|
| `auto` | Products, multiple tasks, rigorous work, sensitive or critical routes, incidents and releases. A feature without a specific implementation path also triggers review. |
| `"on"` | Every recorded plan. |
| `"off"` | When explicitly requested with `--review`. Project checks and task requirements still apply. |

A fresh Verifier reviews the plan before work starts. A different fresh Verifier reviews the combined result. For software, approval requires independent Python assertions through `witness`. Chimera runs them in a temporary project copy with local privileges. Run only trusted code.

**A rejection stays in force for that revision.** Changing the reviewer or repeating `finish` cannot clear it. Fix the issue and submit the revised work. If the required reviewer is unavailable, the Lead reports the pending review.

| Result | What it means |
|---|---|
| `FAILED` | A check found a failure. Inspect its evidence. |
| `UNVERIFIED` | Proof is missing. For example, a changed file has no check. |
| `VERIFIED` | The current task or direct change passed its applicable checks. |
| `REQUEST PENDING` | The full set of tasks or required approvals is incomplete. |
| `REQUEST VERIFIED` | The complete recorded request passed on the final files. |

**Keep the product record current.** Update affected component, process, feature and capability descriptions. If a description remains accurate, use [reconcile](.agents/skills/chimera/references/cli.md#documentation-evidence) to explain why. Relevant changes invalidate old reasons. For manual criteria, record actual observations against the current revision. Only the user can supply product-owner sign-off.

**Limits.** The engine checks the request it receives. It cannot detect a message the Lead omitted, guarantee a useful task split or judge whether every assertion is meaningful. Local names record attribution. The host must provide separate reviewers. The optional GitHub workflow has its own approval rules.

## Quick start

Use Python 3.10 or later, PyYAML 6 and an agent that can read project files and run commands. On macOS or Linux, download [chimera-1.7.1.zip](https://github.com/laikrodiz/chimera/releases/download/v1.7.1/chimera-1.7.1.zip) and run these commands from the download directory.

```sh
python3 -m zipfile -e chimera-1.7.1.zip chimera-1.7.1
PACKAGE="$PWD/chimera-1.7.1/chimera"
python3 -m venv chimera-1.7.1/.venv
. chimera-1.7.1/.venv/bin/activate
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

The installer preserves your project policy, records and existing agent instructions. Compare your instructions with [AGENTS.md](AGENTS.md). If an older local policy lacks `planning: required`, add it to enforce planning for new tasks. We tested upgrades from 1.7.0 for all five project types.

### Protect a GitHub branch

For a new project, add `--workflow github` to the install command. Follow the [GitHub guide](.agents/skills/chimera/references/guide.md) to set up file owners and the [gate workflow](integrations/github/chimera-gate.yml). Require both `gate-governance` and `gate-checks` on the protected branch.

## Test results

The release passed **192 unit tests and 48 adversarial tests**. Six fresh Sol 6.2 sessions covered three cases on 1.7.0 and 1.7.1. Each version had one run per case.

| Exercise | What both versions did |
|---|---|
| Two outcomes in one file | Created two ordered tasks, combined product and privacy requirements, and stopped for plan review. This exercise ended before implementation. |
| Overlapping time intervals | Fixed the counting error. The regression tests failed on the original code. Both repairs passed 54,241 additional input cases each. |
| A ledger with passing project tests | Independently rejected a result that lost zero balances and changed team order. |

<picture>
  <source media="(max-width: 600px)" srcset="docs/reading-mobile.svg">
  <img src="docs/reading.svg" alt="New project startup text uses 3,949 tokens on 1.7.0 and 1,670 on 1.7.1. Reading the full routing reference brings 1.7.1 to 2,770 tokens.">
</picture>

Both 1.7.1 Leads opened the full routing file before writing tasks. One also read the planning guide twice. These are counts of selected text. They cannot establish total cost, speed or equal reliability across projects. The live exercises did not measure parallel work.

[Measurements and limits](docs/validation171.md) · [Earlier review trials](docs/validation17.md) · [Parallel work trials](docs/validation16.md) · [Planning trials](docs/validation15.md)

### Run the checks from source

```sh
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests/adversarial
```

## Reference

[Agent instructions](.agents/skills/chimera/SKILL.md) · [Command reference](.agents/skills/chimera/references/cli.md) · [Engineering principles](.agents/skills/chimera/references/principles.md) · [Record types](.agents/skills/chimera/references/records.md) · [Project types](.agents/skills/chimera/references/kinds.md) · [Router evaluation](evals/router_eval.py)
