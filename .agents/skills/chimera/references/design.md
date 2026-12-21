# Design

## Principles
- Work backward from the intended experience and business rules.
- Establish data structures, ownership, and contracts before detailed implementation.
- Minimize public surfaces, mutable state, and layers a reader must traverse.
- Consider the coherent final design when requirements change fundamentally; deliver it through reversible stages.
- Define cross-component properties explicitly. A locally correct component does not establish a correct system.

## Route
| Section | Situation |
|---|---|
| [rules](#rules) | Policies, eligibility, calculations, permissions, or exceptions. |
| [processes](#processes) | Work spans people, agents, software, or external organizations. |
| [contracts](#contracts) | Data models, boundaries, APIs, responsibilities, or replacements. |
| [state](#state) | Persistence, concurrency, retries, asynchronous work, or recovery. |
| [explore](#explore) | Important architectural or experience choices remain uncertain. |

## rules

**Rules** — Specify business policies, eligibility, calculations, permissions, and exception handling independently of their implementation.

- Identify the rule's authority, applicable scope, effective period, required inputs, and observable result.
- Separate facts, derived calculations, policy decisions, and discretionary judgment.
- Write explicit boundary values, units, rounding, precedence, and exceptions where applicable. Use a decision table when combinations obscure meaning.
- Model domain concepts and state transitions so invalid combinations are difficult or impossible to express.
- Keep one authoritative rule definition. Reference it from features, tasks, implementation mappings, and acceptance.
- Resolve conflicting rules explicitly with the authorized owner; do not infer precedence from whichever file was read last.
- Derive examples and independent expected results directly from the rule, including exceptions and negative cases.
- For a rule change, preserve the decision history and identify effects on existing records or transactions as well as future work.

### Completion

The rule can be evaluated consistently by a human or implementation, with explicit ambiguity and independently grounded checks.

## processes

**Processes** — Design complete operational workflows spanning people, software, agents, and external organizations.

- Map the trigger, actors, responsibilities, inputs, decisions, handoffs, side effects, and final outcome.
- Assign an accountable owner and completion signal to each handoff. Define queues, time limits, capacity, and escalation where delays matter.
- Select deterministic execution for predictable steps and judgment for uncertain ones. Preserve the same external contract when replacing a step.
- Include exceptions, unavailable providers, rework, cancellation, and recovery. Specify who can override a result and how that is recorded.
- State end-to-end invariants across steps: consistency, ordering, timeliness, confidentiality, or other relevant commitments.
- For probabilistic steps, constrain inputs and outputs, validate consequences, and define uncertainty thresholds and fallbacks.
- Preserve human responsibility and practical constraints when automating a role; interchangeable interfaces do not imply interchangeable accountability.
- Validate the whole workflow with representative cases, including human handoffs. Local checks cannot establish the complete outcome.

### Completion

Produce a readable process contract with ownership, failure paths, cross-step properties, and a practical acceptance method.

## contracts

**Contracts** — Define domain types, component responsibilities, APIs, and replaceable boundaries with explicit system obligations.

- Start from consumer usage: write a realistic example before committing to an interface.
- For non-trivial boundaries, sketch two distinct shapes (types, signatures, module boundaries) before coding and pick the one with single state ownership and minimal caller knowledge; redesign instead of patching when workarounds repeat.
- Establish data structures suited to actual access patterns. Derive types from authoritative schemas and distinguish semantically different identifiers.
- Give each responsibility and mutable fact one clear owner. Keep public interfaces small and explicit.
- Define inputs, outputs, preconditions, errors, side effects, timing, and relevant invariants. Specify what a replacement must preserve.
- Validate untrusted data at entry boundaries, then pass trusted representations internally. Keep business logic independent of transport and infrastructure.
- Prefer pure functions and explicit dependencies where feasible. Remove forwarding layers that add no meaningful responsibility.
- Document cross-boundary transactions, shared resources, ordering, and failure propagation. Check those properties at system level.
- Use versioning or adaptation only where actual consumers require compatibility; avoid speculative abstraction.

### Completion

Consumers can use and test the boundary without understanding its internals, and whole-system obligations remain visible.

## state

**State** — Design persisted state, concurrent execution, retries, asynchronous operations, and interrupted-work recovery.

- Start with the rule that must hold. Identify the owner and observable effects. Reuse existing behavior. Stop at the simplest sufficient representation. Derive a value first. Use a Boolean for two conditions, an enum for exclusive states, a small transition function for event rules, a table for many interacting cases. Only consider a library for justified hierarchy or coordination.
- Define legal changes and what happens on invalid events. Keep independent concerns separate. Document durable rules and ownership once in existing records. Do not copy the transition logic into a second specification.
- Separate independent writers into distinct records, workspaces, or keys before adding synchronization.
- When shared mutation remains, enforce invariants through transactions, atomic operations, or a suitable coordination mechanism.
- Define idempotency around the business effect, including external side effects. Specify duplicate identifiers, retry scope, and expiration.
- Reconcile actual state with desired state after interruption. Detect incomplete work and abandoned resources.
- Specify ordering, cancellation, retry limits, compensation, and recovery ownership where relevant.
- If event history can violate a requirement, add `sequence` to the relevant criterion's `proves` alongside other evidence. Link its source and request lines. Use a command with `covers` for the implementation. For critical behavior run the same assertions against a known defect. Keep the sensitivity script under the configured `acceptance_tests` paths. Keep the existing route and review selection.
- In the existing test framework check normal and adverse orders against the original requirement. Choose a plausible wrong transition. Assert the effect or absence of an effect immediately, before later events can hide it. For batch inputs, also test the shortest distinguishing prefix. Check persisted data where relevant. Try applicable repeats, late events, cancellation, concurrent requests, partial failure or restart.
- For small finite cases enumerate short sequences if useful. For larger spaces target failure boundaries and use reproducible samples. Keep exploration in tests. Local success cannot establish distributed correctness. If serious uncertainty remains about interacting states, see [verify/formal](verify.md#formal).

### Completion

State ownership, legal transitions, concurrency invariants, and recovery behavior are explicit and verifiable.

## explore

**Explore** — Resolve consequential design uncertainty through competing approaches and inexpensive experiments.

- State the decision, constraints, expensive-to-reverse consequences, and evidence needed to choose.
- Define a small set of criteria before generating alternatives: user outcome, correctness, simplicity, maintainability, cost, or relevant performance.
- Explore two or three genuinely distinct approaches when uncertainty justifies the cost.
- Build the cheapest prototypes that test the decisive assumptions. Avoid polishing disposable implementations.
- Compare observed behavior and limitations against the same criteria. Investigate both failures and unexpected convergence.
- Reconsider the complete design when a new requirement changes its foundations; plan incremental adoption afterward.
- Select a coherent approach and borrow compatible details deliberately. Record the choice and rejected alternatives only where future reasoning benefits.
- Use [coordinate/compete](coordinate.md#compete) when independent workers or prototypes improve the experiment.

### Completion

The chosen design has evidence for its critical assumptions and an explicit account of remaining uncertainty.

## Completion

Specify ownership, contracts, system invariants, failure handling, and evidence needed to assess the design.
