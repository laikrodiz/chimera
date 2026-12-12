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
- Parallelize tasks with independent mutations and stable contracts. Disjoint `owns:` alone does not guarantee independent behavior: freeze shared interfaces, data shapes, and runtime invariants before starting a parallel wave, or serialize producer and consumer tasks with `depends_on:`. Assign explicit integration and system-level verification responsibility.
- Features follow user capabilities (what someone can do), never the whole product; components follow subsystems (what the code is made of). A request naming many parts is many features or one feature with many `parts:`; each part is the user's own words, spelled out as concrete pieces, and each piece is shown working by its own criterion.
- Tasks follow features or components. When a task's checks cover separate groups of files, make each group its own task: validate the combined work before reporting completion.
- Split tasks that cannot be reviewed or recovered coherently; merge fragments that have no independently useful result.
- Keep backlog detail proportionate to certainty. Refine near-term tasks; avoid specifying distant hypothetical work.

### Completion

Another worker can execute a ready task from its records, and the combined tasks cover the complete outcome without hidden integration work.

## acceptance

Anchor requirements to the original message. State conditions, exclusions and expected behavior. One observation can cover several obligations if it demonstrates each. Require scope, prerequisites, checks and integration evidence. Use the [local workflow](cli.md) for recording decisions.
