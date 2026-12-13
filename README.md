# Chimera 3.7

Chimera is a local workflow for AI coding agents. It saves your request, checks which files changed, runs your tests and records why the work passed or stopped.

[Download 3.7.0](https://github.com/laikrodiz/chimera/releases/download/v3.7.0/chimera-3.7.0.zip) · [Release notes](https://github.com/laikrodiz/chimera/releases/tag/v3.7.0) · [Source](https://github.com/laikrodiz/chimera/tree/v3.7.0) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Routing](#routing) · [Parallel work](#parallel-work-with-waves) · [Benchmark](#sol-62-benchmark)

## What changed in 3.7

**One Lead builds by default.** Chimera still splits a product into tasks. Each task needs its own check. The combined product must also pass an integration check.

**You can run independent tasks in parallel.** Set `parallelism` in `chimera.yml` to `on` to use Engineers whenever possible. Choose `auto` to let the Lead decide whether the time saved justifies the extra work. Each Engineer gets a separate working copy of the project, called a Git worktree. [See how waves work](#parallel-work-with-waves).

**Review is a separate decision.** The default `independent_review: auto` lets the Lead inspect routine changes after project checks pass. For larger or riskier work, the engine can require a fresh Verifier for the plan and another for the result. The same rules apply to both build modes.

**Upgrades keep your settings.** New projects and policies without a `parallelism` setting use `off`. If you set `parallelism: auto` in 3.6, the installer keeps it.

## How it works

The Lead coordinates the work through the host's agent tools.

- **The Lead** identifies the work and implements it directly or assigns independent tasks to Engineers. A trusted host, the program that launches the agent, can fix the work types and files.
- **The Chimera engine** applies fixed rules to the recorded request, files and test results. It decides when work can proceed.
- **Engineer** builds one assigned task in a separate worktree. Its title includes the task ID, for example `Engineer import`.
- **Verifier Plan** checks the proposed scope, risks and tests against the original request before edits.
- **Verifier Result** checks the combined result against the request and independently tests software. The Lead starts a fresh Verifier for each required review. A builder cannot verify its own work.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/overview-mobile.svg">
  <img src="docs/figures/overview.svg" width="100%" alt="The Lead routes the request. The engine combines the requirements and decides whether Verifier Plan must approve the work. The Lead builds alone or assigns Engineers. The engine checks files, rules and tests. When required, Verifier Result checks the combined work. Chimera checks that the evidence is current before it accepts the result.">
</picture>

1. **Declare.** The agent states the work types, risks and files it will change, and writes a plan when one is required. A read-only request ends here with an answer and no edits.
2. **Record and combine.** The engine saves the exact request and a snapshot of the project. It adds duties from file paths, project rules and the host, then decides which reviews apply.
3. **Plan review.** If the status is `PLAN`, a reviewer must approve the plan before any edit. A rejected plan goes back to the agent.
4. **Build.** In `BUILD`, the Lead works through the approved tasks in order. If project policy allows [parallel work](#parallel-work-with-waves), Engineers can implement independent tasks in separate worktrees. Each builder edits only the assigned files.
5. **Check.** The engine confirms that only declared files changed. It runs project checks and exact rules, such as preserving a function signature. For a bug, it restores each affected source file in a temporary copy, and the new regression test must fail. A failed check returns the work to the agent. A change that reveals a new risk stops work (`ESCALATED`) until the agent restores the affected files and amends the plan.
6. **Inspect the result.** For `CHECKED`, the agent compares the work with the original request and its exclusions. For `REVIEW`, a fresh reviewer must cover every required item and test software independently.
7. **Finish.** The engine checks that the evidence still matches the files. A later change makes the evidence `STALE`. The agent reports the result, the checks and any gaps.

**When a decision is missing.** A reviewer who finds the request ambiguous returns `CLARIFY` with a specific question instead of guessing. Work stops. The agent asks you, then amends the request with your exact answer. The engine rejects an amendment that only revises the plan or repeats the earlier message. If the answer widens the work, the agent first restores the reviewed files or the original baseline.

## Who checks the work

Set these options in `chimera.yml` before starting work. The table below describes `independent_review`. [Parallelism](#parallel-work-with-waves) controls only the Engineers.

```yaml
independent_review: auto
parallelism: off
```

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/verification-mobile.svg">
  <img src="docs/figures/verification.svg" width="100%" alt="A table of the three settings. With off, routine changes, features and risky or larger changes all finish as CHECKED with no reviewer; features and risky work still need a written plan. With auto, the default, routine changes and features finish as CHECKED, while risky or larger changes need plan and result review and finish as VERIFIED. With on, every change needs plan and result review. Read-only requests never edit. A request can raise review but not lower it. A trusted host contract keeps its own review rules and audits even with off.">
</picture>

| Setting | Who checks the work |
| --- | --- |
| `auto` (default) | The agent checks routine work and features. A separate reviewer checks the plan, and another checks the result, for risks, incidents, releases, critical policies, products and task lists. |
| `off` | The agent checks the work. Required plans, task order, scope, project tests, regression checks and integration tests still apply. |
| `on` | Every change needs a written plan and two independent decisions. Read-only requests still end without edits. |

"Risks" here means `auth`, `privacy`, `secrets`, `dependency` and `migration`, whether the agent declares them or a path or rule adds them. A feature always needs a written plan. For an ordinary feature in `auto` or `off`, the agent can start building when the engine returns `BUILD`. A privacy fix needs both reviews in `auto`, even when the code change is small.

**Raise review for one request.** The agent records `"independent_review":"on"` at start or amendment. The engine rejects any other value. For irreversible changes or uncertain impact, ask for review even in `auto`.

**Trusted-host exception.** A host contract keeps its review requirements and audits even under `off`. Unless review is set to `on`, an eligible host contract can allow exact automatic proof or result-only review. See [Verification levels](#verification-levels).

### Who decides what

| Role | Decision | Limit |
| --- | --- | --- |
| **Agent or host** | Identifies the work, risks, files and tasks. | If both miss a risk, only a matching path or rule can add it automatically. |
| **Engine** | Selects checks and reviews. Checks files, test results, reviewer names and coverage of required items. | It cannot tell whether a finding is true or whether two names belong to different people. |
| **Reviewer** | Judges whether the work meets the request, respects exclusions and has enough evidence. | A reviewer can miss an omission or use a test that checks too little. |

## Routing

**Routing decides what to check. The review setting decides who must check it.** The agent picks one primary route, lists any other work types in `also` and declares risks. A trusted host can make work types mandatory.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/routing-mobile.svg">
  <img src="docs/figures/routing.svg" width="100%" alt="Read-only requests stop without edits. For changes, Chimera combines the checks for each work type and risk with requirements from the host, file paths and project rules.">
</picture>

<details>
<summary>All 22 routes and their requirements</summary>

| Route | What to check or do |
| --- | --- |
| `review`, `design`, `priorities`, `outcomes` | Answer without editing. The same restriction applies to the additional intents `discuss`, `plan` and `investigate`. |
| `direct` | Limit the change to one existing low-risk file covered by a check. This route cannot combine with other work types. |
| `bug` | Reproduce the defect, identify its cause and add a regression test that fails with the original defect. |
| `feature` | Write a plan. Define the expected behavior, compatibility requirements and acceptance tests. |
| `product` | Split capabilities into ordered tasks. Check each task and test the combined result. |
| `refactor` | Compare behavior before and after the change. |
| `performance` | Measure a baseline and repeat the measurement under the same conditions. |
| `maintenance` | Test the failure and a case that must still pass. |
| `document` | Check the content against the request, including exclusions. |
| `process` | Run a pilot that covers normal operation and an exception. |
| `research` | Check sources, method and findings. |
| `rule`, `auth` | Test both allowed and denied cases. |
| `incident` | Check containment, recovery and prevention. |
| `release` | Check readiness and explicit authorization to release. |
| `privacy` | Check that prohibited data stays out of the output. |
| `secrets` | Check for exposure, including in logs. |
| `dependency` | Review the dependency, its source, its version and its effects on the project. |
| `migration` | Test data preservation and recovery. |

The five routes under **Apply risk controls** can also apply to other work as risks. Chimera [combines the requirements](engine/chimera_engine/routes.py) and [selects the review level](engine/chimera_engine/selection.py). Some requirements need a reviewer to judge the evidence.

</details>

### How requirements add up

A request can mix several kinds of work. Chimera combines their requirements and counts each shared requirement once. The strictest review requirement applies to the whole request.

Suppose you ask an agent, with the default setting, to fix a report that exposes private email addresses and to make it faster. The agent selects `bug`, adds the `privacy` risk and lists `performance` as additional work.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/requirements-mobile.svg">
  <img src="docs/figures/requirements.svg" width="100%" alt="In this software example, each reviewer must cover the full request and its scope. The engine requires that only declared files change and that project checks pass. The bug route adds findings on reproduction, cause and regression, and the engine requires the old code to fail the regression test. The privacy risk adds findings on exclusion and risk, plan approval before edits, and a new reviewer test. The performance work adds findings on baseline and comparison with no extra automatic check. Both the plan reviewer and the result reviewer must cover nine items. The agent, a trusted host and the engine can each add requirements.">
</picture>

Each reviewer must cover **all nine items**. One finding can cover several items, but the engine rejects an approval that skips even one. The privacy risk alone makes both reviews mandatory in `auto`, so the agent waits for plan approval before editing. The `performance` measurements have no automatic check here, so the reviewer judges them.

Three sources can add requirements.

- **The agent** selects the route and lists other work types and risks.
- **A trusted host** can require work types and fix the list of files. The agent cannot drop them.
- **The engine** adds a risk when a file path points to one. It looks for folder or file names such as `auth`, `permissions`, `migrations`, `privacy`, `personal_data`, `secrets` and `.env`, and for common dependency files such as `package.json`, `requirements.txt` and lock files. Project rules can add risks and checks for the files they cover.

The engine does not read the request for meaning. If the agent and the host both miss a risk, and no path or rule reveals it, Chimera can miss the matching check. For this reason a reviewer must also reject a plan or result that omits a work type, risk or capability.

### How Chimera handles a whole product

A product needs at least two distinct capabilities. The agent breaks them into ordered tasks before any edit. Each task records an exact quote from the request, an observable result, the files it can change, the earlier tasks it depends on and its own check.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/tasks-mobile.svg">
  <img src="docs/figures/tasks.svg" width="100%" alt="Example: a lending library request becomes three ordered tasks: checkout, returns after checkout, and active loans after both. Each task has a quote from the request, an expected result, its own files and its own check, which must pass before the next task starts. A combined check reruns every task check on the final files and a separate integration test checks that a returned book can be borrowed again and appears once in the loan list. In auto and on, one reviewer approves the whole plan and a fresh reviewer checks every task and the combined result. The engine checks structure, not whether the tasks cover everything.">
</picture>

This example runs sequentially because each task depends on the preceding one. Passing the three task checks alone cannot complete the product. A failed step stays active until it passes. To revise a finished task, the agent reopens it, which clears progress from that task onwards. A list with several tasks always gets both reviews with `independent_review: auto`. The engine checks the structure of the list. It cannot tell whether the list covers every capability you intended or whether a test is superficial. [See the task format](.agents/skills/chimera/references/tasks.md).

### Parallel work with waves

| `parallelism` | How the Lead builds |
| --- | --- |
| `off` (default) | The Lead implements each task in order. Chimera rejects worktree requests. |
| `auto` | Prefer sequential work. Start Engineers only for a clear time benefit with independent tasks and stable interfaces. |
| `on` | Run independent tasks together within host capacity. If parallel work is unavailable or unsafe, record the reason for sequential execution. |

Chimera calculates which tasks are ready from their declared dependencies. It shows the Lead which tasks can start after plan approval. It checks again after each accepted task. In `auto` and `on`, if two or more tasks are ready, Chimera requires a wave or a reason for a sequential step. When result review applies, the Verifier gets that reason.

The Lead judges effort and whether the interfaces are settled. The host must allow subagents. A user can request sequential work for one job or ask for waves where project policy permits them.

Suppose a project uses `parallelism: on` and needs five independent modules, A through E. Module F needs A. Module G needs B and C. The Lead declares these dependencies in `after` and lists each task's files in `owns`. Shared interfaces must be settled first.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/waves-mobile.svg">
  <img src="docs/figures/waves.svg" width="100%" alt="Five Engineers start tasks A through E. F can start when A passes integration. G waits for B and C. D and E can continue while F and G run.">
</picture>

1. After any required plan approval, `wave` prepares five detached Git worktrees. The Lead uses the host to launch one Engineer per worktree. If the host has fewer slots, the Lead can request a subset, for example `wave A B C`.
2. When A finishes, `integrate A` checks ownership and tests A on a copy of the latest combined files. If the test passes, Chimera applies only A's changes. The Lead can run `wave F` immediately.
3. When B and C both pass, G becomes ready. D and E can keep working. If an integration fails, the worker keeps its files for correction. Dependent tasks wait.
4. The Lead runs the normal combined checks and completes the same review process as for sequential tasks. The agent that wrote the code cannot independently approve it.

Chimera sets no fixed limit on Engineers. Each worktree needs disk space and each agent uses tokens. Use sequential steps for small changes, uncertain interfaces, or hosts without authorized parallel work. [Commands and recovery](docs/operations.md#parallel-worktrees)

## Verification levels

The receipt records the effective path in `verification.enforced`. Every path requires current evidence.

| Path | When it applies | Independent reviews | Final status |
| --- | --- | ---: | --- |
| **CHECKS** | Routine local work in `auto`, or any local work with `off`. The agent inspects the result. | 0 | `CHECKED` |
| **V1** | A trusted host supplies the exact old and new text for an eligible text file. Chimera checks the path, contents and file mode. | 0 | `AUTO_VERIFIED` |
| **V2** | A host requires result review only. A bounded feature with new source and test files can qualify. | 1 | `VERIFIED` |
| **V3** | Both plan and result review apply. The reviewers must be distinct. | 2 | `VERIFIED` |

For eligible **host contracts**, the engine can omit a review only after it validates the host inputs. A candidate in the receipt is a prediction, so follow the actual status. About one in ten eligible requests keeps full review for audit. The original request determines the sample, so retrying the same request does not change it. The launcher can force a full audit. [Configure a trusted host](docs/operations.md#configure-a-trusted-host).

## What Chimera can enforce

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/limits-mobile.svg">
  <img src="docs/figures/limits.svg" width="100%" alt="Three columns. The engine blocks changes outside the declared files found at check, failing project checks and exact rules, bug tests that still pass on the old code, approvals that skip a required item, a reviewer who is the lead or the plan reviewer, evidence that no longer matches the files, and requests that try to lower review. A trusted host is needed to block a write before it happens, bind the exact original request, fix work types and the file list, prove a reviewer is a different session and keep policy and runtime out of the agent's reach. Judgment is needed for risks that no path or rule reveals, whether a finding or test is meaningful, whether tasks cover every capability, whether the request is ambiguous, and whether qualitative evidence is enough. Verification never grants permission to publish or deploy, and Chimera is not a sandbox.">
</picture>

Chimera finds changes outside the declared files when it checks the work. It cannot block a write on its own. A trusted host can run `permit PATH` before each write and refuse the edit if Chimera denies it. Chimera cannot confirm a person's identity from a reviewer name. Checks and reviewer code run with your local permissions, so use trusted code and isolate untrusted projects. [See host integration and limits](docs/operations.md#host-integration-and-limits).

## Quick start

You need Python 3.10 or later, PyYAML, and an agent that can read project instructions and run shell commands. For independent review, the host must support a separate reviewer session or provide a separate reviewer.

### Install in a project

Download [chimera-3.7.0.zip](https://github.com/laikrodiz/chimera/releases/download/v3.7.0/chimera-3.7.0.zip). GitHub’s automatic source archives have a different layout. On macOS or Linux, open a terminal in the download directory and run these commands.

```sh
python3 -m zipfile -e chimera-3.7.0.zip chimera-3.7.0
PACKAGE="$PWD/chimera-3.7.0/chimera/scripts"
python3 -m venv chimera-3.7.0/.venv
. chimera-3.7.0/.venv/bin/activate
python3 -m pip install -r "$PACKAGE/requirements.txt"
```

Keep this environment active when you run the agent. For a new installation, set `PROJECT` to an existing project directory. For an existing installation, follow the [upgrade steps](#upgrade-a-2x-or-3x-project).

```sh
PROJECT="/absolute/path/to/your/project"
python3 "$PACKAGE/tools/chimera.py" --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

Other project types are `document`, `process`, `research` and `general`. From a source checkout, use `python3 -m pip install -r requirements.txt` and `python3 tools/chimera.py` instead.

The installer adds local instructions, a project policy in `chimera.yml`, the shared skill in `.agents/skills/chimera/` and the checker in `.chimera/`. It stores local work history under `.chimera/local/`. Keep that directory private.

### Upgrade a 2.x or 3.x project

> [!IMPORTANT]
> **Upgrading from 1.4?** Use a separate copy. Chimera 3.7 runs locally. It does not include the old protected GitHub gate or branch manager. [Read the migration guide](docs/operations.md#upgrading).

Finish or cancel open work. Back up the project. After you extract the package and activate the environment above, try the upgrade on a copy.

```sh
python3 "$PACKAGE/tools/chimera.py" --root /path/to/copy init --upgrade
cd /path/to/copy
python3 .chimera/chimera.py doctor
```

The installer keeps your policy and local history. It refuses unfinished work, protected GitHub projects, custom skill locations and unrecognized managed files. Missing `parallelism` defaults to `off`. Missing `independent_review` defaults to `auto`. Set `independent_review` to `on` before new work if you need both reviews on every change. [Read the upgrade notes](docs/operations.md#from-2x-and-3x-local-projects).

### Connect your tests

For software, replace the generated `checks` and `always` entries in `chimera.yml` with commands that test your project. This example uses Python's built-in test runner.

```yaml
checks:
  unit:
    command: [python3, -B, -m, unittest, discover, -s, tests]
    covers: ["src/**", "tests/**"]
always: [unit]
```

Run the command once and confirm it finds the intended tests. Then start your agent in the project directory and ask it to follow `AGENTS.md`. The agent should read the project, record the request before edits and follow the next action Chimera returns.

### Try it without changing your project

From the source checkout, build the package and run the demo. It creates a temporary project and simulates a trusted launcher. It does not call an AI model.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 package.py
python3 evals/demo34.py ../chimera-3.7.0.zip
```

The demo verifies an exact replacement, changes the file again and checks that the old approval fails. Look for `AUTO_VERIFIED` and `Changed result blocked.`

## How to read the result

| Status | Meaning |
| --- | --- |
| `PLAN` | Wait for plan approval before editing. |
| `BUILD` | Work may proceed within the approved scope. |
| `CHECKED` | Checks passed. The agent must inspect the result. No independent approval. |
| `REVIEW` | Checks passed. Independent acceptance is pending. |
| `CLARIFY` | Ask the user the recorded question. Amend with the answer before continuing. |
| `VERIFIED` | An independent reviewer accepted the result. |
| `AUTO_VERIFIED` | Exact automatic proof passed. No result reviewer was used. |
| `FAILED`, `UNKNOWN` or `STALE` | A check or reviewer rejected the work, evidence is insufficient, or the files changed. |
| `ESCALATED` | Stop. Restore unapproved changes and amend the plan. |

Run `python3 .chimera/chimera.py status` to resume work. Use `evidence` to inspect the checks and review decisions, and `finish --short` to confirm the current result. Verification never grants permission to publish or deploy.

## What the tests showed

All **204 tests** passed from source and again with the packaged command. Two routing tests use the source modules in both runs. Upgrade tests covered five project types from 3.5 and 3.6. A seven-task test checked that five Engineers could work at once and that dependent tasks waited for their prerequisites.

[Validation report](docs/validation37.md) · [Test evidence](https://github.com/laikrodiz/chimera/releases/download/v3.7.0/chimera-3.7-evidence.zip) · [SHA-256 checksums](https://github.com/laikrodiz/chimera/releases/download/v3.7.0/SHA256SUMS)

### Sol 6.2 benchmark

We ran each of three Python projects once with the default `off` and once with `parallelism: on`. Each pair used the same request, checks and review policy. The Lead and all helpers used `gpt-6.2-sol` at medium effort. **All six runs passed the external checks and finished as `VERIFIED`.**

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/benchmark-mobile.svg">
  <img src="docs/figures/benchmark.svg" width="100%" alt="Across three projects, sequential runs took 788.09 seconds and used 302,508 tokens. Parallel runs took 671.23 seconds and used 358,594 tokens. The sequential transit run included an extra review.">
</picture>

Parallel runs used **18.5% more tokens** in total. We counted uncached input and output for the Lead and all helpers, including retries. Total elapsed time fell 14.8%. A faulty test in the sequential transit review caused an extra independent review. The code stayed the same. That delay accounts for much of the time difference.

To compare the build itself, we measured from plan approval to the start of the first result review.

| Build | One Lead | Parallel Engineers |
| --- | ---: | ---: |
| Two string helpers | 31.08 s | 75.36 s |
| Studio scheduling | 104.56 s | 92.13 s |
| Transit analysis | 149.18 s | 165.06 s |
| **Total** | **284.82 s** | **332.55 s** |

Only the scheduling project reached result review sooner with Engineers. These three pairs do not establish when parallel work will save time. This is why Chimera starts with one Lead and lets each project decide.

[Method and limitations](docs/validation37.md#final-37-comparison) · [All 15 runs, including the baseline and candidate](docs/benchmark37.csv) · [3.6 selection tests](docs/validation36.md) · [Earlier 3.5 comparison with Sol alone, Lean-SDLC and 3.4](docs/benchmark35.md)

## Further reading

- [Commands, rules and corrections](.agents/skills/chimera/references/cli.md)
- [Host setup, project upgrades and operating limits](docs/operations.md)
- [Engineering principles](.agents/skills/chimera/references/principles.md)
- [Reproduce the tests](evals/README.md)
- [Previous 1.4 source and documentation](https://github.com/laikrodiz/chimera/tree/be6b9879ce3e91770fd4de02d6905c109b54adcd)
