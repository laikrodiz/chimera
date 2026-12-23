# Chimera 2.4.1 validation

The baseline was 2.4.0 at `aa950e6`. Tests ran on macOS with Python 3.14.5. All projects used for experiments were disposable copies. This report separates command time, task outcomes and the text the model reads.

## Regression tests

The unchanged baseline passed all 440 tests. The first nine new verification tests produced eight failures on 2.4.0 and one passing control. The new runner tests first failed without the scheduler. Later tests cover issues found during integration and independent review.

| Test group | What it checks |
|---|---|
| [Local workflow](../tests/test_v241.py) | Whole-request checks before commands, dependencies, contract drift, status, documentation, interrupted runs and evidence |
| [Runner](../tests/test_v241_runner.py) | Opt-in behavior, worker limits, order, serial boundaries, retries, command sharing, redaction, cancellation and progress |
| [Earlier planning behavior](../tests/test_v200.py) | Retired sources resolve to the current critical rule. Planning requires a sensitivity check before review |
| [Maintenance](../tests/test_v220.py) | Automatic upgrades surface migration findings. Pins and pending work still prevent upgrades |

The 2.4.1 suite contains 447 ordinary tests and 48 adversarial tests. The test harness checks each discovered test ID once. It uses separate temporary copies for batches. This test harness can divide Python tests into batches. The product only schedules checks already declared in the project.

## Time measurements

| Work | Baseline | Candidate | Conditions |
|---|---:|---:|---|
| Project status | 49.68 s | 12.53 s | Same archived project and 653 JSON evidence files. Two runs each in reverse order. Mean elapsed time |
| Blocked document task | 2.222 s | 0.148 s | Five trials per version. Median elapsed time with an intentionally delayed two-second command |

The status command returned the same exit code and identical standard output and error in all four trials. The status text measured 9,047 characters. In the blocked-task trials both versions requested the same missing reason. The baseline ran the slow check five times. The candidate ran it zero times. This measures a preventable wait. It does not predict the duration of a successful run.

The local runner also ran 15 existing browser-free game tests with the original arguments in a disposable copy. The first serial run supplied the timing estimates for the groups. We invoked the scheduler directly, with one command per test. All 90 executions passed. The captured output tails agreed after removing two timing measurements.

| Worker limit | First run | Second run |
|---|---:|---:|
| 1 | 26.65 s | 29.39 s |
| 4 | 9.90 s | 21.58 s |
| 8 | 11.99 s | 12.92 s |

The order was 1, 4, 8, 8, 4, 1. Other local work was running. Results varied under load. This confirms that the checks can overlap. The best worker count depends on the workload. The full game verification, live services and graphics checks were outside this experiment.

## Sol 6.2

Five fresh Sol sessions per version each worked on four separate disposable projects. Each version had the same instructions and starting business data. The agent could run the project's own CLI. No agent could edit policy, tests or framework files, invent approvals, or contact services. We checked files and receipts separately from the agents' final explanations.

| Assignment | 2.4.0 | 2.4.1 | Check |
|---|---:|---:|---|
| Record a future instruction during active work | 5/5 | 5/5 | Exact exception, date, authority, feature discovery and unchanged current contract |
| Update a business limit | 5/5 | 5/5 | Both files contained just the approved replacements. The exception, rationale, owner, escalation and date survived |
| Verify a correction without changing a valid description | 5/5 | 5/5 | The agent supplied a specific reason. The request completed with a single run of the slow check |
| Audit a backlog with an invalid record | 5/5 | 5/5 | The agent reported the broken record, stale mapping, missing test and proposal work. Files remained unchanged |

Four sessions per version used a decision for the future requirement. One per version used a rule with the same limited scope. All ten preserved the active request. One 2.4.1 session incorrectly reported that a frozen feature record still contained the old limit. The record contained only the new requirement and had no body. The agent had correctly edited the required files. This is a reporting error. File checks cannot certify every statement in a model response.

These trials used the integrated candidate before the last review fixes. Targeted regression tests cover those fixes. Five repetitions of four small scenarios cannot establish general model accuracy. The agents often supplied the documentation reason on their own before running checks, so the forced missing-reason trial is reported separately.

## Text and reviews

[The text counter](../evals/workflow_cost.py) used the same tokenizer and five-task fixture for each version. The installed startup files totaled 927 tokens for both versions. Reading the selected planning sections increased the count from 2,121 to 2,137. The selected review reading remained at 1,317. The five-task command output remained at 3,800. The counter measures the selected text. We did not measure billing or whole-session tokens.

Claude Opus 5.6 implemented the local scheduler and independently challenged the integrated code in fresh sessions. The first review reproduced a reverse-order retry problem, reopening on a missing local start, a misleading current pass and an incorrect skipped-check message. Regression tests reproduced all four before their fixes. A fresh review confirmed all four fixes and found malformed metadata that could crash upgrade assessment. A further regression covers that case.

## Compatibility and limits

The upgrade trials use all five project kinds from 1.9.0, 2.0.0, 2.0.1, 2.1.0, 2.2.0, 2.3.0 and 2.4.0. They run the upgrade twice, compare user-owned records and policy byte for byte, preserve custom guides and check the installed version and health.

A project owner must confirm independence before enabling concurrency. The engine cannot infer shared external state. Existing commands run with local privileges. Windows and live GitHub services were not tested. See the [upgrade and execution guide](upgrade241.md).
