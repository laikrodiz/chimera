# Build

## Principles
- Confirm the task's current contract and relevant context before changing artifacts.
- Implement the smallest coherent change with explicit, readable behavior.
- Keep completed increments verifiable. Preserve a recoverable baseline.
- Remove obsolete alternatives and redundant state; use one supported path per operation.
- Treat a failed check as evidence to investigate, never permission to weaken requirements.

## Route
| Section | Situation |
|---|---|
| [implement](#implement) | Add or change behavior in software or an automated process. |
| [produce](#produce) | Create a document, course, procedure, report, data set, plan or other non-code deliverable. |
| [refactor](#refactor) | Improve structure while preserving intended observable behavior. |
| [migrate](#migrate) | Replace interfaces, schemas, dependencies, or responsibilities. |
| [automate](#automate) | Repeat a predictable operation or verification procedure. |

## implement

**Implement** — Implement a bounded feature, operational workflow, or other artifact from an established acceptance contract.

- Confirm intended behavior, applicable decisions, dependencies, and the frozen task contract where required.
- Establish foundational data and interfaces first, then deliver useful end-to-end increments.
- Prefer local reasoning, explicit state, and direct implementations. Introduce abstractions only for demonstrated responsibilities or repeated structure.
- Keep predictable rules deterministic and isolate probabilistic judgment behind validated contracts.
- Implement normal behavior, meaningful exceptions, observability, and recovery together.
- Verify each completed increment with the agreed checks; use real interfaces and artifacts where feasible.
- Keep structural cleanup separable from behavior changes when that makes review clearer.
- Strip filler prose, redundant wrapper layers, unused scaffolding, and comments that only restate what the code already says; comment only why when non-obvious.
- Update affected current specifications and operational instructions when their meaning changes. Keep temporary investigation in the task.
- On unexpected failure, route to diagnose rather than adding speculative guards, retries, or suppressed errors.

### Completion

The smallest complete artifact satisfies the task's intended behavior and is ready for independent verification.

## produce

**Produce** — Produce a non-code deliverable: a document, course, procedure, report, design, campaign, data set, event plan or physical item.

- Start from the acceptance contract and the people who will use the result. Name the audience, the decision or action the deliverable enables, and its format and channel.
- Keep the deliverable as files in the repository where possible: Markdown, CSV, exported PDF or images. A file can be checked, reviewed against an exact revision and fingerprinted. For work that lives elsewhere (a design tool, a slide service, a shop, a venue), commit an export or a dated snapshot and put the link in the task.
- Write facts once. Link to the authoritative rule, policy or source instead of paraphrasing it; paraphrase is where meaning drifts.
- Build in increments a reviewer can judge: outline, then a full draft of one section, then the rest. Check each increment against its criteria before continuing.
- Separate objective requirements (sections, exact statements, required fields, length, links, no placeholders) from judgment (clarity, tone, persuasiveness, fitness for the audience). Objective ones become built-in checks; judgment becomes a manual criterion with a role and evidence.
- Gather evidence for judgment while producing: a walkthrough by a newcomer, a pilot run of a procedure, a sample of data rows checked against their source, quotes from the people affected.
- Remove drafts, alternatives, filler prose, and placeholders before review. Do not leave two versions of the truth.
- Keep prose concrete and free of AI filler:
  - Cut empty openers/closers, vague attributions, and stock buzzwords (*delve*, *crucial*, *landscape*, *showcase*, *underscore*, *leverage*, *utilize*).
  - Use plain words, active voice, and one idea per sentence; say *is/has* instead of *serves as/stands as/features*.
  - Avoid trailing `-ing` clauses that add no fact, forced lists of three, *"not just X, but Y"* framing, and abstract metaphor nouns (*substrate*, *flywheel*, *paradigm*, *north star*).
  - Name the mechanism, source, or number; cut any sentence that could appear unchanged in another project's docs.
- When a check fails, fix the deliverable. Changing a check, a sample or a rule is a different change that needs its owner.

### Completion

The deliverable exists at the agreed path, every objective criterion passes, the evidence a judge needs is in the change, and any external copy matches the reviewed revision.

## refactor

**Refactor** — Simplify implementation or process structure while preserving intended observable behavior.

- Establish the behavior and relevant checks that must remain unchanged, including external side effects.
- Identify complexity to remove: redundant state, obsolete dependencies, duplicated decisions, unnecessary layers, or unsupported paths.
- Separate structural changes from intended behavior changes so each can be assessed clearly.
- Prefer deletion and consolidation before additional abstraction. Reduce the amount a reader must understand at once.
- Refactor in recoverable units and verify behavioral equivalence through supported interfaces.
- Preserve required external compatibility. When replacing an internal interface whose callers are controlled, migrate callers and delete the obsolete path.
- Treat a discovered defect as an explicit behavior change with its own acceptance, rather than silently folding it into equivalence claims.
- Update structural documentation only where its meaning changes; avoid narrating routine edits.

### Completion

Observable commitments remain intact while the system contains less unnecessary complexity.

## migrate

**Migrate** — Replace schemas, interfaces, dependencies, infrastructure, or responsibility boundaries through controlled stages.

- Define the coherent target state and inventory affected producers, consumers, data, operations, and external commitments.
- Specify staged transitions, compatibility requirements, rollback or forward recovery, and verification boundaries.
- Allow temporary inconsistency only within explicit, controlled scopes. Preserve external commitments and protect shared production state.
- Migrate controlled callers and remove obsolete internal APIs, adapters, and duplicate implementations once no longer needed.
- Plan existing-data treatment, concurrent operations, retries, and interruption recovery where relevant.
- Use repeatable, idempotent migration tooling and verify actual state after each consequential stage.
- Check final behavior end to end, including indirect consumers. Remove temporary migration scaffolding and update current contracts.
- Record residual compatibility obligations and their retirement conditions rather than leaving unexplained permanent layers.

### Completion

The target state is verified, old controlled paths are removed, and surviving compatibility or recovery obligations are explicit.

## automate

**Automate** — Create a reusable tool for repeated predictable operations or verification when reuse justifies its cost.

- Perform a representative unit manually to establish the correct process and expected result.
- Separate mechanical work from decisions requiring judgment. Automate the deterministic portion first.
- Build the smallest reusable command with explicit inputs, outputs, failure behavior, and scope.
- Make reruns safe; detect existing state and apply only required changes. Include interruption recovery for consequential work.
- Avoid implicit broad mutations. Provide inspectable changes or a preview when that materially improves control.
- Verify against independently known cases, including failure and repeat execution. Preserve useful output as evidence without flooding agent context.
- Prefer one dependable script over many agents repeating a predictable procedure.
- Promote a tool into shared infrastructure only after its use is demonstrated. Remove obsolete instructions once enforcement replaces them.

### Completion

A documented, repeatable tool performs or verifies the operation with bounded inputs and meaningful failure signals.

## Completion

The artifact satisfies its bounded purpose, required checks pass, and changed contracts or durable knowledge are reconciled. Use verify before claiming completion.
