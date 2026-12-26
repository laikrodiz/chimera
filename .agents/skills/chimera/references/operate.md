# Operate

## Principles
Name accountable operators. Verify outcomes through user experience.

## Route
| Section | Situation |
|---|---|
| [readiness](#readiness) | Before first release or a significant change goes live (including service signals and alerts) |
| [incident](#incident) | Something is broken or degraded for users now |
| [postmortem](#postmortem) | After an incident or near miss |
| [outcomes](#outcomes) | Checking whether delivered work produced the intended business value |

## readiness
Before release, test rollback, data recovery, capacity, quotas and costs. Set user-visible service objectives. Test alerts for user impact. Give each alert an owner and runbook. Document owner, runbook, training, on-call and escalation. Set baseline and measure_at.

## observe
See [readiness](#readiness).

## incident
Appoint a lead. Timestamp actions. Assess harm. Within stated incident authority contain damage and restore service first. Prefer reversible steps. Require normal authorization for permanent changes and external statements. Communicate on schedule. Verify user recovery. Preserve evidence for [postmortem](#postmortem).

## postmortem
Document timeline, impact, decisions, detection, causes and enabling conditions without blame. Assign dated prevention tasks, update records and test safeguards.

## outcomes
Before building record hypothesis, metric, owner, baseline or baseline plan and observation window. On delivery set stage to measuring and set measure_at. Use due for follow-up. Evaluate against baseline and confounders. Owner chooses retain, revise or retire. Record the decision and evidence. Technical acceptance alone establishes no business outcome.

## Completion
Confirm owners can detect, respond and recover. Schedule outcome measurement.
