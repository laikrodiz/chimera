# Verify

## Principles
- Derive expectations from authoritative intent independently of the implementation.
- Match verification to the actual artifact, environment, consequences, and failure modes.
- Prefer direct execution. Compilation, confident explanations, and worker reports provide limited evidence.
- Cover system-wide behavior as well as local contracts.
- Keep failed, absent, and inconclusive checks visible. Changed dependencies can invalidate earlier evidence.

## Route
| Section | Situation |
|---|---|
| [tests](#tests) | Design automated checks or assess whether tests are meaningful. |
| [runtime](#runtime) | Verify real workflows, persisted state, or operational effects. |
| [review](#review) | Independent or subjective judgment is needed. |
| [formal](#formal) | Critical properties require exhaustive or mathematical analysis. |
| [impact](#impact) | A change can affect consumers, data, trust boundaries, or other workflows. |

## tests

**Tests** — Design tests with independent expectations and assess whether they detect the behaviors and failures that matter.

- Trace each important check to a criterion or invariant. Derive expected results from the authoritative rule, an independent reference, or hand-worked examples.
- Avoid calculating the oracle with the same implementation under test. A mocked collaborator cannot establish that the real integration works.
- Test observable behavior through supported contracts. Preserve freedom to refactor internals.
- Select normal, boundary, invalid, exceptional, and concurrent cases according to actual risk. Include persisted state and relevant side effects.
- For a defect, reproduce failure before correction where practical. For consequential checks, introduce a targeted known defect or negative fixture to establish sensitivity.
- Separate unit, integration, and whole-workflow checks according to what each can prove.
- Use invariants or metamorphic properties when exact outputs vary. For probabilistic work, use representative repeated trials and explicit quality thresholds.
- For documents, procedures, reports and data, the objective parts are checks too: required sections, exact statements, links, length, required columns, no placeholders. Use built-in checks, and prove each important one with a known-bad sample it must reject.
- Keep tests proportional. Avoid checks that merely mirror implementation or add maintenance cost without detecting a plausible failure.

### Completion

The checks fail for meaningful violations, survive valid internal changes, and cover the required acceptance independently.

## runtime

**Runtime** — Verify real product or operational behavior, underlying state, and external effects in a representative environment.

- Execute the actual user or operator workflow using realistic inputs and the intended interfaces.
- Inspect both visible results and underlying effects: persisted records, external calls, files, notifications, or handoffs as applicable.
- Make setup, execution, observation, and cleanup reproducible. Use stable identifiers and controlled test data.
- Verify error, interruption, recovery, and repeated execution where those threaten the contract.
- Include human handoff completion and required operational evidence in non-software workflows.
- Tie results to artifact contents, configuration, relevant knowledge, test inputs, and environment. Record limitations of substitutes or unavailable dependencies.
- Keep raw logs and artifacts addressable; return compact findings and references to the coordinator.
- When you verify the same objective workflow by hand more than once (driving an app, CLI, API, or checking a deliverable), turn that trial into a repeatable script under `checks` in `chimera.yml`, then wire it so verification actually runs it: list project-wide checks under `always` (with `covers:`) and task-specific checks in an acceptance criterion. When you write a browser, CLI, or API verification script during a task, save it in `tests/` and wire it into `chimera.yml` when practical rather than running it inline and discarding it. Keep observations that require human judgment as manual criteria (`observe`).
- Reverify when relevant changes invalidate prior evidence. Do not claim production behavior from an unrepresentative simulation.

### Completion

The running workflow demonstrates the intended outcome and relevant side effects, with reproducible evidence and clear limits.

## review

**Review** — Obtain independent adversarial review or authorized subjective judgment for consequential artifacts and acceptance.

- Give reviewers the intended behavior, relevant constraints, artifact revision, and acceptance criteria.
- Keep implementation and independent review separate where consequence warrants it. Ask reviewers to test assumptions and attempt concrete failures.
- Require technical findings to include a reproducible case or clearly bounded evidence. Reproduce consequential defects independently and group them by root cause.
- Separate confirmed defects, unresolved risks, and preferences. A lack of findings is a valid result, not proof of completeness.
- For creative or product judgment, use the authorized rubric and examples. Record the reviewer's decision and source without inventing approval.
- Preserve all verified findings regardless of which worker produced them. Review corrected behavior before closing material findings.
- To test a rubric or a reviewer, plant a known error in a copy and confirm it is caught before trusting a clean result.
- Keep remediation separate when the requested scope is review only.
- Treat self-reported reviewer metadata as attribution; use the actual review system when identity or independence must be enforced.

### Output

```
Verdict: approve | request changes · Revision: <commit>
Per criterion: AC-ID pass/fail/unverified + evidence
Findings: confirmed defects (with reproduction) · risks · preferences
Knowledge: records checked and whether they still match
```

In local mode, record real observations and missing evidence with the task. In GitHub mode, submit the required platform review after checking each assigned criterion.

### Completion

Required judgments and findings are recorded against the exact artifact, with unresolved matters visible to the accepting authority.

## formal

**Formal** — Assess critical invariants through model checking, proof, or bounded exhaustive analysis when ordinary tests leave material uncertainty.

- Name the property, failure consequence, and assumptions before selecting a method.
- Use state exploration for transitions, concurrency, and retries; use proof or code analysis when the property and implementation support it.
- Model relevant environmental behavior, failure, and fairness assumptions explicitly. Keep the model connected to actual implementation contracts.
- Bound the explored state space visibly. Explain what finite checks or a model-level proof leave unestablished about the running system.
- Inspect counterexamples and correct the model or implementation based on evidence; never weaken the required property merely to obtain success.
- Introduce a targeted invariant violation to establish that the verification detects it.
- Reassess the model after changes to corresponding behavior or assumptions.
- Use runtime and integration verification alongside formal results. Probabilistic quality judgments require empirical evaluation under stated conditions.

### Completion

Provide the checked property, method, result, assumptions, bounds, and connection to the delivered artifact.

## impact

**Impact** — Evaluate change consequences across dependencies, persistent data, external consumers, and relevant trust boundaries.

- Trace changed contracts to direct and indirect consumers, data, workflows, operators, and external dependencies.
- Identify the critical assumptions on which a safe change depends; distinguish evidence from plausible speculation.
- Assess consequences, likelihood, detectability, and recovery where they influence the decision.
- Probe decisive assumptions with targeted execution, realistic fixtures, or representative process trials.
- Check cross-component properties and failure propagation alongside local correctness.
- Separate confirmed risks, disproven risks, and unresolved uncertainty. State evidence gaps when dependency mappings may be incomplete.
- Determine which existing evidence becomes stale and which checks need repetition. Avoid indiscriminate retesting without a concrete reason.
- Route outside-authority consequential choices to the appropriate owner; reuse the user's existing approval and defined boundaries.

### Completion

The change has an evidence-based impact assessment and a proportionate verification or recovery plan for material remaining risks.

## Completion

Each acceptance criterion has applicable evidence or an explicit unresolved gap. Acceptance and deployment remain separate decisions with their own existing authority.
