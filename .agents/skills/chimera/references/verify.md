# Verify

## Principles
Use independent expectations and real artifacts. Keep failures, omissions and uncertainty visible.

## Route
| Section | Situation |
|---|---|
| [tests](#tests) | Design automated checks or assess whether tests are meaningful. |
| [runtime](#runtime) | Verify real workflows, persisted state, or operational effects. |
| [review](#review) | Independent or subjective judgment is needed. |
| [formal](#formal) | Critical properties require exhaustive or mathematical analysis. |

## tests
Derive assertions from authoritative criteria through real interfaces. Test normal, boundary, invalid, concurrent and recovery behavior as relevant. Use distinguishable examples including ties. Never compute expected values with the implementation under test. A mock cannot establish real integration. Test handoffs separately. Reproduce defects and follow [regression](cli.md#software-regression-checks). Prove important checks reject a plausible wrong result. Require this for critical rules. For variable results use invariants, representative samples, explicit thresholds and repeated trials. Pair file checks with judgment where needed.

## runtime
Exercise the actual workflow and handoffs in the intended environment. Inspect visible and persisted effects, external calls, failures and retries. Control setup and cleanup. Save reusable trials under tests/ and register them in chimera.yml. Use always for project checks and acceptance for task checks. At the second manual trial, [automate](build.md#automate) worthwhile objective steps. Preserve independent evidence. Keep logs by reference. Report environment, version and gaps. Repeat invalidated checks. For requested live trials require proves: [live] and real observation. Never infer deployment from simulation.

## review
Compare the exact revision with request, exceptions, contracts and current records. Independently test boundaries and reproduce findings. Separate confirmed defects, unresolved risks and preferences. Include reproductions. Preserve failed attempts and inconclusive evidence. No findings cannot prove completeness. Apply authorized rubrics. Check reviewer sensitivity with a known error if needed. Recheck fixes. Review-only means no edits. Use platform identity for binding approval. Follow [reviews](cli.md#evidence-and-reviews).

## formal
Simplify first. Use formal checks only for serious unresolved risk beyond ordinary tests. Avoid automatic tool installation. Name property, assumptions, consequence and bounds. Model concurrency, failure and fairness where relevant. Connect the model to shipped behavior. Test a deliberate violation. Investigate counterexamples without weakening requirements. Revisit changed assumptions. State remaining gaps and run integration tests.

## impact
Use [knowledge/retrieve](knowledge.md#retrieve) and `impact --changed --situation "what changed"`.

## Completion
Report evidence or gaps per criterion. Acceptance alone never authorizes delivery.
