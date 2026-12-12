# Chimera 3.4

Chimera is a local workflow for AI coding agents. It keeps the original request, limits which files the agent can change, runs project checks, and records the evidence behind each decision.

**The agent does the work. A Python program decides which checks and reviews must pass.** An independent reviewer checks meaning, omissions, and behavior that a test might miss.

[Download 3.4.0](https://github.com/laikrodiz/chimera/releases/download/v3.4.0/chimera-3.4.0.zip) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Verification levels](#verification-levels) · [Test results](docs/validation.md)

> [!IMPORTANT]
> **Upgrading from 1.4?** Use a separate copy. The 3.4 installer refused an in-place upgrade of a stock 1.4 project in our release test. This release runs locally. It does not include the old protected GitHub gate or parallel worktree manager. [Read the migration guide](docs/operations.md#upgrading).

## How it works

Suppose you ask an agent to fix a report that exposes private email addresses, keep its existing interface, and add tests.

1. **Record the request.** Chimera keeps the complete instruction and a snapshot of the project before edits. The agent declares the files it needs, the type of work, and the risks.
2. **Combine the checks.** This job is both a defect repair and a privacy change. It needs a regression test, a check for prohibited output, and a plan. The agent can add a rule to preserve the function signature.
3. **Review the plan.** A separate reviewer checks the intended change against the request. The agent must wait for approval before editing.
4. **Build and test.** Chimera runs the project checks. In a temporary copy it restores each affected original source file in turn. A covering regression test must fail when the defect returns.
5. **Review the result.** A different reviewer inspects the changes and runs an independent test. The reviewer must provide findings for every required item, including the privacy restriction.
6. **Confirm completion.** `finish` checks that the evidence still applies to the current files. A later edit invalidates the verdict.

The agent must identify the defect and the privacy risk. A trusted host can supply both in advance. Chimera also checks file paths and project policy for risks. It cannot infer every requirement from prose.

```mermaid
flowchart TD
    A[Original request] --> B{Does the user want changes?}
    B -->|No| C[Answer without editing]
    B -->|Yes| D[Record scope, work types, risks and rules]
    D --> E{Is plan approval required?}
    E -->|Yes| F[Independent plan review]
    F -->|Approved| G[Build within scope]
    E -->|No| G
    G --> H[Run checks and test integration]
    H -->|Failed| G
    H -->|Passed| I{Is exact automatic proof sufficient?}
    I -->|No| J[Independent result review]
    J -->|Changes required| G
    J -->|Approved| K[Confirm current evidence]
    I -->|Yes| K
    K --> L[Report the verdict and any limits]
```

### How Chimera handles a whole product

A product needs at least two distinct capabilities. The agent breaks them into ordered tasks. Each task records an exact quote from the request, an observable result, the files it can change, dependencies, and a check.

For example, a lending library might have separate tasks for checkout, returns, and a list of active loans. The integration test checks that a returned book can be borrowed again and appears once in the list. Passing the three individual tests alone cannot complete the product.

Chimera checks each task before the next starts. It runs the task checks again on the combined result and requires a separate integration test. Reviewers assess the complete plan and the finished product. [See the task format](.agents/skills/chimera/references/tasks.md).

## Verification levels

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

The sample concentrated on eligible changes. Results will vary with the mix of work, model, and cache. [Read the full results and limitations](docs/validation.md) or [reproduce the tests](evals/README.md).

## Limits and further reading

Chimera checks recorded evidence. It cannot authenticate a person from a reviewer name or prevent arbitrary shell writes on its own. Checks and reviewer code run with local permissions. Use trusted code and isolate untrusted projects.

- [Commands, rules, and corrections](.agents/skills/chimera/references/cli.md)
- [Host setup, project upgrades, and operating limits](docs/operations.md)
- [Engineering principles](.agents/skills/chimera/references/principles.md)
- [Previous 1.4 source and documentation](https://github.com/laikrodiz/chimera/tree/be6b9879ce3e91770fd4de02d6905c109b54adcd)
