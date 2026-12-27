# Build

## Principles
Check current requirements. Keep edits reversible. Verify each increment. Use [scratch](cli.md#scratch) for disposable test output and builds.

## Route
| Section | Situation |
|---|---|
| [implement](#implement) | Add or change behavior in software or an automated process. |
| [produce](#produce) | Create a document, course, procedure, report, data set, plan or other non-code deliverable. |
| [refactor](#refactor) | Improve structure while preserving intended observable behavior. |
| [migrate](#migrate) | Replace interfaces, schemas, dependencies, or responsibilities. |
| [automate](#automate) | Repeat a predictable operation or verification procedure. |

## implement
Check files, stored data and governing rules. Confirm scope, outcome and checks. For larger repairs or order-sensitive effects plan first. Start with ownership, data and interfaces. Build the smallest working path through real boundaries, including exceptions, recovery and useful diagnostics. Add abstractions only for repeated structure or distinct responsibilities. Keep predictable rules deterministic and validate uncertain outputs. Update affected instructions. On failure use diagnose/root-cause. Never mask it by relaxing checks.

## produce
Name audience, action and format. Keep reviewable files or a dated export. Link authoritative facts. Check each increment, automate structure, gather evidence for judgments. Write concrete, active prose free of AI filler. Remove drafts and placeholders. Match external copies to the reviewed revision. Changing checks requires owner approval.

## refactor
Freeze observable behavior and effects. Separate structural edits from intentional behavior changes. Verify equivalence through supported interfaces. Remove duplicate state and wrappers first. Migrate controlled callers, retire old paths, test compatibility. Record discovered defects separately.

## migrate
Inventory callers, data and commitments. Plan staged rollback or forward recovery. Use repeatable migration steps. Protect existing data and verify the actual state after each stage. Test retries, concurrency and interruption on representative isolated data. Check indirect consumers. Remove temporary adapters when safe. Record remaining obligations and retirement conditions.

## automate
Prove one case manually. Script deterministic steps only. Bound inputs and effects, preview consequential writes, handle interruption, test errors and safe reruns. Keep useful evidence. Prefer one verified script over repeated manual work.

## Completion
Check the real artifact and reconcile affected contracts before claiming success.
