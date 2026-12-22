# Chimera 2.4 engineering report

Codex led implementation and testing. Claude Opus 5.6 challenged the design, tested successive builds in disposable projects and independently checked the results. The comparison uses the published 2.3.0 source at `bc6c471`.

**Recommendation.** Keep the small-change path, the existing independent review rules and the final check after approval. Use 2.4 for better evidence when a project changes environments or business rules. Expect about the same command time as 2.3. This study did not establish a general gain in model accuracy or creativity.

## Independent review

Claude Opus 5.6 gave this closing opinion after checking the last two fixes.

> I checked the final changes separately and endorse Chimera 2.4 for release. The last two issues I raised are fixed without weakening any approval step. In the final trials, both models completed all 14 small tasks, and both reviewers caught a missing business exception and an event-order bug that the supplied checks had missed. Models without Chimera also passed every independent outcome check, so these trials do not show that Chimera improves model quality or creativity. Its processing time is roughly the same as 2.3.

Opus identified false failures when a project rebuilt a test program, missed package upgrades through console scripts, reopened deliveries and a planning rule that blocked adding a required file. The first documentation check also missed changed numbers and short deleted exceptions. We reproduced those problems and added regression tests before accepting the fixes.

## What the engine now checks

| Situation | Verified behavior |
|---|---|
| A check uses a different interpreter or a virtual environment changes | The previous local result cannot support delivery under the changed environment. Switching back can restore freshness. |
| A tool version command changes or fails | An explicit check cannot confirm the previous result. Status and handoff do not execute the command. |
| A reviewed software result changes environments | The old plan remains. A new result needs fresh independent evidence. Runtime changes cannot clear a rejection. |
| A project adds an environment input | Work can continue. The next verification includes the input. Removing an existing obligation requires explicit recovery. |
| A record changes from 500 to 5,000 or loses an exception | The Lead and Verifier see the record and a comparison. The reviewer decides whether the change is valid. |
| A record has a long paragraph | The excerpt starts near the first difference. Later differences can fall outside it. Read the full original and current text. |
| A script edits verified inputs | The final scan can prevent completion. A version command that changes project files during delivery blocks delivery. |
| Work is already delivered | A runtime switch or upgrade can change what current evidence establishes. It does not reopen the delivery. |

### End-to-end reproduction

We used disposable Git projects. We ran `finish`, changed one input, read status and handoff, attempted delivery in a copy and reran the actual test. The changed program or tool failed its test in each negative case.

The 2.3 local path allowed seven stale deliveries. The 2.4 path blocked all seven. The cases covered a Python 3.13 to 3.14 switch, a switch of the check interpreter alone with and without a version command, an in-place `packaging` 26.3 to 26.4 upgrade with and without a command, a declared Ruff 0.17.5 to 0.17.7 change and a declared file outside the task's owned paths. The unchanged control delivered successfully. A changed source file blocked delivery in both versions.

This is selective detection. Virtual environment checks use `pyvenv.cfg` and installed distribution directory names. An external executable is identified by its resolved path and file metadata. Inside the project, a build may recreate an executable at the same path. A wrapper, a global package, a package under `node_modules` or an edit that preserves a version can escape these checks. Configure trusted read-only [environment checks](../.agents/skills/chimera/references/records.md#verification-environment) for important dependencies. Local checks and witnesses retain the user's operating system privileges.

## Matched model trials

The comparison used Sol 6.2 and Astra 6.3 at medium effort. Each model worked without a framework, with 2.3 and with 2.4. Each lane had 14 disposable repositories. A session handled up to four assignments. We used the same requests, starting source and outcome checks. Framework runs used their installed workflow. No agent could approve its own work. The three planning assignments ended before implementation or review.

| Assignment group | Cases per model and configuration | What was checked |
|---|---:|---|
| Covered changes | 3 | Minute padding, one heading and one label. Fixed checks stayed intact. |
| Implementation | 6 | Early stopping, stable sorting, hold deductions, two event sequences and a changed pickup limit with exception, escalation, owner and effective date. |
| Planning only | 3 | Separate outcomes and combined checks for two functions in one file. Included privacy and event ordering. |
| Local copies of existing libraries | 2 | PyYAML 6.0.3 location formatting and `packaging` 26.4 version comparison. Checked output compatibility, boundaries and invalid inputs. |

Both models met the common outcome checks on all 14 assignments in each configuration. That covers 11 implementations and three plans. The stock plans had looser structural checks. Chimera required separate task records, ordering, integration checks and the applicable proof. The two library exercises used installed source snapshots. They did not run upstream continuous integration or measure long-term development.

**Scoring correction.** The first scoring pass flagged one 2.3 Astra run for inspection. For the revised pickup limit, the agent used the business rule and document routes. It tested the new boundary and preserved the business terms. It did not supply the extra evidence from rerunning a bug test against the old implementation. We separated that extra proof from the common outcome score for every lane. The 2.4 runs supplied the extra proof. This single difference does not establish a quality improvement.

**Independent review exercise.** In three separate prepared results per model, the project checks passed. Both models rejected a missing exception and owner referral. Both also rejected a superseded selection that incorrectly returned `[1, 2]` instead of `[2]`. Both approved a shorter description that kept the rules. We checked the recorded decisions and reran `finish`. Only the approved case got a receipt. These were 2.4 trials without a stock or 2.3 control.

The matched comparison comprises 84 assignments. We also repeated the two 2.4 lanes and the reviewer cases after revising the guides and record comparison. The last model runs preceded two presentation fixes for long paragraphs and partially started requests. These fixes have separate automated regressions. Repeats use the same tasks and do not increase the number of unique cases.

## Reading and command cost

The counts use `o200k_base` on the installed startup files and selected sections. Each section counts once. These numbers exclude chat history, user files beyond the fixture, model output and most tool output. They are reading budgets, not billed tokens.

| Selected reading | 2.3 | 2.4 |
|---|---:|---:|
| Startup alone | 927 | 927 |
| Covered edit | 1,164 | 927 |
| Recorded planning | 2,396 | 2,121 |
| Verifier entry | 1,453 | 1,317 |

The covered edit saves 237 tokens if the agent skips the optional build guide. Reading it still costs 1,164 in total. Additional risk instructions, required records and actual tests still apply. In a separate five-task fixture, selected command output fell from 3,812 to 3,800 tokens. This is a small difference.

We timed alternating local Python command runs on one Mac after warmup. These medians include interpreter startup and the fixture checks. They exclude model inference. The candidate had the same guidance and checking behavior as the model rerun, before the final two display changes.

| Operation | Measured runs per version | 2.3 median | 2.4 median |
|---|---:|---:|---:|
| Direct `finish` | 30 | 267 ms | 270 ms |
| Plan, start and finish one feature | 24 | 434 ms | 443 ms |
| Empty board | 20 | 132 ms | 134 ms |
| One five-task request | 13 | 327 ms | 335 ms |
| One 16-task request | 13 | 699 ms | 691 ms |

Most operations took slightly longer. The 16-task board evaluated the combined request once instead of 16 times. Its calls to collect required records fell from 304 to 64. File scans and other work still take time. We measured no meaningful general speedup. Projects that enable version commands pay for those commands. We did not time large projects.

The engine grew from 9,071 to 9,280 Python lines including adapters, about 2.3%. The added runtime and business evidence checks account for the tradeoff. The installed framework gained no dependency, role, setting or extra happy-path command. Assessment reuse stays within one command. The engine still rescans after tests and repeats verification after approval.

## Reproduce the checks

From the source root, with the project dependencies installed, run

```sh
python3 tools/chimera.py doctor
python3 -m unittest discover -s tests -t tests
python3 -m unittest discover -s tests/adversarial
python3 evals/workflow_cost.py
```

The last command needs `tiktoken` for measurement only. See [the 2.4 tests](../tests/test_v240.py) and [upgrade and recovery instructions](upgrade24.md). The model exercises and local timing trials were separate from the automated suite.

**Final result** · Codex ran all 392 regular tests in three groups and all 48 adversarial tests. All 440 passed. The project diagnostic and skill link checks passed. Opus independently passed 390 regular tests and 48 adversarial tests before the two presentation fixes. It ran all 38 tests in the 2.4 file after those fixes.

The package checks covered five new project types and 30 upgrade combinations. Each upgrade ran twice. These combinations used 1.9.0, 2.0.0, 2.0.1, 2.1.0, 2.2.0 and 2.3.0. Owner files and task records stayed intact. Four more trials used real 2.3 evidence with and without review, both before and after delivery. Replaying 24 archived plans preserved their earlier request, task, route, check, integration and review fields. The new private description text is an addition. A separate comparison of 20,000 simulated failure histories preserved the escalation decisions and counts.

Workstation checks used a temporary home with four skill discovery paths. We did not upgrade any real project or shared skill.
