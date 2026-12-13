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

**Decompose** — Split outcomes into useful work units and determine dependencies, ownership, integration, and safe parallelism.

- Start from the feature or process outcome and identify its smallest useful end-to-end increments.
- Give each task one primary outcome, explicit boundaries, a named owner, relevant source records, and a verification method.
- Include technical, editorial, training, operational, and external-provider work required for the outcome.
- Create shared foundations first only when they materially unblock later tasks. Avoid planning entire technical layers before useful behavior appears.
- Mark real prerequisite dependencies and distinguish them from merely related work. Check the graph for cycles and unresolved interfaces.
- Choose parallel work only when independent tasks have stable contracts and a clear time saving after coordination. Disjoint `owns:` alone does not guarantee independent behavior: freeze shared interfaces, data shapes, and runtime invariants before starting a parallel wave, or serialize producer and consumer tasks with `depends_on:`. Assign explicit integration and system-level verification responsibility.
- Split tasks that cannot be reviewed or recovered coherently; merge fragments that have no independently useful result.
- Keep backlog detail proportionate to certainty. Refine near-term tasks; avoid specifying distant hypothetical work.

### Completion

Another worker can execute a ready task from its records, and the combined tasks cover the complete outcome without hidden integration work.

## acceptance

**Acceptance** — Define task readiness and acceptance before implementation, with criteria the gate can check and judgments a named role makes.

- Derive each criterion from a rule, feature or decision (`source`). Write the expected result before implementation, independently of it.
- Automate objective behavior: `method: automated` with a `check` defined in `chimera.yml`. Put the test under the protected acceptance-test paths.
- For a real-world observation, use `method: manual` and describe the trial. Local mode uses the recorded result; without `role:` it requires an independent Verifier (`role: product-owner` for the user's own sign-off). GitHub mode also requires a judge role. Script any repeatable trial of code as a command check in `tests/`.
- Objective requirements of non-code deliverables use built-in checks, no program needed: `builtin: exists | sections | phrases | links | words | table` in `chimera.yml`. They run inside the trusted engine.
- For judgment, list `evidence:` files the judge needs (walkthrough notes, pilot results, source extracts). The gate blocks acceptance if they are missing.
- For critical rules, add a `sensitivity` check that must be caught: a mutant or bad fixture for code, or `against: <check>` with a known-bad sample file for a built-in check. If a criterion calls for a human judgment, record the actual human observation.
- In local mode, run `start` to save the contract before work starts. In GitHub mode, merge a standard or rigorous contract as `ready` first.
- Keep notes in the task body or `progress:`; only contract fields are protected.
- A business metric is not an acceptance criterion. Put it on the objective with `measure_at`.

### Output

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
