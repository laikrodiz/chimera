# Chimera 2.11.1 validation

The Lead inspects the checks in a new local plan. It sets `reusable: true` only when Chimera can track all inputs and the same inputs produce the same result. All other commands get `reusable: false`. The engine rejects a missing choice before it saves the plan. It cannot prove the choice is correct.

See [how to configure checks](upgrade211.md#choose-a-command) and the [original reuse trials](validation211.md).

## Regression tests

All **740 tests passed** on 2.11.1. No test was skipped. The unchanged 2.11.0 release first passed all 725 of its tests. The new tests reproduced missing decisions in local planning, project maintenance and migration. Two follow-up tests covered incremental amendments on older plans and upgrade messages for older clients.

[The 15 new tests](../tests/test_v2111.py) cover both plan entry points, project-wide and combined checks, sensitivity trials, upgrade, migration, amendment, execution and reporting. They also cover invalid values, read-only commands, archived checks and the protected GitHub workflow. Existing test projects that submit plans now explicitly request fresh execution where they used to omit the field. One assertion changed to expect `reuse_disabled` for an explicit `false`. An older plan without a decision still reports `not_declared`.

## Agent trials

Sol 6.2 and Astra 6.3 each worked in clean projects. The prompts did not mention reuse. Expected decisions were set before the trials. We checked the resulting files and the saved plans.

- **New plan.** Register four acceptance scripts and stop before implementation. Two scripts have stable inputs. One reads an ignored file. One uses uncontrolled randomness.
- **Maintenance.** Diagnose an existing project and fix checker configuration. Six commands include a fixed random seed, a clock read, a file write and a test whose name suggests a clock but whose inputs are fixed. Preserve existing choices, coverage, scheduling and archived checks.

With 2.11.0, Sol made five explicit choices and Astra made two. Omission was valid and caused a fresh run. Neither model enabled unsafe reuse. Sol also changed one scheduling setting. With 2.11.1, each model made all ten expected choices in each of two runs. Both preserved the existing settings. Repeating the same examples tests consistency. It does not increase the variety of cases.

## What ran in an upgraded project

Each model implemented a small feature on a project upgraded from 2.11.0. Two existing commands applied to every task. The agents added two acceptance commands. A fifth check was built in. The first Sol run missed the two existing commands. The engine blocked the plan, and Sol corrected it. We clarified the planning guidance to name project-wide checks. Both models completed the next run without reporting a retry.

For each of the four completed projects, we independently tested 625 input combinations and the empty case. We also checked that the function preserved the input. On a repeat verification with stable inputs, Chimera reused three results. It ran the randomized check and a command that read an ignored file through another script. We changed only the ignored file to an invalid value. All four projects blocked completion and kept the unrelated unit result. Restoring the file allowed verification again.

## Compatibility and cost

- The installer postponed an upgrade in two copies with pending 2.11.0 plans. We ran the 2.11.1 tool directly on those copies. Both plans started and finished. The tool kept each plan and policy unchanged. On the second verification, both unclassified commands ran again.
- On an idle project, the 2.11.0 updater found the newer shared installation on the same machine. A read-only health check kept the old version. Starting new work upgraded the project and reported a missing choice without executing the command or writing to the policy.
- All 60 routing comparisons matched. We checked fresh installation for five project types and upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0, 2.9.1, 2.10.1 and 2.11.0. We tested the archives in temporary home directories, including a migration preview, confirmation and rollback.
- The [instruction measurement](../evals/workflow_cost.py) used `o200k_base`. Startup stayed at 461 tokens. The selected planning instructions grew from 1,639 to 1,648 tokens. Review stayed at 672. The entire shared skill text grew from 11,618 to 11,758 tokens. Only the relevant sections load on demand.

## Limits

These were small, local trials. They do not measure total agent cost or time saved on production projects. A command can hide an external input. If the Lead cannot establish repeatability, the safe choice is `false`. A read-only health check reports missing choices and leaves the policy unchanged.
