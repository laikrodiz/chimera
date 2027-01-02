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
Identify what remains unproven. Use current evidence first. Let `finish` run registered checks once. Before an extra run name the gap, changed input, new risk or required trial. Diagnose failures before retrying. Save useful new cases as focused project tests within scope. When combining checks, retain each assertion on intermediate values. Two errors can cancel each other out.

Derive assertions from authoritative criteria through real interfaces. Test normal, boundary, invalid, concurrent and recovery behavior as relevant. Use distinguishable examples including ties. Never compute expected values with the implementation under test. Unless the method itself is required, a check should reject the defect and accept an equivalent implementation. Use [runtime](#runtime) evidence for effects beyond the check. A mock cannot establish real integration. For a live dependency check the actual output against the current receiver, including supported limits. A health signal or version alone cannot show compatibility. Keep the full test when a smaller one cannot cover the same behavior. Reproduce defects and follow [regression](cli.md#software-regression-checks). Prove important checks reject a plausible wrong result. Require this for critical rules. For variable results agree the workload, metric and meaningful threshold first. Balance comparison order. Retain all samples, including losses. Never retry until a gain appears. Pair file checks with judgment where needed.

## runtime
Use the project's existing check or operating procedure when it fits. Follow the user's path through the relevant handoff. Check visible and lasting effects, including failures and retries that matter. Control setup and cleanup. Live effects require specific permission. Past results cannot establish current external state. Keep independent evidence and logs by reference. Report environment, version and gaps. Repeat invalidated checks. Requested live trials need proves: [live] and real observation. Never infer deployment from simulation.

When project edits are authorized, prefer extending an existing test. For a new check, register the command in chimera.yml before locking the plan and write the test under tests/ after start. Respect locked checks. Use always for project checks and acceptance for task checks. At the second manual trial, [automate](build.md#automate) worthwhile repeatable steps. Keep one-offs in task evidence. Update an existing procedure only for recurring steps a test cannot cover.

## review
Compare the exact revision with request, exceptions, contracts and current records. Use recorded checks. Independently challenge assumptions, test uncovered boundaries and reproduce findings. Keep required witnesses. Separate confirmed defects, unresolved risks and preferences. Include reproductions. Preserve failed attempts and inconclusive evidence. No findings cannot prove completeness. Apply authorized rubrics. Check reviewer sensitivity with a known error if needed. Recheck fixes. Review-only means no edits. Use platform identity for binding approval. Follow [reviews](cli.md#evidence-and-reviews).

## formal
Simplify first. Use formal checks only for serious unresolved risk beyond ordinary tests. Avoid automatic tool installation. Name property, assumptions, consequence and bounds. Model concurrency, failure and fairness where relevant. Connect the model to shipped behavior. Test a deliberate violation. Investigate counterexamples without weakening requirements. Revisit changed assumptions. State remaining gaps and run integration tests.

## impact
Use [knowledge/retrieve](knowledge.md#retrieve) and `impact --changed --situation "what changed"`.

## Completion
Report evidence or gaps per criterion. Acceptance alone never authorizes delivery.
