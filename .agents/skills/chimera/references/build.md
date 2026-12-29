# Build

## Principles
Check requirements. Keep edits reversible. Test each increment where it can fail.

## Route
| Section | Situation |
|---|---|
| [implement](#implement) | Add or change behavior in software or an automated process. |
| [produce](#produce) | Create a document, course, procedure, report, data set, plan or other non-code deliverable. |
| [refactor](#refactor) | Improve structure while preserving intended observable behavior. |
| [migrate](#migrate) | Replace interfaces, schemas, dependencies, or responsibilities. |
| [automate](#automate) | Repeat a predictable operation or verification procedure. Repetition or bulk automation. |

## implement
Investigate the next required step. If two probes add no evidence, change approach or report the blocker. After two failed repairs reassess the root cause before another attempt. Let slow checks finish. Never skip required checks, rereads on recovery or independent review.

Check scope, stored data, rules and coverage. Plan repairs spanning files or risking sequence errors. For spelling edits confirm mapped descriptions still apply. Define ownership, data and interfaces. Subtract before adding. Build the smallest path with recovery and diagnostics. Abstract repeated work or separate responsibilities only. Keep rules deterministic. Validate uncertain outputs. Update affected instructions. Use [scratch](cli.md#scratch) for disposable output. When ready, go straight to `finish`. On failure use diagnose/root-cause. Never relax checks to pass.

## produce
Name audience, action and format. Keep reviewable files or a dated export. Link authoritative facts. Check each increment, automate structure, gather evidence for judgments. Write concrete, active prose free of AI filler. Remove drafts and placeholders. Match external copies to the reviewed revision. Changing checks requires owner approval.

## refactor
Freeze observable behavior and effects. Separate structural edits from intentional behavior changes. Verify equivalence through supported interfaces. Remove duplicate state and wrappers first. Migrate controlled callers, retire old paths, test compatibility. Record discovered defects separately.

## migrate
Inventory callers, data and commitments. Plan staged rollback or forward recovery. Use repeatable migration steps. Protect existing data and verify the actual state after each stage. Test retries, concurrency and interruption on representative isolated data. Check indirect consumers. Remove temporary adapters when safe. Record remaining obligations and retirement conditions.

## automate
Check existing commands and built-ins first. Verify trust, inputs, scope and effects. Reject stale tools. Keep tiny edits direct. For a batch or a second use, script predictable steps if this saves work. First verify one example independently. Keep judgment and approvals separate.

Limit writes. Preview consequential changes. Stage and validate output before replacing existing files. Test errors, interruption and safe reruns. Reuse tools only with current inputs and evidence.

Run trials in [scratch](cli.md#scratch) while active, before `finish`. Before cleanup, keep proven recurring tools within authorized scope. Record the command, inputs, owner and failure action once in the relevant guide or process. Respect ownership and locked checks.

## Completion
Check the real artifact and reconcile affected contracts before claiming success.
