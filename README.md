# Chimera 3.4

Chimera is a local workflow for AI coding agents. It keeps the original request, checks that edits stay within the approved files, runs project checks, and records the evidence behind each decision.

**The agent does the work. A Python program decides which checks and reviews must pass.** An independent reviewer checks meaning, omissions, and behavior that a test might miss.

[Download 3.4.0](https://github.com/laikrodiz/chimera/releases/download/v3.4.0/chimera-3.4.0.zip) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Routing](#routing) · [Verification levels](#verification-levels) · [Test results](docs/validation.md)

> [!IMPORTANT]
> **Upgrading from 1.4?** Use a separate copy. The 3.4 installer refused an in-place upgrade of a stock 1.4 project in our release test. This release runs locally. It does not include the old protected GitHub gate or parallel worktree manager. [Read the migration guide](docs/operations.md#upgrading).

## How it works

Chimera divides the work among three roles.

- **The agent** identifies the work and makes the changes. A trusted host, the program that launches the agent, can specify mandatory work types and files.
- **The Chimera engine** applies fixed rules to the recorded request, files, and test results. It decides when work can proceed.
- **An independent reviewer** checks the plan or result against the original request when the engine requires review. If both reviews apply, each needs a different reviewer.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/overview-mobile.svg">
  <img src="docs/figures/overview.svg" width="100%" alt="The agent declares the work. The engine records it and decides whether a plan review is required. The agent builds only in the declared files. The engine checks the result. A reviewer judges it unless an exact automatic proof applies. The engine confirms the verdict still matches the files. A rejected plan returns to the agent. A new risk stops work and requires a new plan. A failed check, a rejected result, or a later file change sends the work back to be fixed and checked again.">
</picture>

1. **Declare.** The agent states the work types, the risks, and the files it will change. Some work also needs a written plan. A read-only request ends here with an answer and no edits.
2. **Record and combine.** The engine saves the exact request and a snapshot of the project. It adds requirements from file paths, project rules, and the host. Then it decides which reviews are required.
3. **Plan review.** If the engine returns `PLAN`, a reviewer must approve the plan before any edit. Some features need a written plan but can skip this review. A rejected plan goes back to the agent.
4. **Build.** The agent edits only the declared files. The status is `BUILD`.
5. **Check.** The engine confirms that only declared files changed. It runs project checks and exact rules, such as a rule to preserve a function signature. For a bug, it restores each affected source file in turn in a temporary copy. A regression test must fail when the defect returns. A failed check returns the work to the agent. A change that reveals a new risk stops the work (`ESCALATED`). The agent must undo the edits and get a new plan approved.
6. **Result review.** A reviewer inspects the change and records findings that cover every requirement. For software, the reviewer must also run a test. For a simple bug, the reviewer can sometimes rerun a regression test after inspecting it. A rejection returns the work to the agent. Only an exact automatic proof skips this review. See [Verification levels](#verification-levels).
7. **Finish.** The engine confirms that the verdict still matches the current files. A later change to a tracked input invalidates the verdict. The agent then reports the evidence and any gaps.

### Who decides what

| Role | Decision | Limit |
| --- | --- | --- |
| **Agent or host** | Identifies the work, risks, files, and tasks. | If both miss a risk, only a matching path or rule can add it automatically. |
| **Engine** | Selects checks and reviews. Checks files, test results, reviewer names, and coverage of required items. | It cannot tell whether a finding is true or whether two names belong to different people. |
| **Reviewer** | Judges whether the work meets the request, respects exclusions, and has enough evidence. | A reviewer can miss an omission or use a test that checks too little. |

Chimera checks for changes outside the declared files when it validates the work. It cannot block a write on its own. A trusted host can run `permit PATH` before each write and block the edit if Chimera denies it. [See host integration and limits](docs/operations.md#host-integration-and-limits).

### Routing

**Routing determines what to check. Verification determines who must review the work.** The agent selects one primary route. It lists other work types and risks alongside it. A trusted host can make specific work types mandatory.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/routing-mobile.svg">
  <img src="docs/figures/routing.svg" width="100%" alt="Read-only requests stop without edits. For changes, Chimera combines the checks for each work type and risk with requirements from the host, file paths, and project rules.">
</picture>

<details>
<summary>All 22 routes and their requirements</summary>

| Route | What to check or do |
| --- | --- |
| `review`, `design`, `priorities`, `outcomes` | Answer without editing. The same restriction applies to the additional intents `discuss`, `plan`, and `investigate`. |
| `direct` | Limit the change to one existing low-risk file covered by a check. This route cannot combine with other work types. |
| `bug` | Reproduce the defect, identify its cause, and add a regression test that fails with the original defect. |
| `feature` | Write a plan. Define the expected behavior, compatibility requirements, and acceptance tests. |
| `product` | Split capabilities into ordered tasks. Check each task and test the combined result. |
| `refactor` | Compare behavior before and after the change. |
| `performance` | Measure a baseline and repeat the measurement under the same conditions. |
| `maintenance` | Test the failure and a case that must still pass. |
| `document` | Check the content against the request, including exclusions. |
| `process` | Run a pilot that covers normal operation and an exception. |
| `research` | Check sources, method, and findings. |
| `rule`, `auth` | Test both allowed and denied cases. |
| `incident` | Check containment, recovery, and prevention. |
| `release` | Check readiness and explicit authorization to release. |
| `privacy` | Check that prohibited data stays out of the output. |
| `secrets` | Check for exposure, including in logs. |
| `dependency` | Review the dependency, its source, its version, and its effects on the project. |
| `migration` | Test data preservation and recovery. |

The five routes under **Apply risk controls** can also apply to other work. Chimera [combines the requirements](engine/chimera_engine/routes.py) and [selects the review level](engine/chimera_engine/selection.py). Some requirements need a reviewer to judge the evidence.

</details>

### How requirements add up

A request can mix several kinds of work. Chimera combines their requirements and counts each shared requirement once. The strictest review requirement applies to the whole request.

Suppose you ask an agent to fix a report that exposes private email addresses and to make it faster. The agent selects `bug`, adds the `privacy` risk, and lists `performance` as additional work.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/requirements-mobile.svg">
  <img src="docs/figures/requirements.svg" width="100%" alt="In this software example, each reviewer must cover the full request and its scope. The engine requires that only declared files change and that project checks pass. The bug route adds findings on reproduction, cause, and regression, and the engine requires the old code to fail the regression test. The privacy risk adds findings on exclusion and risk, plan approval before edits, and a new reviewer test. The performance work adds findings on baseline and comparison with no extra automatic check. Both the plan reviewer and the result reviewer must cover nine items. The agent, a trusted host, and the engine can each add requirements.">
</picture>

Each reviewer must cover **all nine items**. One finding can cover several items. The engine rejects an approval that skips even one item. The privacy risk alone makes plan review mandatory, so the agent must wait for approval before editing. The measurements for `performance` have no automatic check here. The reviewer judges them.

Three sources can add requirements.

- **The agent** selects the route and lists other work types and risks.
- **A trusted host** can require work types and fix the list of files. The agent cannot drop them.
- **The engine** adds a risk when a file path points to one. It looks for folder or file names such as `auth`, `permissions`, `migrations`, `privacy`, `personal_data`, `secrets`, and `.env`. It also recognizes common dependency files such as `package.json`, `requirements.txt`, and lock files. Project rules can add risks and checks for the files they cover.

The engine does not read the request for meaning. If the agent and the host both miss a risk, and no path or rule reveals it, Chimera can miss the corresponding check. For this reason the reviewer must also reject a plan or result that omits a work type, risk, or capability.

### How Chimera handles a whole product

A product needs at least two distinct capabilities. The agent breaks them into ordered tasks. Each task records an exact quote from the request, an observable result, the files it can change, dependencies, and a check.

For example, a lending library might have separate tasks for checkout, returns, and a list of active loans. The integration test checks that a returned book can be borrowed again and appears once in the list. Passing the three individual tests alone cannot complete the product.

Chimera checks each task before the next starts. It runs the task checks again on the combined result and requires a separate integration test. Reviewers assess the complete plan and the finished product. The engine checks the structure of the task list. It cannot tell whether the list covers every capability you intended or whether a test is superficial. The reviewers must judge that. [See the task format](.agents/skills/chimera/references/tasks.md).

## Verification levels

The level sets which of the two reviews in the overview are required. All three paths require project checks and current evidence. Each diamond marks a required independent review.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/verification-mobile.svg">
  <img src="docs/figures/verification.svg" width="100%" alt="V1 requires automatic checks. V2 adds independent result review. V3 also requires independent plan approval before editing.">
</picture>

| Level | When it applies | What must pass |
| --- | --- | --- |
| **V1 · Automatic** | An eligible host-specified replacement of one existing plain-text file | Exact original and final bytes, path, permissions, scope, rules, and project checks |
| **V2 · Result review** | Ordinary repairs and documents, plus eligible new features | Automatic checks and independent result review. Software needs an executed reviewer test. |
| **V3 · Plan and result review** | Products, multi-task work, normal features, significant risks, controlled changes, or uncertain impact | Independent plan approval before editing, automatic checks, and a separate result reviewer |

**An ordinary installation keeps full review requirements.** Selective verification requires a trusted launcher outside the agent's control. It can remove final review for an exact text replacement or plan review for a bounded feature that adds only new source and test files. The feature still needs a written plan and independent result review.

About one in ten eligible requests keeps full review for audit. The original request determines the sample. Retrying the same request does not change it. The launcher can force a full audit. [Configure a trusted host](docs/operations.md#configure-a-trusted-host).

## Quick start

Use Python 3.10 or later, PyYAML, and an agent that can read project instructions and run shell commands. For independent review, the host must support a separate reviewer session or provide a separate reviewer.

### Try it without changing your project

Run these commands in a new directory on macOS or Linux.

```sh
git clone --branch v3.4.0 https://github.com/laikrodiz/chimera.git
cd chimera
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 package.py
python3 evals/demo34.py ../chimera-3.4.0.zip
```

The demo creates a temporary project and simulates a trusted launcher. It verifies an exact replacement, changes the file again, and checks that the old approval fails. Look for `AUTO_VERIFIED` and `Changed result blocked.` It does not call an AI model.

### Install in a project

From the same checkout, set `PROJECT` to an existing project directory. Keep the Python environment active when running the agent.

```sh
PROJECT="/absolute/path/to/your/project"
python3 tools/chimera.py --root "$PROJECT" init --kind software
cd "$PROJECT"
python3 .chimera/chimera.py doctor
```

If you downloaded the portable ZIP, extract it first. From the extraction directory, install the dependencies from `chimera/scripts/requirements.txt` and use `chimera/scripts/tools/chimera.py` for the first command. Other project types are `document`, `process`, `research`, and `general`.

The installer adds local instructions, a project policy in `chimera.yml`, the shared skill in `.agents/skills/chimera/`, and the checker in `.chimera/`. It stores local work history under `.chimera/local/`. Keep that directory private.

### Connect your tests

For software, replace the generated `checks` and `always` entries in `chimera.yml` with commands that test your project. This example uses Python's built-in test runner.

```yaml
checks:
  unit:
    command: [python3, -B, -m, unittest, discover, -s, tests]
    covers: ["src/**", "tests/**"]
always: [unit]
```

Run the command once and confirm it finds the intended tests. Then start your agent in the project directory and ask it to follow `AGENTS.md`. The agent should read the project, record the request before edits, and follow the next action returned by Chimera.

## How to read the result

| Status | Meaning |
| --- | --- |
| `PLAN` | Wait for plan approval before editing. |
| `BUILD` | Work may proceed within the approved scope. |
| `CHECKED` or `REVIEW` | Checks passed. Independent acceptance is still pending. |
| `VERIFIED` | An independent reviewer accepted the result. |
| `AUTO_VERIFIED` | Exact automatic proof passed. No result reviewer was used. |
| `FAILED`, `UNKNOWN`, or `STALE` | A check failed, evidence is insufficient, or the files changed. |
| `ESCALATED` | Stop. Restore unapproved changes and obtain a new plan review. |

Run `python3 .chimera/chimera.py status` to resume work. Use `evidence` to inspect the checks and review decisions. Use `finish --short` to confirm either verified status. Verification never grants permission to publish or deploy.

## What the tests showed

In eight paired Sol 6.2 tasks, full and selective review each passed all 36 external behavior checks. Selective review used 7 independent reviews instead of 13. Uncached input plus output fell by 42.6%. Median time fell by 15.8%. Two tasks ran slower.

<picture>
  <source media="(max-width: 600px)" srcset="docs/figures/benchmark-mobile.svg">
  <img src="docs/figures/benchmark.svg" width="100%" alt="Full and selective review passed 36 of 36 checks. Independent reviews fell from 13 to 7, uncached input plus output tokens from 321,867 to 184,760, total tokens from 2,820,555 to 1,825,720, and median time from 78.49 to 66.06 seconds.">
</picture>

The sample concentrated on eligible changes. Results will vary with the mix of work, model, and cache. [Read the full results and limitations](docs/validation.md) or [reproduce the tests](evals/README.md).

## Limits and further reading

Chimera checks recorded evidence. It cannot authenticate a person from a reviewer name or prevent arbitrary shell writes on its own. Checks and reviewer code run with local permissions. Use trusted code and isolate untrusted projects.

- [Commands, rules, and corrections](.agents/skills/chimera/references/cli.md)
- [Host setup, project upgrades, and operating limits](docs/operations.md)
- [Engineering principles](.agents/skills/chimera/references/principles.md)
- [Previous 1.4 source and documentation](https://github.com/laikrodiz/chimera/tree/be6b9879ce3e91770fd4de02d6905c109b54adcd)
