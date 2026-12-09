# Diagnose

## Principles
- Reproduce the observation before modifying its cause.
- Distinguish evidence, hypotheses, and assumptions; instrument uncertainty.
- Find the earliest invalid state and correct the class of defects.
- If repeated attempts fail the same check, directly test the premise before another fix.
- Establish what decision a measurement must inform.

## Route
| Section | Situation |
|---|---|
| [root-cause](#root-cause) | Bugs, defects, failed or failing checks, errors, crashes, regressions, stuck troubleshooting, wrong hypothesis, unexpected state, or process breakdowns. |
| [measure](#measure) | Optimize latency, cost, resource use, quality, or another measurable outcome. |

## root-cause

**Root cause** — Find and correct the causal source of defects, failed verification, and operational breakdowns.

- Capture the smallest representative reproduction, expected behavior, observed behavior, and environment.
- Time-box passive code reading: if reading files has not quickly narrowed the suspect area into a testable hypothesis, stop reading blindly—run a minimal reproduction or trace to observe real runtime state, dispatch a read-only Scout to map real callers and entry points, or ask the user to confirm the right area.
- Trace backward from the symptom to the earliest invalid state or decision. Instrument missing evidence.
- Form competing hypotheses and choose experiments that distinguish them. Consider common characteristics across failures, not only their magnitude.
- After repeated failure of the same approach, test the underlying premise directly. Note ruled-out hypotheses and key evidence in the task body so they survive context resets.
- Distinguish legitimate exceptional conditions from states the design should prohibit.
- Correct the defect class. Avoid masking it with unexplained guards, discarded values, broad retries, or suppressed errors.
- Add a proportionate regression check that fails for the original cause, then verify real affected behavior.
- Improve observability when discovery was unnecessarily difficult. Record durable causal knowledge in the relevant component or rule; leave transient investigation in the task.

### Completion

A reproducible causal explanation supports the correction, and evidence shows the relevant failure no longer occurs.

## measure

**Measure** — Measure and improve latency, cost, resource use, quality, or business-process performance through controlled experiments.

- State the decision the measurement supports, one primary metric, and constraints that must remain satisfied.
- Establish a reliable baseline and profile the actual limiting factor before optimizing.
- Freeze inputs, measurement procedure, and relevant environment. Check caching, skipped work, invalid outputs, and other false improvements.
- Change one hypothesis per experiment. Preserve successful changes independently and revert unsuccessful ones.
- Repeat enough trials to assess meaningful variation; report sample size and uncertainty. Avoid conclusions smaller than the measurement noise.
- Verify that local improvements matter to the complete workflow and preserve quality, correctness, and operational commitments.
- Stop or change the hypothesis when evidence plateaus. Do not accumulate unmeasured changes.
- Keep a compact experiment record containing hypothesis, change, measurement, and decision.

### Number audit (before reporting a benchmark or metric)

1. **Conditions & baseline:** State the exact inputs, environment, and sample size. For any comparison or improvement claim, compare against an unmodified baseline measured under the same conditions.
2. **Isolation (comparisons):** Confirm only one causal variable changed between baseline and candidate runs.
3. **False gains:** Rule out warm caches, skipped work, truncated runs, or smaller inputs.
4. **Output validity:** Verify the measured run produces the exact valid result.
5. **End-to-end impact (improvement claims):** Check whether a local change moves the whole-workflow metric that actually matters. Reporting a baseline, no measurable improvement, or an inconclusive result is valid when the experiment is sound.

### Completion

A reproducible experiment reports the measured baseline, improvement, unchanged outcome, or inconclusive result under stated conditions, with trade-offs and limits disclosed.

## Completion

Explain the cause or measurement outcome with reproducible evidence, verify any correction or observed effect, and retain useful observability. Route structural changes through design and build as needed.
