# Chimera 2.12.1 | Local verification and upgrade notes

This patch separates what an agent may edit, what can change a check result, and whether the whole request has current approval. The existing commands and review settings still apply.

## Before upgrading

Use the [normal upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish pending work with its installed engine. Preview the upgrade and read the notices from `doctor`.

- Review patterns containing `**/`. They also match zero intervening directories. For example, `src/**/*.py` includes `src/a.py` and `src/utils/a.py`. Check the effects on ownership, risk rules, exclusions and coverage.
- For a new local plan, an external sensitivity command must exit 1 and print the signal shown by `plan` as its final line only when it detects the intended defect. For one criterion this is `CHIMERA_SENSITIVITY AC-1`. A shared control lists all applicable criterion IDs in order, for example `CHIMERA_SENSITIVITY AC-1 AC-2`. Never print it for a crash. Built-in checks validate their sample separately. Legacy and GitHub command controls retain their exit-code convention.
- Direct `finish` compares the working tree with the current Git commit. Passing checks on a clean tree say nothing about earlier commits. A small covered edit to an existing component can take this path. Check its description. If the behavior changes or the documentation is uncertain, make a plan.
- Protect acceptance tests. Report edits to existing proof tests. A refactor must still satisfy the original tests. For an authorized test correction use [an amendment](upgrade26.md#when-verification-expands) with `--revise-test` and fresh review. For a feature, compare any revised test with the actual requirement. The engine cannot judge whether an assertion is strong enough.
- Treat `Keep` in an amendment as preservation of work. A check that can read a changed record may need to run again. A rejection can be reconsidered when the relevant evidence is corrected. Changing only a name or timestamp is insufficient.
- For authorized delivery, run a combined `finish`, compare the exact package contents and target with existing evidence, then verify the delivered version and access. A changed environment, missing build or different destination can require new work. Finish delivery before upgrading the checker. A prior undelivered result may need a fresh plan after an upgrade.

## Limits

Local isolation is for testing trusted code. An isolated trial may use the project's Python interpreter with a separate working directory. Editable installations that can import live source can block a trial. Use a clean environment. A bounded private copy can supply self-contained Node dependencies. Large or linked installations can require a smaller test bundle. Arbitrary scripts can read undeclared inputs. Include external inputs in the environment definition and disable reuse if repeatability is uncertain. Ignored files found through a wildcard can be generated during checks. They invalidate cached measurements. Name important inputs explicitly to bind them to a review. For a build, declare `outputs`. If a pattern includes more than 10,000 hidden files, use a narrower path.

## Validation

The original 2.12.0 suite passed all 765 tests. Two fixtures needed updates. The bytecode test now checks the limited clean-tree verdict. The sequence mutant now reports the intended failure explicitly. The [additional cases](../tests/test_v2121.py) use disposable repositories and synthetic review decisions. The first 812-test suite passed with zero failures, errors or skips. This includes 47 new cases. Seven of the new tests address generated files and Python environments raised in the final review. All 60 routing comparisons matched. Installation checks covered five project kinds, upgrade previews, preserving local policy, repeating an upgrade, and automatic update before new work.

### Follow-up on instructions

Two more tests cover the instructions visible to each role and a complete collection, witness, approval and cleanup. Of 814 tests, one caught missing guidance about incomplete builds. After restoring that guidance, all 14 tests that read the planning instructions passed. Startup stayed at 461 tokens. The model trials below predate these wording changes.

In a separate two-worker software trial, each collection ran its task check on staged files and again in the main project. After the second collection changed the project, combined verification reran the first check, reused the second and ran the joint check. Repeating verification without edits reused all three. Changing only the README reran all three commands. The engine cannot infer every file a command might read.

Both worker copies cleared on success. In a second trial, one ignored log outside managed scratch kept that entire worker copy. The other worker wrote its log in scratch and its copy cleared. Repeating verification did not remove the retained copy. These trials measured command execution and file retention. They did not measure agent compliance or total time saved.

### Repeat verification

On macOS, Python 3.14, five alternating warm pairs, with one initial run per build. Use [acceptance_cost.py](../evals/acceptance_cost.py) from the candidate checkout with the path to the 2.12.0 source as its argument. Both versions ran zero new checks on the unchanged request.

| Measurement | 2.12.0 | 2.12.1 |
|---|---:|---:|
| 12 tasks and 500 reference files, median seconds | 1.027 | 0.655 |
| Full file scans | 13 | 2 |
| Reads of the shared inventory | 428 | 2 |
| Five-task submission response, tokens | 1,112 | 732 |
| Five-task private state, logical bytes | 116,078 | 44,293 |
| Allocated 512-byte file blocks | 320 | 184 |

In a separate five-task stress test on the preceding review build with 20,000 reference files, the median fell from 11.485 to 7.355 seconds. Individual times varied substantially. These trials measure the command only. The [five-task repeat benchmark](../evals/verification_cost.py) with 1,000 reference files and a 32 MiB asset used three scans instead of seven. A reviewed result now names the recorded reviewers. Its repeated output increased from 80 to 86 tokens. The complete scripted workflow with five briefs grew from 5,937 to 5,947 tokens. Startup stayed at 461. Selected planning text dropped from 1,661 to 1,649. Review text stayed at 672.

In one two-worker trial per copy method with a 4 MiB asset, retained private files fell from 61,371 to 46,737 bytes. Peak sampled logical size including temporary staging rose from 14,569,726 to 14,634,571 bytes. Both worker copies retired on success with native cloning and with forced ordinary copies. Logical lengths and block counts cannot establish exclusive physical savings on a copy-on-write file system. No Linux host was tested.

### Model trials

Sol 6.2 and Astra 6.3 each worked on the same six scenarios in separate fresh sessions per group of three and per version. Each scenario ran once per model per version. We captured command output and timings for all attempts. The small sample and varying machine load limit conclusions.

- On 2.12.0 both models wrote correct code for a spelling edit, a queue repair, and a two-feature request. The engine blocked the edit and repair. Both models completed all three on the first 2.12.1 candidate. The same hidden behavior checks passed on both versions.
- On the second candidate both models amended only the requested fare, preserved the route, approved the corrected observation after checking the attachment and document, and delivered once to a private simulator. The original build blocked both corrected reviews. The model runs changed Python environments, which correctly caused fresh builds. A separate constant-environment control reused the measured package. Altering or removing it made delivery evidence stale.
- Across the two groups, the models completed 6 of 12 scenarios on the baseline and 12 of 12 on the candidates. Command output across all attempts was 9,597 and 9,699 tokens, respectively. These counts use o200k_base. Session-wide uncached usage and billing were unavailable. The observed command intervals varied by model. No general reduction in total model cost or elapsed time was established. No live deployment was performed.
- On the final engine we replayed the four sets of coding solutions and their task records in fresh projects. All 12 project replays passed. The four unchanged two-feature requests each reused all three checks. An incorrect bin calculation then invalidated every affected handoff and failed verification. Separate unchanged-environment trials confirmed reuse of the exact approved package and a single installation in a private local simulator.

### Interpreting the numbers

The time and storage results describe the fixtures and commands above. Both models completed more work. The higher total output across the model trials includes recovery from earlier failures and completed reviews. The development package also grew. The installed skill and its engine occupy 669,665 logical bytes compared with 643,172 for the baseline, excluding private recovery files. The engine is tested on macOS, with a forced copy fallback for the workspace trial. Neither trial measures Linux performance or production deployments.
