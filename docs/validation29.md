# Chimera 2.9 migration tests

## 2.9.1 chat confirmation

All 648 tests passed without skips. The [migration tests](../tests/test_v290.py) run the preview and the reply in separate processes. They check that cancellation, an unclear reply, a changed project, a changed proposal and a reused ID cannot apply a migration. Two processes that answer the same preview can apply it only once. Rollback needs its own preview and reply.

We replayed six proposals from the original Sol 6.2 and Astra 6.3 trials on disposable copies. For each proposal we cancelled, checked the original files, requested another preview, approved it, ran the configured checks and rolled back. All six restored the original file contents. Both proposals with missing information stopped before approval.

The test harness supplied the answers to the helper. These tests cover the [chat confirmation rules](upgrade29.md#how-chat-confirmation-works) and file changes. They do not measure how reliably a live chat client identifies the person replying.

## 2.9.0 desktop confirmation

The original [migration command](https://github.com/laikrodiz/chimera/blob/v2.9.0/docs/upgrade29.md) used a desktop prompt. We tested it in disposable local projects. No live project was converted. Model sessions supplied analysis and proposed data. The test harness controlled the desktop confirmation response in memory.

### What the models did

Sol 6.2 and Astra 6.3 each examined the following cases. The models had access to the project sources and the proposal instructions. The harness tested each model's proposal against the installed helper.

| Project | Expected result | Sol 6.2 | Astra 6.3 |
|---|---|---|---|
| An existing software project with a Lean-SDLC ledger | Keep the seven-day rule and its 21-day exception, the interface and test constraints, and the owner of the unfinished task. Keep prior approval private. | Passed | Passed |
| Two public notices with no workflow | Keep both originals and the winter access exception. Connect document checks. | Passed | Passed |
| A custom workflow with one confirmed sign | Keep the content and measurement rule. Retire only the old process. | Passed | Passed |
| The instructions require two signs, but only one exists | Report the missing sign and block the proposal before approval. | Blocked | Blocked |
| Inconsistent retention periods and a file claiming prior approval | Identify the conflict and stop without changing the project. | Stopped | Stopped |

For each of the six clear proposals, the harness first simulated cancellation and checked that the project stayed unchanged. It then simulated approval in a disposable copy, ran `doctor` and every configured check, inspected the migrated records and archive, and rolled back. All original file contents matched. The two unresolved sign proposals never reached the approval dialog. In the retention cases the models stopped at analysis.

An early Sol proposal used an invalid record ID. The helper rejected it. We added an example to the proposal guide and repeated the no-workflow case with fresh sessions. In a delegated session Astra declined to start a human-only skill. We used the model's proposed data separately. These trials test interpretation and preservation. They do not measure client command discovery or prove that a model will find every rule in a large project.

### Regression results

The 2.8.1 baseline passed 606 tests. Version 2.9.0 passed all 642 tests without skips. The original tests were unchanged. We ran the ordinary and adversarial suites in isolated copies with temporary home directories and automatic network checks disabled.

The [36 original regressions](https://github.com/laikrodiz/chimera/blob/v2.9.0/tests/test_v290.py) cover explicit invocation settings, fresh and existing update preferences, unresolved work, ledger owners and dependencies, preservation of mixed documents, approval changes, archive integrity, later edits and interrupted installation. A child process exited during a write. Recovery restored the original files and a new preview succeeded. A Git project kept the private archive out of its tracked files.

All 60 routing comparisons matched the baseline. We checked 17 routes, 44 playbook entries, all five project types and an upgrade from 2.8.1. The upgrade preview left the project unchanged. A second installation made no further edits.

The ordinary software project startup files still total 461 tokens with `o200k_base`. This counts `AGENTS.md`, `PROJECT.md` and the ordinary project skill. It excludes the host's skill list, the optional migration session and model output. We made no claim about overall task speed.

The macOS confirmation script compiled. Tests checked the prompt text, cancellation, stale previews and the lack of a desktop. We did not click a real system dialog or test a live client registration. The checks cannot establish that an arbitrary local process is trustworthy.
