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

Plan for a fresh Engineer without chat history. Split by useful outcomes before scheduling. Keep the same split for sequential work. Include affected business, operational and technical work. Keep a cohesive feature or common-cause fix together. Split work too large to review or recover. Add a foundation only to unblock a dependency.

Settle interfaces, data shapes and invariants. Can the owner build and test each outcome in isolation with sample inputs and only its prerequisites? Require each to pass independently. Use `depends_on` for prerequisites and shared writes. Check cycles. Schedule order or integration alone creates no dependency. Test actual handoffs together.

**Local workflow** · GitHub uses the [guide](guide.md).

1. Use `product` for multiple outcomes. Give each a task and check, even in one file. Reuse fitting unplanned tasks. Link partial roadmap work with `related_to` or replace whole proposals with [supersedes](records.md#common-fields). Preserve parent tracking fields, links and approvals.
2. Define outcomes, owners, paths, inputs, outputs, constraints and acceptance. Keep private request text local. Separate obligations with line breaks only. Map every nonblank line including exclusions to `lines: [1, 3]`. Cite stable acceptance sources outside the edits.
3. Define checks before planning. Automate objective requirements. Put tests and sensitivity scripts under `acceptance_tests` or cover them by command. For required documentation test presence and reject unrelated or incomplete content. Allow equivalent wording unless exact text matters. Use required result review for judgment without duplicate manual observations. Give software product tasks distinct commands. Reserve the combined command for `--integration`. Check project risk paths per task. Use [route evidence](routing.md#common-routes) for `--also` and `proves`. For software repairs read the [regression contract](cli.md#software-regression-checks) before tests.
4. For new tasks pipe [request and tasks](cli.md#submit-tasks) to `plan ROUTE --submit`. For existing records pipe the full request to `plan ROUTE TASK-ID ...`. Add `--integration CHECK` for multiple tasks and `--review` when requested. Add `--start` for authorized work. Required review stops it. Compare full records and contracts with the request before editing. Refresh `context TASK-ID` after changes, omissions or reset. Use `new task "Title" --owns ...` for separate drafts.
5. For required reviews give a fresh Verifier the original request, decisions, root and `review plan TASK-ID`. Use another fresh Verifier for `review result TASK-ID`. Use `ready` for scheduling advice. Resolve overlaps before parallel work. After required approval run `start TASK-ID`.
6. The Lead investigates and maintains records. Respect user preferences. With parallelism off, build in order. Otherwise use Engineers only for disjoint work with settled interfaces when savings outweigh integration and rework. Keep all checks and reviews. Read [coordinate](coordinate.md#delegate) when delegating. Match Lead model and effort. Use `brief TASK-ID --role engineer` per assignment. Use `wave` and `collect` for [rolling work](cli.md#rolling-work), `integrate` and `land` for Git worktrees.
7. Choose the implementation. For uncertain [experiences](product.md#experience), try a small working prototype early within scope. Use `check TASK-ID` for focused feedback when useful. It cannot accept work. Update affected descriptions. Preserve limits, units, dates, exceptions, owners, escalation and rationale. Resolve conflicts with the authority. For unchanged descriptions pipe specific reasons by ID into [reconcile TASK-ID](cli.md#documentation-evidence). Keep governing records frozen. Record [later instructions](knowledge.md#maintain) in the appropriate edition. For corrections use [amend TASK-ID --submit](cli.md#amend-a-request). Preserve other work.
8. For requested live trials add a manual criterion with `proves: [live]`. Record real results with `observe`. Default to an independent Verifier with `brief TASK-ID --role verifier`, `--by` and current `--revision`. Only the user gives product-owner sign-off.
9. Finish prerequisites first. Run `finish` with **all** plan IDs on final files. A subset stays pending. After required result approval repeat combined finish. Report the request verdict. Distinguish project checks from live results. At verified milestones hand off by task ID to a fresh Lead when supported. Resume with `status TASK-ID --handoff`.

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
