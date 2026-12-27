# Chimera 2.12 validation

## What changed

[Local scheduling](upgrade212.md) uses the declared checks, their input requirements and task dependencies. It adds no model call or new configuration mode. A reusable measurement is still separate from a decision to accept the work.

The previous GitHub release was 2.11.0. This release also includes the [command classification changes](validation2111.md) tested in the local 2.11.1 build. The timing comparisons below use that build to isolate the effect of scheduling, file selection and storage changes.

## Regression tests

The unchanged 2.11.1 package passed all 740 tests before development. The 2.12 suite passed all 765 tests with no skips. We compared the test IDs and contents. All 740 original tests remain unchanged. The [25 new tests](../tests/test_v2120.py) include failure cases found during development.

- The original implementation could move a check across a task status write. A test that expected the earlier task to be active could pass incorrectly. A test that expected acceptance could fail incorrectly. The corrected scheduler requires both explicit settings and stable inputs. Direct task file arguments, relative paths and option values all disqualify an affected command from reuse and early execution.
- A later check could delete a shared inventory or replace an earlier task report and still leave a successful verdict. The engine now checks the task's saved baseline before acceptance. Before confirming the request it compares the saved plans, starting records and reports with the evidence it just used.
- The first compact output hid the individual evidence paths. Two existing tests caught this. The combined line now keeps every task's report path. New failures and changed evidence still appear separately.

## Sol 6.2 and Astra 6.3

Each model wrote and executed adversarial trials against disposable installations. We replayed the failure cases after correcting the engine. Sol checked task order, concurrency, equivalent command names, changes to inputs, failed checks, separate review identities and the independent witness. Astra checked missing and corrupt inventories, changes during execution, replacement of prior reports, amendments, restarts, upgrades and isolation. Review identities in these engine tests were synthetic.

Each model also completed the same two-feature project twice in fresh sessions. We supplied the tests and the product requirements. The prompts did not mention parallelism or reuse. Both models kept the supplied settings, created two tasks and registered separate checks plus a combined check. Both marked the two independent checks as reusable and safe to run together.

The first sessions started tasks separately. This exposed an unnecessary restriction on storage sharing. The final sessions used one shared inventory for both tasks. For each of the four solutions we independently tested 4,321 clock values and 10,000 capacity and rider combinations. All passed. Two deliberately broken implementations per solution blocked verification. These projects had independent review disabled to measure execution. The review trials above exercised that gate separately.

## Repeat verification

The [measurement script](../evals/verification_cost.py) exercises a five-task example on macOS with Python 3.14. Both versions ran against the same project layout, with simulated review decisions. The large projects had 1,000 reference files and a 32 MiB asset. The small project had four reference files and an empty asset. We allowed one warm-up and timed five alternating pairs per project. These are medians for the local `finish` command, including interpreter startup.

| Project | 2.11.1 | 2.12.0 | Less time |
|---|---:|---:|---:|
| Large project with Git | 2.051 s | 1.070 s | 48% |
| Large project without Git | 1.636 s | 0.926 s | 43% |
| Small project without Git | 0.385 s | 0.268 s | 30% |

All three checks reused their prior results in both versions. File listings fell from 87 to 24. Both versions performed seven full content scans. The common inventory and task start records used 165,069 bytes on the large fixture, down from 630,675. Small starts retained their original format and size. These are logical file lengths, excluding the source files, generated products and operating system storage overhead.

A separate controlled timing trial ran two independent local task checks and a combined command. Each task check included a 350 ms wait. We changed an input before each of five paired runs. Both versions executed all three checks on every run. The median time was 0.966 s on 2.11.1 and 0.604 s on 2.12. The two waits overlapped only on 2.12. The combined check ran after both finished on 2.12. This measures the opportunity to overlap waiting, not typical project latency.

## Text costs

The unchanged five-task recheck produced 80 output tokens instead of 129. The [instruction measurement](../evals/workflow_cost.py) used the `o200k_base` tokenizer. Startup remained at 461 tokens. The selected planning text grew from 1,648 to 1,661 tokens and review stayed at 672. The on-demand instructions tell the Lead when to mark new checks safe for concurrency.

## Installation and storage

All 60 route comparisons matched. We tested fresh installation for five project types. We tested automatic update from a shared installation and package upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0, 2.9.1, 2.10.1, 2.11.0 and 2.11.1 in temporary homes. We checked installation twice, project settings, package contents, migration approval and rollback.

On macOS, three native copies of an 8 MiB file had independent file identities and matching modes. Editing one and deleting another did not affect the source or remaining copy. The suite also exercised ordinary copying when cloning was unavailable.

## Limits

Local commands still require trusted code. The engine cannot determine all indirect dependencies of an arbitrary script. An incorrect declaration can invalidate the reasoning behind reuse or concurrency. A new task relationship, shared service, private status dependency or timing-sensitive check needs a fresh assessment.

The trials do not measure total agent tokens, review latency, live deployment time or physical disk savings. We did not run the Linux clone operation on a Linux host. The timing samples are small. The repeated model trials use the same examples and cannot establish general accuracy.
