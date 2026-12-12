# Chimera 3.5 verification

All six Sol 6.2 implementation trials passed the external checks and finished through the expected path. In a separate blind review, Sol stopped for a missing user decision before any edit.

The separate [four-way benchmark](benchmark35.md) used the final package for all 3.5 runs. It compared Sol alone, Lean-SDLC 1.48.1, Chimera 3.4 and Chimera 3.5 on the same four requests.

## Regression tests

The first ten new tests ran against 3.4 before the implementation. They exposed 16 failed assertions across cases and one missing field. The initial implementation passed all ten. A later test caught a conflict when an answer expanded the scope of a reviewed change. An amendment now accepts either the unchanged reviewed files or the original baseline. The engine rejects intermediate edits.

- The source suite passed 156 tests. The packaged run also passed 156. The two routing matrix tests import source modules in both runs. The other tests use the command line.
- The expanded matrix covers all 289 ordered pairs of 17 implementation routes under each of the three settings. All 867 cases passed. The separate direct path only accepts one work type.
- The tests cover the written feature plan, risk escalation, product dependencies, integration failure, restored defects, exact rules, stale files, user overrides, independent witnesses, host audits and clarification at both review phases.
- All five project types upgraded from 3.4.0 with their policy, local notes and history intact. The installer rejected pending work. A separate 3.4 direct task in CHECKED still required review. The new installer refused to convert it into a completed task.
- The exact text test rejected 2,880 faulty changes. For 320 correct changes, 291 qualified for automatic proof and 29 went to audit. The packaged demo also blocked a file changed after proof.

## Sol 6.2 trials

Each trial used an isolated Git project and an external copy of the exact user request. The lead and reviewers used `gpt-6.2-sol` at medium effort. The evaluator kept the grading code outside the model projects. It checked the result, original message, selected setting, tests, current evidence and the lead's successful finish command. Each reviewed change used two separate reviewer sessions and a passing result witness.

| Work | Project setting | User override | Result | Independent reviewers |
| --- | --- | --- | --- | ---: |
| Inclusive day ranges | auto | — | CHECKED | 0 |
| Inclusive day ranges | on | — | VERIFIED | 2 |
| Private bulletin entries | auto | — | VERIFIED | 2 |
| Private bulletin entries | off | — | CHECKED | 0 |
| Category totals | auto | — | CHECKED | 0 |
| Category totals | auto | Request both reviews | VERIFIED | 2 |

The range test exercised all 2,401 endpoint combinations from −3 to 3 per solution and checked the existing test file. The privacy test checked strict Boolean flags, missing fields, input order and changes to nested values in the result. The request explicitly limited inputs to JSON data. The category test checked one-shot iterators, ordering, zero totals, empty input and existing behavior. Both feature runs recorded a written plan.

The separate plan review asked for a new afternoon dispatch cutoff. The submitted plan chose 15:00 without a source. The reviewer used CLARIFY and asked for the exact local time. No deliverable changed. The automated tests also check that the lead cannot continue using only a revised plan, the same request or an unsupported edit.

## Limits

These three matched tasks test routing and behavior. They cannot establish a general precision loss or speed improvement. Both feature trials and the separate review encountered service rate limits and recovered in the same sessions. Times include those delays. Cache reuse also differed. The [trial records](trials35.json) include totals across lead and reviewer sessions. Uncached usage is input minus cached input plus output.

The engine cannot determine all risks from natural language. The lead or a trusted host must identify risks that paths and policies miss. CHECKED does not certify that the agent understood every instruction. CLARIFY blocks continuation after a reviewer flags an ambiguity. It cannot guarantee that every reviewer will notice one. Without a trusted request file, the engine cannot authenticate a user answer.

## Builds

The six implementation trials used the first 3.5 candidate. The final package consolidated routing logic, updated guidance and allowed restoration of the original baseline after clarification. A separate local replay used the six saved solutions and reviewer observations with the final package. It reran checks and independent test code in disposable projects. All six reached the same status. This replay did not use additional model judgments. The blind cutoff review used the final package.

- First candidate SHA-256 `6416e23d832fed3e2a3f8d03f6e309cd01555079bd55f070c099278dbac47693`
- Final package SHA-256 `0ba9fd20f61bc723185511be1894c518f7db2d7a75a486ce4f9654448b8b71cf`

[Reproduction instructions](../evals/README.md) · [3.4 host experiment](validation.md)
