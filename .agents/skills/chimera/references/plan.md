# Plan

## Principles
- Define a meaningful outcome before assigning work.
- Make scope, dependencies, ownership, and acceptance explicit for substantial tasks.
- Prefer small end-to-end increments; create foundational tasks when they demonstrably unblock work.
- Separate a task's completion from the later business outcome it supports.
- Scale records and review to uncertainty and consequence; avoid ceremonial tasks.

## Route
| Section | Situation |
|---|---|
| [decompose](#decompose) | Split features or processes into tasks and determine execution order. |
| [acceptance](#acceptance) | Establish readiness, completion criteria, evidence, or acceptance authority. |

## decompose

Split by useful outcomes. Include required editorial, technical, operational, training and supplier work. Keep one cohesive change together. Create a foundation only to unblock a real dependency. Split work too large to review or recover. Merge fragments with no useful result. Defer distant details.

Settle interfaces, data shapes and invariants. Can the owner build and test this outcome in isolation with sample inputs? If so, keep it independent unless tasks share writes. Schedule order or integration alone creates no dependency. Test actual handoffs in the combined check. Each task must pass independently with only its prerequisites present. Check cycles and assign every obligation and system check.

**Local workflow.** For GitHub follow the [guide](guide.md) instead.

1. Plan for a fresh Engineer without chat history. Choose execution last. Use `product` for products or multiple useful outcomes. Give each a task and check, even in one file. Keep a cohesive feature or common-cause fix together. Keep the same split for sequential work. Keep one source for each decision. If a parent workflow also requires tracking, link its entry to this task and evidence. Keep its required fields and approvals.
2. Reuse an unplanned task when it fits. Link partial roadmap work with `related_to`. To replace a whole unplanned proposal, use [supersedes](records.md#common-fields). Use `new task "Title" --owns ...`. Record owner, outcome, exclusions, owned paths, inputs, outputs, interfaces, constraints, dependencies and acceptance. Use `depends_on` only for prerequisites and shared writes. Split obligations onto lines, keeping all words in order. Map every nonblank line including exclusions with `lines: [1, 3]`. Keep private request text out of shared records.
3. Cite stable acceptance sources the task will not edit. Define checks before planning. For required documentation, test presence and reject unrelated or incomplete content. Accept equivalent wording unless exact text is required. Automate objective checks. Assign content judgments to an already required result review instead of duplicate manual observations. Software products need separate task commands. Reserve the combined command for `--integration`. Check project risk paths against each task. Use `--also` for request-wide routes. Check privacy, authorization, secrets, migration, dependencies and performance even in ordinary files. Use rigorous mode for security, migration and incidents. Use the routing table’s `proves` names. For a software bug, follow the [regression contract](cli.md#software-regression-checks) before writing tests.
4. Pipe the full request into `plan ROUTE TASK-ID ...` with `--integration CHECK` for multiple tasks. Use `--review` when requested. Read mandatory records, contracts and applicable sections in full. Compare with the original. Refresh via `context TASK-ID` after changes, omissions or reset.
5. For reviews give a fresh Verifier the original request, referenced decisions, project root and `review plan TASK-ID`. Use a different fresh Verifier for `review result TASK-ID`. For multiple tasks schedule with `ready`. After any required approval, `start TASK-ID`.
6. The Lead investigates and maintains records. Honor user preferences. With parallelism off, the Lead builds in order. Otherwise use Engineers only for disjoint work with settled interfaces when savings outweigh integration and rework. Keep all checks and reviews. When delegating read [coordinate](coordinate.md#delegate). Use `brief TASK-ID --role engineer` per assignment. Match the Lead’s model and effort. For [rolling work](cli.md#rolling-work), use `wave` and `collect`. For Git worktrees use `integrate` and `land`.
7. Update affected descriptions. For unchanged ones pipe JSON mapping IDs to specific reasons into [reconcile TASK-ID](cli.md#documentation-evidence). Keep governing records frozen. For corrections [amend](cli.md#amend-a-request) with fresh IDs, retaining unchanged duties.
8. If the request requires live confirmation, add a manual criterion with `proves: [live]`. Record actual observations with `observe`. Default to an independent Verifier with `brief TASK-ID --role verifier`, `--by` and the current `--revision`. Only the user gives product-owner sign-off. Never simulate evidence.
9. Finish prerequisites before dependents. Run `finish` with **all** plan IDs on the final files. A passing subset leaves the request pending. Wait for any required result approval, repeat combined finish and report the request verdict. Distinguish project checks from confirmed live outcomes. At verified milestones, pass the task ID to a fresh Lead if the host supports a session change. Resume with `status TASK-ID --handoff`.

## acceptance

**Acceptance** — Define task readiness and acceptance before implementation, with criteria the gate can check and judgments a named role makes.

- Derive each criterion from a rule, feature or decision (`source`). A source is frozen at start. Use a stable requirement if the work changes a process or component description. Write the expected result before implementation, independently of it.
- Automate objective behavior: `method: automated` with a `check` defined in `chimera.yml`. Put the test under the protected acceptance-test paths.
- For a real-world observation, use `method: manual` and describe the trial. Local mode uses the recorded result; without `role:` it requires an independent Verifier (`role: product-owner` for the user's own sign-off). GitHub mode also requires a judge role. Script any repeatable trial of code as a command check in `tests/`.
- Objective requirements of non-code deliverables use built-in checks, no program needed: `builtin: exists | sections | phrases | links | words | table` in `chimera.yml`. They run inside the trusted engine.
- For judgment, list `evidence:` files the judge needs (walkthrough notes, pilot results, source extracts). The gate blocks acceptance if they are missing.
- For critical rules, add a `sensitivity` check that must be caught: a mutant or bad fixture for code, or `against: <check>` with a known-bad sample file for a built-in check. If a criterion calls for a human judgment, record the actual human observation.
- In local mode, run `start` to save the contract before work starts. In GitHub mode, merge a standard or rigorous contract as `ready` first.
- Keep notes in the task body or `progress:`; only contract fields are protected.
- A business metric is not an acceptance criterion. Put it on the objective with `measure_at`.

### Output

For local plans, map each criterion to its actual request lines, for example `lines: [1]`.

```yaml
# document: built-in check, known-bad sample, judged criterion with evidence
- id: AC-2
  source: [R-REFUND]
  expect: The refund section contains the exact sentence from the terms of service.
  method: automated
  check: refund-statement              # builtin: phrases
  sensitivity: refund-catches-omission # against: refund-statement, files: [checks/samples/no-refund.md]
- id: AC-6
  source: [R-PLAIN]
  expect: A newcomer followed the guide to a finished first project without help.
  method: manual
  role: product-owner
  evidence: [evidence/walkthrough.md]
```

```yaml
# software
acceptance:
- id: AC-2
  source: [R-AUDIO]
  expect: A manifest declaring audio_present false is rejected with an audio error.
  method: automated
  check: bundle-no-audio
  sensitivity: mutant-audio
```

### Completion

The contract can pass, fail or stay unresolved without anyone's interpretation of "done".

## Completion

Each ready task has one bounded outcome, an accountable owner, satisfied prerequisites, and independently derived acceptance. The complete plan also covers integration and cross-task invariants.
