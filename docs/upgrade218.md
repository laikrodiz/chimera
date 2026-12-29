# Verification and execution history in 2.18

Chimera now uses the decision for the current plan when it tells the Lead what to do next. A repeated submission of an approved plan points to the next start. A rejected one shows the findings. New or corrected work still needs all reviews required by the project.

## When to stop

- Finish the complete request once. If it is waiting for result review, send that revision to the independent Verifier. Repeating finish on current, stable evidence returns the pending decision without relaunching the checks.
- After approval, run the combined finish to complete acceptance. At `REQUEST VERIFIED`, keep the evidence and report the outcome or follow the authorized handoff.
- A provisional `check` on a completed request or one awaiting a decision stops with a nonzero exit. It makes no claim that checks ran. Changed inputs reopen the applicable work.
- Explicit `finish` on completed work still refreshes mandatory checks, including live commands. Configured retries, independent trials, defect restoration, unstable results and environmental probes keep their own rules. A prior duration cannot grant a pass.
- After two reproducible failures on an identical, tracked check, diagnose the cause. Correct the inputs or explain a diagnostic retry with `check TASK-001 --reassess "reason"`. Use `finish TASK-001 --reassess "reason"` to refresh live evidence while review is pending. A reason cannot remove a rejection or bypass a required approval. Never put secrets in command arguments.

The retry limit counts failed measurements with the same reusable input binding. It does not count individual attempts inside one configured retry policy. Missing, live, uncertain, changed or unstable inputs never justify reusing a pass. Earlier independent checks may already have run when a blocked check is reached. For repairs on different revisions, reassess after two failed repairs. For unproductive investigation, change approach after two probes. These last two decisions require judgment.

## Review a correction

Inspect the whole scope before deciding. Report all material gaps together. State what could go wrong, which check would miss it and when the evidence can exist. If a blocker prevents inspection, mark the affected finding `Unassessed: reason`. An unassessed item cannot support approval. Older partial rejections still block. Their missing keys are reported on submission. A repeated rejection prompts a wider diagnosis.

For a method correction before work starts, update the task and replan with the original request, task IDs and risk routes. Keep all existing obligations. Use [amendment](../.agents/skills/chimera/references/amend.md) for changed requirements or started work.

The same independent Verifier can recheck a focused correction. Read the new packet and check side effects. Use a fresh Verifier for a material change, dispute, or lost independence. Keep plan reviewers out of result review, including earlier reviewers on record. Local names are attribution only. The host chooses agents.

## Inspect costs

Run at the project root. Replace the ID with a member of the request.

```sh
python3 .chimera/chimera.py status TASK-001 --stats
python3 .chimera/chimera.py status --stats
```

The first command reports the local request. The second reports direct project checks. Neither runs checks or grants approval. The JSON includes recent operations and totals. Check `partial` before using the totals.

- `attempts` counts measured check attempts including retries. A shared execution counts once. A reused measurement contributes zero attempts and zero new check time.
- `reused` counts reused results. `decisions` counts review approvals and rejections. Neither is a count of agent sessions.
- `start` and `end` are Unix milliseconds. `ms` measures elapsed time. Check durations use the existing rounded attempt timings. Parallel check durations can overlap. `operation_ms` excludes nested collection time from the outer operation. It is not the time from the user's request to delivery.
- A check with a tracked binding has a short input identifier. A missing identifier means the history cannot compare the inputs. The checker uses its original full evidence for every decision.
- Host token usage, session count and temporary disk use are unavailable to this portable engine. They appear as `null`. External shell commands, other agents, environment probes and time spent reasoning are outside the check count.

History stays in `.chimera/local/work/<first task ID>/activity.json` or `_direct/activity.json`. The limit is 64 KiB per history. Older events may be dropped. Damaged history has no authority. The log omits command text, output, reviewer notes and file contents. A crash or an unavailable log can leave missing events. Keep project names and check identifiers free of sensitive data.

## Upgrade

Use the [existing project upgrade instructions](getting-started.md#upgrade-an-existing-project). No new service, host hook, project setting or workflow mode is required. Existing projects keep their review policy. Historical tasks do not gain retroactive measurements. The protected GitHub workflow keeps its own checks and approvals.

