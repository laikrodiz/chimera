# Chimera 3.6 validation

## Decision

The project setting `parallelism` defaults to `auto`. The Lead can choose waves when the host permits implementation workers, the tasks have independent files and stable interfaces, and the expected benefit justifies the cost. The number of ready tasks and available host slots determine the size of a wave.

## Regression sequence

The unchanged 3.5 implementation passed 156 tests. Of the first ten new tests, nine failed on 3.5 because the command interface and ready list were absent. Sequential fallback already worked. Those failures establish missing functionality. They do not represent nine independent defects.

The new cases exercise disjoint ownership, dependency joins, shared paths, simultaneous assignments, stale Git state, case aliases, changed main files, failed tests, retries, cancellation, release, reopening and sequential fallback. They also check that the old review and final integration requirements still apply. The private Git registry and the worker brief each have a separate regression case.

The [seven-task concurrency test](../evals/waves36.py) runs five file writers with a synchronization barrier in separate worktrees. It holds D and E open until A, F, B, C and G finish. F starts after A. G starts after both B and C. Two integration commands then compete for the journal lock. All seven task checks and the combined check must pass, and the worker directories must be gone. This test simulates the review decisions. The live trials use independent Sol sessions.

The final suite passed 196 tests from source and 196 when the command-line tests used the extracted ZIP. Two routing tests still import the source modules. The package demo rejected a stale approval. The previous host-policy mutation suite rejected all 2,880 generated changes. The upgrade probe preserved local content when installing over 3.5 for all five project types.

## Project settings and role names

The [policy tests](../tests/test_parallel_policy.py) exercise the default for new and existing projects, invalid values, job overrides, an amended plan, sequential fallback, newly unlocked tasks, and Verifier assignments in compact responses. The tests use simulated reviewer decisions. They check that the plan reviewer cannot supply result evidence.

A separate check ran a two-task project through the installed command with all nine combinations of `parallelism` and `independent_review`. For each parallelism mode, review `off` finished as `CHECKED` and both `auto` and `on` finished as `VERIFIED`. With parallelism `off`, the engine rejected `wave`. With `auto` and `on`, the test driver launched two worktrees and integrated the results out of order. All nine cases passed.

## Automatic selection with Sol 6.2

The [five requests](../evals/auto36.py) give the model software requirements. None mentions parallelism, worktrees or a worker count. The launcher permits helpers. Each disposable Git project uses the installed defaults for both parallelism and independent review. The [grader](../evals/grade_auto36.py) checks that the original request and automatic mode remain in the journal and that the Lead and its children use `gpt-6.2-sol` at medium effort.

### How to interpret the trials

- Scheduling and freight each have three independent modules and a fourth that uses all three. The time-series task starts with a shared module, then has three independent algorithms. For these projects, the test expects at least two Engineers to work concurrently.
- Two string helpers cost little to implement. The meter pipeline has ordered functions that share one file. Both should stay sequential. Independent reviewers do not count as Engineers.
- The grader matches each Engineer's tool calls to a unique worktree, a source edit and a passing integration step. It checks the intersection of their session times and the narrower interval between each Engineer's first and last tool calls. These intervals include time between calls. They do not measure simultaneous processor use.
- The grader checks role names, original files, current completion evidence, all recorded task and combined checks, and removal of worker directories. [Separate application tests](../evals/auto36_checks.py) run outside the model's workspace. These checks cover selected behavior. They cannot prove all requirements or execution costs.

### What changed during testing

1. **Initial build.** Sol listed three independent tasks for both scheduling and freight but built both projects sequentially. The plan showed one active task. The Verifier received the new build instructions when it approved the plan. The Lead could miss them.
2. **Plan preview.** The Lead saw which tasks would be ready after approval. Freight used three Engineers. Scheduling stayed sequential. The time-series case, added at this stage, also stayed sequential after the common module passed.
3. **Required choice.** The engine rejected sequential steps without a reason when multiple tasks were ready. Both scheduling and freight used three Engineers. Sol still skipped parallel work on time series. It incorrectly concluded that a read-only Git directory prevented worktrees. A recorded reason alone did not prevent that error.
4. **Worktree guidance.** The Lead and Verifiers now see that Chimera writes its own worktree registry. They also see that the final combined check alone creates no build dependency. The engine still requires real prerequisites to pass before assignment.

### Final automatic selection trials

The same archive ran all five cases. Its SHA-256 was `add1989029e8b14a7a24cbb4b7b71d4dd9dc4ff94968b4e84e839cd89f74281e`.

| Project | When implementation started | Peak Engineers | Three-way overlap between first and last tool calls |
| --- | --- | ---: | ---: |
| Studio scheduling | Three modules before the combined planner | 3 | 27.12 s |
| Freight | Three modules before dispatch | 3 | 30.16 s |
| Time series | Three algorithms after the shared module passed | 3 | 18.05 s |
| String helpers | The Lead recorded that each change was one line | 0 | — |
| Meter readings | One cohesive change in a single file | 0 | — |

The three larger projects used nine separate Engineer sessions in total. Each wave used three different worktrees. On the time-series project, the Lead integrated the algorithms and then reopened one for a small correction. It kept the other implementations and repeated their checks. No extra Engineers were needed for that repair.

All five projects passed the external checks and had a current completion receipt. Four finished as `VERIFIED` with separate plan and result Verifiers. The meter pipeline finished as `CHECKED` with no helpers. All nine Engineers used the expected task names. The time-series Verifiers found interpolation errors for extreme values. Freight needed a change for long input fields. A fresh Verifier corrected an erroneous expected charge in a review test after the previous session was interrupted.

The [19 trial records](auto36.csv) include all four builds. The earlier required-choice time-series run hit the 540-second limit during its fourth result review. Its external checks passed, but the project remained in `REVIEW`. The table leaves token counts blank for this timeout and the final freight run with an interrupted helper. A passing selection or behavior check alone does not count as completion.

These five runs test automatic selection on one host. The benchmark explicitly permitted helpers. The Lead still judges effort, declares dependencies and supplies reasons for exceptions. A host that prohibits subagents cannot run concurrent Engineers. Other projects may give different results. Trials overlapped on the same host, and some needed repairs. Use the timing data to check concurrency. It cannot establish that parallel work saved time or tokens.

[Reproduction commands](../evals/README.md#automatic-selection-with-sol-62)

## Live evaluation

The [fixture](../evals/live36.py) asks for three independent Python modules and a fourth that uses all three. The application request, original source, tests and model settings are the same in both arms. Only the execution instructions change. The parallel arm explicitly requests concurrent Engineers. This measures the ability to follow that instruction. It cannot establish whether a model will choose waves appropriately without a request.

The [external grader](../evals/grade36.py) checks 1,555 input sequences per implementation. The cases include empty input, negative values, repeats, zero totals, tied counts and iterators that can only be consumed once. It checks preserved files, a current verdict, four completed tasks, the combined check and both review decisions. These inputs exercise one small project. They are not independent projects.

Each run uses gpt-6.2-sol at medium effort. The main token measure adds uncached input and output across the Lead and every helper, including retries. The total includes cached input. The counts measure token use, not price. Elapsed time includes setup inside the model session, review and any retries. Runs shared local resources and network conditions varied. A single pair cannot establish a typical speedup or a general precision rate.

### Earlier 3.6 wave benchmark

These trials predate the project-level parallelism setting and Verifier naming. They compare explicitly requested execution modes. They do not measure the new automatic choice or how a host displays Verifier names.

Both runs passed all 1,555 input sequences, all four task checks, the combined check and both independent reviews. The parallel run retired all three worktrees. Both projects used the contents of the same ZIP, SHA-256 `d579ae4aeaba867fcfb6a63bccb7ad065fe4e1f63c698613d59572fff14c9034`.

| Execution | Sessions | Uncached input and output | All tokens | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| Sequential | 3 | 115,085 | 838,669 | 172.11 s |
| Parallel | 6 | 147,924 | 2,003,028 | 228.43 s |

The parallel run took 32.7% longer and used 28.5% more uncached input and output. The three Engineers used 30,803 of those tokens. The Lead used 67,168 in parallel and 53,039 in sequence. Reviewers used 49,953 in parallel and 62,046 in sequence.

The three Engineer sessions lasted 31.51, 29.97 and 28.62 seconds. Their start times were 0, 8.20 and 17.86 seconds relative to the first. All three overlapped for 13.65 seconds. Session times use the local session start and completion timestamps. The two reviewer sessions totaled 100.81 seconds in the parallel run and 57.73 seconds in the sequential run. That difference accounts for about 43 of the 56 extra seconds. The timings do not isolate the cost of the scheduler.

Sol corrected a duplicate integration check before starting the parallel plan. In the sequential run it retried a malformed helper call. The reported totals include these retries. Both final runs overlapped each other in time.

### Development runs

These were separate builds of 3.6. They used the same application request. Do not combine them with the final run to estimate a typical improvement. All four outputs passed the external behavior checks.

| Candidate | Execution | Sessions | Uncached input and output | All tokens | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: |
| Initial | Sequential | 3 | 60,075 | 692,267 | 159.43 s |
| Initial | Parallel | 6 | 172,961 | 2,219,937 | 214.88 s |
| Private registry | Sequential | 3 | 69,952 | 1,021,504 | 169.71 s |
| Private registry | Parallel | 8 | 154,426 | 2,057,914 | 228.15 s |

## Development findings

- The first candidate tried to register worktrees in the main Git metadata. The workspace sandbox rejected that write. The model copied Git metadata to finish the pilot. The next candidate instead created a separate bare Git registry in the project's ignored local directory. It reads existing Git objects and leaves the original Git metadata alone.
- In the next trial, two support agents declined to edit. Sol replaced them with implementation workers. A check also exited before producing the required assertion evidence. Chimera blocked integration until the check was corrected. The revised package tells the Lead to select workers with write access and supplies check instructions for each assignment.
- Reusing a task check as the integration check caused rejected starts during development. The engine requires a distinct combined check. A rejected start creates no accepted task evidence.

[Reproduction commands](../evals/README.md#matched-sol-62-wave-trials)
