# Operate

## Principles
- A system is not done when deployed; it is done when people can run it, notice failures and recover.
- Measure what users and the business experience, not only what machines report.
- In an incident, restore service first, then understand, then prevent recurrence.
- Learn without blame; fix the system that allowed the mistake.
- Applies equally to software, automated business processes, AI pipelines and human workflows.

## Route
| Section | Situation |
|---|---|
| [readiness](#readiness) | Before first release or a significant change goes live |
| [observe](#observe) | Defining service objectives, signals, alerts and dashboards |
| [incident](#incident) | Something is broken or degraded for users now |
| [postmortem](#postmortem) | After an incident or near miss |
| [outcomes](#outcomes) | Checking whether delivered work produced the intended business value |

## readiness

**Operational readiness** — Confirm a system can be operated before it goes live.

- Owner and on-call (or responsible person) named; escalation path written down.
- Signals exist for the main user journey: is it working, how fast, how many errors.
- Rollback or forward-fix path tested; data migrations reversible or protected by backup.
- Runbook covers start, stop, common failures and who to call. Training done for human operators.
- Limits and costs known: capacity, quotas, supplier rate limits, spend alerts.
- Outcome measurement planned: metric, baseline, `measure_at` on the objective.

### Completion

A named owner could handle the first failure tonight without the builder.

## observe

**Observe** — Define service objectives, signals and alerts that reflect user experience.

- Write one or two service objectives per user journey (e.g. 99.5% of bundles validated within 2 s over 28 days).
- Alert on symptoms users feel and on fast error-budget burn, not on every internal metric.
- Every alert has an owner and a runbook link; an alert nobody acts on is removed.
- For human or AI steps, track queue age, rework rate and quality samples, not only throughput.
- Keep dashboards few: one per journey, starting with the objective.

### Completion

A failure that matters to users pages someone with enough context to act.

## incident

**Incident response** — Respond to a live failure: stabilize, communicate, recover, then investigate.

1. Declare it. Name one incident lead. Open one log with timestamps.
2. Assess impact: who is affected, how badly, is it growing?
3. Stabilize first: roll back, disable the feature, fail over, pause the automation. Prefer reversible actions.
4. Communicate on a fixed cadence to affected people and stakeholders: what we know, what we do, next update.
5. Verify recovery from the user's side, not only the dashboard.
6. Close with a timeline and hand over to [postmortem](#postmortem).

Act within incident authority: emergency rollback is pre-authorized; data deletion, customer-facing statements and permanent fixes follow normal approval.

### Completion

Service is restored and verified, stakeholders were informed, and the timeline is captured.

## postmortem

**Postmortem** — Learn from incidents and near misses and prevent the class of failure.

- Blameless: describe decisions people and agents made and why they seemed right at the time.
- Timeline, impact, detection (how and how late), response, root cause (use diagnose/root-cause).
- Ask why the system allowed it: missing check, weak boundary, unclear ownership, misleading signal.
- Actions: few, owned, dated, and structural where possible (route to improve/enforce). Each becomes a task.
- Update the affected rule, component or process records.

### Output

```
Impact · Detection · Timeline · Cause · What made it possible · Actions (owner, date, task ID)
```

### Completion

Actions exist as tasks with owners, and the same failure class is prevented or detected sooner.

## outcomes

**Business outcomes** — Measure whether delivered work produced the intended business value, and decide what to do next.

Delivery and value are separate lifecycles. An objective moves through stages:
`hypothesis → baseline → measuring → evaluated → retained | revised | retired`.

- Before building: write the metric, owner, baseline (or plan to get one) and observation window on the objective.
- When supporting work is delivered: set `stage: measuring` and `measure_at`. The gate reminds you; `chimera due` lists what is due.
- Measure honestly: compare with baseline, consider seasonality and other changes, report uncertainty.
- Decide with the owner: retain, revise the approach, or retire the feature. Record it as a decision.
- Never present technical acceptance as business success.

### Completion

The objective has an evaluated result and a recorded decision about what happens next.

## Completion

Owners can detect, respond to and recover from failures, and business outcomes are being measured on schedule.
