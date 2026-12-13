# Chimera 1.8.1 validation

The baseline is the local 1.8.0 package with SHA-256 `6087c90dc2cd1c6271479a83d122ebee2844d0d2eb402333319ee7d83e6fb061`. The two builds use the same commands, roles, project formats and approval policy.

## What changed

Plan each useful outcome for an Engineer who has no chat history. Each task describes its own purpose, boundaries, interfaces, prerequisites and checks. Choose who builds it after planning. Order shared writes. Reserve the combined command for the whole request. One defect with two symptoms can still have one task.

The engine checks the plan and the recorded dependencies. The Lead still decides what constitutes a useful outcome. Chimera cannot deduce a missing dependency or decide whether a description is true just by reading a list of files.

## Regression tests

The 1.8.0 baseline passed 207 unit and command tests and 48 adversarial tests. The 1.8.1 candidate passed 216 unit and command tests and the same 48 adversarial tests. The [nine new tests](../tests/test_v181.py) cover planning instructions, related task context, validation of all plan members, Git detection, live checks, stale approvals and scheduling after a prerequisite finishes.

During an Engineer trial, `ready` with an explicit list of IDs selected an accepted task again. Its path blocked the next task that used the file. The new test reproduced that error with and without a slot limit. The scheduler now omits finished tasks from a selected wave. It still checks active work outside that selection.

## Sol 6.2 trials

The same software request ran in clean repositories with two execution preferences. A selector and an aggregation function shared one file. A formatter in another file had to exclude private values. The request also required public documentation, a combined test, input preservation and an unchanged synchronization module.

- Both baseline planners chose three outcomes and ordered the shared file. An early candidate added an unnecessary dependency in the sequential plan. We clarified the difference between prerequisites and combined verification.
- In the next pair, both plans had the correct dependency structure. Independent review rejected the sequential plan twice. First, one task invoked integration too early and its test did not detect a disclosure to console output. Then the reviewer found that the tests accepted unrelated documentation. The Lead separated the checks, covered both output streams and specified what the result reviewer must confirm for each public function.
- Three fresh Sol Engineers received separate briefs without the planning conversation. Each edited only the assigned file in a rolling copy. The Lead collected the results, reconciled component descriptions, reran the combined checks and obtained independent approval with an executable witness. A later change to the shared file forced a new reconciliation of the first task. A separate copy with a changed synchronization module failed.
- In a blinded result review, all five project checks passed with a false description of order, zero handling and input changes. A fresh Verifier rejected the result. A separate Verifier approved the correct copy. The approval policy was unchanged.
- A separate repair exposed one incorrect arithmetic rule through two public functions. Sol kept it in one task. Both regression tests failed on the original code and passed after the repair. The example project's general description of return types conflicted with those two existing functions. The repair preserved their numeric interfaces.

### Comparison after the scheduler fix

After two independent plan rejections and a fresh approval, the sequential Lead ran `ready` with all three IDs and one slot before each task. The scheduler selected the correct task each time. The Lead updated both component records. A fresh result Verifier checked the public documentation and ran 1,555 input combinations. Both execution paths reached `REQUEST VERIFIED` with independent plan and result approvals. Both implementations passed the same 500 additional seeded inputs. These covered duplicates, repeated references, case, whitespace, Unicode, empty values, large signed numbers, zero totals, privacy, input preservation and both report pipelines.

Two more fresh Sol sessions planned the original request after the scheduler fix. Both produced the same three outcomes and only the required shared-file dependency. We then ran the automated task checks with just each task and its prerequisites implemented. Both plans passed. In contrast, the 1.8.0 sequential plan also required integration during the formatter's task check, which failed when the stock functions were absent.

We ran the generated commands on a correct control and 16 single-defect variants, separately from the review process.

| Deliberate defect detected by the generated commands | 1.8.0 sequential | 1.8.0 parallel | 1.8.1 trial sequential | 1.8.1 trial parallel | 1.8.1 final sequential | 1.8.1 final parallel |
|---|---:|---:|---:|---:|---:|---:|
| Selection, order, duplicates, input edits, arithmetic, signs or private fields in the result | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 |
| Private value printed to the console | No | No | Yes | Yes | Yes | Yes |
| Unrelated edit to synchronization | No | Yes | No | Yes | Yes | No |
| Missing function description | Yes | Yes | No | Yes | Yes | Yes |
| Incorrect description with nonempty text | No | No | No | No | No | No |

The sequential planner in the intermediate trial assigned the descriptions, integration inspection and synchronization comparison to five manual criteria. A test copy with a scripted plan decision and a missing description passed the function check but stayed unverified pending an observation. This is a real cost of variability in the generated plan. The parallel planner assigned content inspection to the already required result review. Neither strategy makes a presence check prove accuracy.

### Final instructions and replay

We clarified the instruction to automate objective checks and assign judgments to the required result review without duplicating manual observations. Two fresh planners produced three tasks, the same single dependency, three independent function checks and a separate integration command. Neither plan added manual observations. Both required public descriptions and assigned accuracy to result review. The sequential checks detected 15 of 16 deliberately broken variants. The parallel checks detected 14. The baseline checks detected 13 and 14 respectively. Neither a sample this small nor a single request can estimate a general precision rate.

The last planning sessions used the updated documentation instruction before a final edit to shorten startup text. We kept the original 7,500-character limit. The final installed skill and project instruction file total 7,427 characters. In disposable copies of both generated plans, we installed the final package code, supplied the previously reviewed implementation and used scripted decisions to exercise the gates. The sequential replay ran with one slot. The parallel replay started both independent tasks, wrote to isolated copies and collected in reverse order. Both replays passed combined verification and both blocked a later edit outside the authorized scope, including the case without a standalone synchronization test. Scripted decisions are test fixtures and provide no independent judgment.

The end-to-end trials with live reviewers used intermediate 1.8.1 builds. The sequential project received the scheduler correction before implementation. Each comparison uses one plan per version and execution preference. The Engineer sessions used isolated copies and rolling collection. Their launch times were staggered. These trials test handoffs and correctness, not a concurrency speedup.

## Cost of a five-task example

The [measurement script](../evals/workflow_cost.py) uses `o200k_base` and temporary projects with scripted review decisions. The shared rule appears once in the plan and in full for every Engineer.

| Text measured | 1.8.0 tokens | 1.8.1 tokens |
|---|---:|---:|
| Startup files | 1,649 | 1,650 |
| Complete routing and planning guides | 2,371 | 2,146 |
| Plan and start output | 1,218 | 1,218 |
| Five Engineer briefs | 2,380 | 2,160 |
| First combined finish, review pending | 298 | 298 |
| Repeated finish after approval | 303 | 128 |
| **Selected command output** | **4,199** | **3,804** |

Startup increased by one token. Selected command output fell by 9.4%. Neither measure includes full model conversations. Agents can select individual guide sections. A task with many shared contracts can see smaller savings.

## Repeated verification time

Each timing measures the command in a fresh Python process on the same machine after a verified run. We alternated version order for six pairs per case. Document tasks used built-in checks. Each run had to return a verified request and save passing evidence for every task and the combined check when applicable.

| Example | 1.8.0 median | 1.8.1 median |
|---|---:|---:|
| One task without Git | 251 ms | 142 ms |
| Five tasks without Git | 860 ms | 280 ms |
| Five tasks with Git | 1,462 ms | 858 ms |
| Five tasks with Git and 1,000 extra files | 2,226 ms | 1,474 ms |

Git detection is reused only for one root within a local finish command. The engine still reads the current files, verifies each start and plan copy, runs checks and records evidence. An unchanged successful result can use a short display. Failures, observations and warnings still receive detail.

These measurements cover local verification overhead. They cannot establish a change in total development time, model cost, reliability across domains or the benefit of adding more workers. The Sol trials are individual examples. The earlier [1.8.0 validation](validation18.md) covers other work types and the role changes.
