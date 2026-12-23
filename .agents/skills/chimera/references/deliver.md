# Deliver

## Principles
- Deliver a coherent, focused artifact with evidence tied to its actual revision.
- Run local finish or the configured GitHub gate before integration.
- Keep ownership, recovery, and outstanding limitations explicit.
- Reconcile current project knowledge before closing substantial work.

## Route
| Section | Situation |
|---|---|
| [integrate](#integrate) | Commits, branches, review, merges, and dependency integration. |
| [release](#release) | Deployment, publication, rollout, launch, operational handoff, or external availability. |
| [communicate](#communicate) | Documentation, reports, instructions, or handover. |

## integrate

**Integrate** — Prepare focused versioned changes, review dependencies, and integrate verified artifacts. *(This playbook covers commits, PRs, and branch merges; for combining parallel Engineer worktrees, use `python3 .chimera/chimera.py integrate` and `land` in [Coordinate](coordinate.md#delegate).)*

- Keep changes focused and independently reviewable; exclude unrelated edits.
- Order increments so reviewers can understand the behavior and its evidence. Separate structural changes where useful.
- Use dependency stacks only when changes genuinely depend on one another. Keep independent work separate.
- Include code, affected knowledge, acceptance changes, and operational artifacts in the same reviewable change where applicable.
- Verify against the actual revision to be integrated. Reassess evidence after conflict resolution or subsequent modifications.
- Investigate failed gates and distinguish introduced regressions from pre-existing failures. Do not bypass required gates to finish.
- In local mode run finish. In GitHub mode open the change for the protected gate. Read its BLOCKED lines and fix the cause; do not change policy, tests or contracts to get past it. Confirm the merge actually completed.
- Preserve artifact and verification references for handover; avoid carrying a full execution transcript into permanent documentation.

### Completion

The intended revision is integrated with required evidence and coherent project knowledge.

## release

**Release** — Deploy, publish, roll out, launch or hand over an accepted deliverable and verify it actually reached the people who use it, with a recovery path.

- Run `doctor` and review affected business records, ownership, path changes and unresolved contradictions. Preserve history. Separate unrelated maintenance from release blockers.
- Confirm release scope, target, prerequisites and owner. Run [operate/readiness](operate.md#readiness) first for a first or significant release.
- Define recovery or rollback, relevant migration order, and observable failure signals before consequential changes.
- Include configuration, data, provider dependencies, human readiness, training, and operating instructions needed for real use.
- Release in controlled increments when consequence or uncertainty warrants it.
- Verify the deployed artifact and actual workflow after release; an upload or successful pipeline alone does not establish useful operation.
- Monitor agreed signals and assign ownership of exceptions and recovery.
- For non-software work, release means publish, roll out with training, launch or hand over; verify that real people can use it, not only that a file was uploaded.
- Record the delivered version (a release, a published URL plus date, a handover record) in the task's `delivery: {ref: ...}` and move it to `delivered`; note unresolved limitations.
- Keep delayed business-outcome measurement separate from technical release acceptance, with an owner and observation period (see [operate/outcomes](operate.md#outcomes)).

### Completion

The intended users or operators can use the delivered system, and responsible people can detect and recover material failures.

## communicate

**Communicate** — Produce concise current documentation, reports, comments, or handover material for a specific reader and purpose.

- Lead with the outcome and implications for the intended reader.
- Explain what changed, why it matters, supporting evidence, and material limitations. Distinguish facts, inference, and unresolved questions.
- Separate learning tutorials, task-oriented guides, reference facts, and design explanations when those purposes differ.
- Preserve intent, contracts, unusual constraints, and consequential reasoning. Avoid narrating obvious implementation details, and apply the concrete prose discipline in [build/produce](build.md#produce) to cut filler and AI phrasing.
- Prefer clear names and structure over comments that compensate for avoidable complexity. Keep comments explaining unavoidable external constraints.
- Link authoritative records and detailed evidence rather than copying them. Generate inventories from metadata.
- Keep handover sufficient for a fresh worker: current outcome, pending work, required context, and practical next step.
- Do not assign humans checks the agent can already perform within its authority.

### Completion

The reader can act or evaluate the result without reading the whole execution history.

## Completion

Confirm the requested delivery occurred, identify the resulting artifact or operational state, and report meaningful remaining obligations. Measure delayed business outcomes according to the agreed plan.
