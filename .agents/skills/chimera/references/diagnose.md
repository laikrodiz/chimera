# Diagnose

## Principles
Separate observations, assumptions and hypotheses. Measure changes against a baseline.

## Route
| Section | Situation |
|---|---|
| [root-cause](#root-cause) | Bugs, defects, failed or failing checks, errors, crashes, regressions, stuck troubleshooting, wrong hypothesis, unexpected state, or process breakdowns. |
| [measure](#measure) | Optimize latency, cost, resource use, quality, or another measurable outcome. |

## root-cause
Time-box passive code reading. Reproduce a minimal failure. Trace callers back to the earliest invalid state. If the cause is uncertain, predict where competing explanations would first give different results. Check that boundary. Fix the earliest broken assumption, then confirm downstream effects. After repeated failures test the shared premise directly. Record ruled-out hypotheses and evidence in the task. Fix the defect class. Never mask it with speculative guards, dropped values, broad retries or suppressed errors. Keep a test that catches the original and verify the actual workflow.

## measure
Define decision, primary metric and quality guardrails. Profile the bottleneck. Freeze inputs and environment. Alternate paired trials, change one variable and compare full, correct outputs. Exclude skipped work, warm caches and truncation. Report procedure, baseline, sample size, spread, costs and end-to-end effects. Treat changes within measurement noise as inconclusive. Record the hypothesis, result and decision. Stop at a plateau. For a required gain, challenge the scorer with a tie, a loss and a change of conditions. A non-regression check cannot prove improvement. Use [measured criteria](records.md#tasks).

## Completion
Retain reproducible evidence for the cause and verified effect.
