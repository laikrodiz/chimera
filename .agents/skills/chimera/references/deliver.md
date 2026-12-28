# Deliver

## Principles
Release only with permission and current evidence. Resolve documentation first.

## Route
[Integration](#integrate) · [Release and recovery](#release) · [Handover](#communicate)

## integrate
Limit changes to related work and records. Stack real dependencies only. Check local finish or the protected GitHub gate on the exact revision. Investigate failures. Never weaken policy, contracts or tests to pass. Recheck conflict resolutions. Confirm the merge completed and verify the actual merged revision. Preserve unrelated edits and evidence.

## release
At submission bind each known target as `delivery: {ref: "destination"}`. Keep secrets out. The reference grants no permission.

For authorized delivery or recording an earlier handoff, reuse IDs and procedure. If proof is missing or build, target, procedure or risks changed, stop and replan.

1. Match digest, configuration, target and access policy. Run `doctor` and combined `finish TASK-ID ...` even if already accepted or sent. Require `REQUEST VERIFIED`. Keep release checks.
2. Confirm owner, approvals, migration order, tested recovery and operator readiness. Check [readiness](operate.md#readiness) before first release or significant changes. Stage risky rollouts.
3. Inspect uncertain results before retrying. If already sent, verify the existing receipt. Never send again for proof. Otherwise deploy authorized bytes once without a separate rebuild or repeat review. Check receipt, live version, access and behavior as a user. Monitor signals.
4. If delivery.ref becomes known or evidence changes, record the change and refresh with combined `finish` and required review. Only after confirmed handover record accepted tasks with `move TASK-ID delivered`. It never deploys or grants permission.

Only for [disposable builds](setup.md#scratch) staged with `scratch --release NAME`, seal with `scratch --released NAME` after publication. Keep evidence separate. Record training and open issues. Measure value separately.

## communicate
Follow build/produce. Lead with the outcome. State changes, evidence, limits, risks, owners and next actions. Link decisions and artifacts. Separate instructions from background. Perform authorized checks yourself. When documenting a repeatable procedure, give the verified commands, their conditions and when to stop.

## Completion
Identify the delivered version and any remaining obligations.
