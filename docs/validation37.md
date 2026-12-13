# Chimera 3.7 validation

## Decision

Use one Lead for implementation by default. Keep independent review on `auto`. An explicit `parallelism: auto` lets the Lead choose a wave when it expects a clear time benefit. An explicit `on` directs it to launch Engineers when possible. The engine can enforce declared dependencies, file ownership, evidence and project settings. The Lead estimates the cost of coordination. No task count determines that cost.

## Regression tests

The 3.6 source passed all 196 existing tests before the change. New tests exposed three problems. The earlier instructions treated separate modules as sufficient reason for a wave, directed the Lead to dispatch newly ready work without reconsidering the cost, and did not explicitly tell the Verifier to use current project checks without rerunning them unnecessarily. The tests for new projects and policies with no parallelism setting also failed before the default changed.

The [policy tests](../tests/test_parallel_policy.py) exercise the choice after plan approval, a prerequisite step and integration. They include a partial wave, a single ready task, sequential completion, required independent testing, and explicit modes. The [installer tests](../tests/test_install.py) check each saved setting and the independent review default. The [worktree tests](../tests/test_waves.py) use explicit `auto` so they still exercise parallel execution.

The final suite passed 204 tests from source and again using the packaged command. Two routing tests use the source modules in both runs.

The seven-task concurrency probe used five simultaneous writers. It checked a newly ready successor, a join, and competing integrations. The package demo rejected stale evidence. The policy mutation suite rejected all 2,880 generated changes. The upgrade probe preserved project files and history for all five project types from both 3.5 and 3.6.

## Final 3.7 comparison

The packaged command used archive SHA-256 `cab597b6a8e0f33fffdd243cc6d840ddd0d6df92ba9eb39147956b5eeaa00f92`. The sequential arm used the unmodified installed policy. The other arm set `parallelism: on`. Each pair started with the same 46 project files apart from that setting. All six runs finished as `VERIFIED`, passed the external checks and removed all worker directories.

| Workload | Sequential | Parallel | Peak Engineers | Sequential tokens | Parallel tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 121.20 s | 158.65 s | 2 | 78,396 | 112,616 |
| Medium | 235.08 s | 212.95 s | 3 | 75,268 | 119,129 |
| Large | 431.81 s | 299.63 s | 2 | 148,844 | 126,849 |
| Sum | 788.09 s | 671.23 s | | 302,508 | 358,594 |

Parallel execution used 18.5% more tokens across the three requests. The sum of elapsed times fell 14.8%. An error in the first sequential transit review accounts for much of the difference. The Verifier wrapped each field in an iterator, including trip names that must be strings. The implementation correctly rejected those inputs. Chimera recorded the failed measurement, required a challenge and obtained a second independent review. The code did not change. Both reviewers count toward time and tokens.

| Time between plan approval and first result review | Sequential | Parallel |
| --- | ---: | ---: |
| Small | 31.08 s | 75.36 s |
| Medium | 104.56 s | 92.13 s |
| Large | 149.18 s | 165.06 s |
| Sum | 284.82 s | 332.55 s |

Only scheduling reached the first result review sooner with Engineers. It saved 22.13 seconds end to end and used 58.3% more tokens. On transit, the Lead finished the common task before assigning two independent tasks. This parallel build took 15.88 seconds longer before review. Across all three projects, the build intervals totaled 16.8% more time in parallel. They include integration and tests. The default favors predictable token use and avoids worker overhead when the time benefit is unclear.

## Sol 6.2 method

The [requests](../evals/live37.py) do not name a mode or worker count. A launcher permits helpers. Each trial starts from a fresh Git project. It uses `gpt-6.2-sol` at medium effort for the Lead and all helpers. The paired projects use the same archive, project files, original request, review policy and check commands. Only `parallelism` changes.

- The **small** request covers two one-line string helpers with a composition test.
- The **medium** request covers three scheduling algorithms and a planner that combines them.
- The **large** request covers journey selection, occupancy intervals, vehicle allocation and an integrated transit analysis. This is the largest of the three Python projects. It is still a small library compared with a production application.

The [external checks](../evals/checks37.py) cover whitespace, empty input, interval boundaries, room reuse, dependency ordering, invalid inputs, ties and long chains. The transit checks use 240 seeded examples with exhaustive path search on small graphs, a minute-by-minute occupancy reference and a simple vehicle scan. The model cannot see these tests in its project. They check selected behavior and cannot prove every complexity bound.

The [grader](../evals/grade37.py) checks the current verdict, preserved source, individual checks, combined scenario, independent reviews and actual worker sessions. It associates each Engineer with edits in an assigned worktree and a passing integration. Peak counts exclude the Lead and Verifiers. Pair overlap measures the largest intersection between two Engineers' first and last tool calls. Time between calls includes model processing and waiting.

- Elapsed seconds cover the entire model session, including coordination, review, corrections and retries. They exclude fixture setup and external grading.
- Build time runs from the end of the last plan review to the start of the first result review. Reviewer time sums all Verifier sessions. Other Lead work and gaps mean these columns do not add up to elapsed time.
- Tokens sum uncached input and output across the Lead and helpers. An interrupted helper leaves the total blank. A missing value is never treated as zero.
- Reopenings count explicit task reopens. They do not measure all defects. Independent reviewers sometimes find different issues, and reviewers can make mistakes.

## Baseline on 3.6

One pair per workload used the unchanged 3.6 archive. The Lead completed the same number of tasks in each pair. The time figures include repairs.

| Workload | Sequential | Parallel | Peak Engineers | Sequential tokens | Parallel tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 114.46 s | 124.57 s | 2 | 69,145 | 64,683 |
| Medium | 211.53 s | 280.69 s | 3 | 114,671 | 166,181 |
| Large | 303.17 s | 454.29 s | 2 | 127,220 | Incomplete |

All six projects finished as `VERIFIED` and passed the external checks. The medium and large parallel runs each reopened one task. The first result Verifier on the large parallel run was interrupted. Its replacement approved the corrected result. The interval between reviews was longer for the parallel run in each pair, even before counting result review.

## Automatic selection in the 3.7 candidate

In a separate trial of each request with explicit `auto`, Sol kept implementation sequential. All three projects passed the external checks and finished as `VERIFIED`. Sol retained two tasks in the small project and four in each of the others. It recorded reasons for sequential execution in all three projects. These requests provide no evidence for a specific size at which `auto` should switch to parallel execution.

The candidate used the new cost guidance before the installer default changed. Its results are separate from the matched comparisons. The [trial records](benchmark37.csv) identify each archive by SHA-256.

## Limits

These are single observations per mode, workload and build. Trials shared a host, and model and service latency varied. A timing difference includes planning, implementation choices and any retries. It does not isolate a scheduler cost or establish a universal break-even point. Work that involves long independent builds or slow external tests can behave differently.

[Reproduce the trials](../evals/README.md#matched-37-workloads)
