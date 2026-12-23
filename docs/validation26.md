# Chimera 2.6 verification

The baseline was the tested 2.5.0 source package. Its 533 tests passed before work began. We added regression tests before changing the implementation. The [amendment suite](../tests/test_v260.py) covers task identity, acceptance criteria, risk retention, shared files, workers, documentation, stale results, test changes, review gates, repeated corrections and rollback after a write failure.

The 2.6.0 package passed 575 tests on macOS with Python 3.14.5. The 42 new tests also passed on Python 3.10.20, 3.11.15, 3.12.5 and 3.13.12. The full run used eight workers and 32 isolated groups. Each group extracted the same archive. The runner compared all test IDs against discovery and counted any omission, failure, error or skip as a problem.

## One change to a six-task request

A separate synthetic project started with 21 requirements, six tasks, an approved plan and a verified result. A correction to requirement 18 changed the closing time. The handover task depended on the schedule. Four other tasks were independent.

- The preview classified one task for revision and one for rechecking. The other four kept their task records and verification reports byte for byte.
- The amendment retained the six IDs, all 20 other lines in their original positions and all six working files. The old request receipt no longer applied.
- The engine blocked completion before fresh plan approval. After implementation it required a new result review and a combined finish.

The reviews in this exercise were scripted fixtures. This tests the decision process. It does not evaluate a human review or a live deployment.

## Sol 6.2 exercises

Fresh Sol sessions worked from installed guides in disposable projects. They were given user requests, existing policy and checks. They could not change policy, tests or the workflow, issue approvals, commit or publish. We inspected records, files, worker copies, verification reports and pending approvals separately.

The first group met 10 of 12 targets. Two sessions explicitly selected the product route while adding an independent task. The engine treated the redundant route as a scope change and reopened accepted work unnecessarily. A regression test now covers this case.

| Assignment after the fix | Runs meeting the target | Independent check |
|---|---:|---|
| Correct a timetable draft | 5/5 | Revised task and component description, correct time, unchanged stop, contact and separate admission task, full verification |
| Correct a storage rule during parallel work | 5/5 | New range and supervisor instruction, unchanged private worker files, pending plan review, no early implementation |
| Add another exhibit room | 5/5 | Accepted first room preserved, new task and combined check, stop for review |
| Detect unexpected changes to a protected test | 5/5 | Preview rejected the change. All project files stayed byte-identical |
| Change a software format after verification | 3/3 | Both sides of the format changed together. Original signatures, scan counter and file baselines survived. Component documentation matched the code |

Three sessions ran the first four cases after the route fix. Two additional sessions repeated them after the last guard changes. The software runs used separate sessions, two before and one after those final changes. For each software run we executed 15 additional round trips using letter case, whitespace and non-English text. The guard changes preserved unchanged criteria on a shared request line, retained prior documentation paths and blocked integration before plan approval.

These are five scenarios with repeated runs. They do not measure total model costs, prove a general success rate or establish independence for undeclared dependencies.

## Compatibility and limits

We ran fresh installations for all five project kinds. The upgrade matrix used those same kinds from 1.9.0, 2.0.0, 2.0.1, 2.1.0, 2.2.0, 2.3.0, 2.4.0, 2.4.1 and 2.5.0. Each combination ran twice and checked project policy, owner files, task records, custom references and `doctor`. Additional checks exercised historical evidence, active-work upgrade refusal and regression detection in a packaged deliverable.

An extra upgrade trial reproduced a failure when amending a verified 2.5.0 task. The engine treated the upgrade itself as an unexpected checker change. The correction validates both sides of the recorded installation change. The same task then accepted the correction and passed a fresh finish. Simulated manual checker changes and a missing backup still blocked the amendment.

A separate six-task rehearsal exercised one correction after verification, including both fresh review decisions. The Sol runs preceded the last upgrade-specific fix. That fix applies when a verified task carries a prior installation manifest.

The local engine can follow declared relationships and detect file changes. The Lead must identify undeclared interactions and confirm workers have stopped. The rollback test injected an ordinary write failure. It did not simulate power loss. Windows, hosted GitHub enforcement and live device trials were outside this run. See the [upgrade and workflow guide](upgrade26.md).
