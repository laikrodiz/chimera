# Plan

## Principles
Use testable outcomes. Track later business value separately.

## Route
| Section | Situation |
|---|---|
| [decompose](#decompose) | Split features or processes into tasks and determine execution order. |
| [acceptance](#acceptance) | Establish readiness, completion criteria, evidence, or acceptance authority. |

## decompose
Split before scheduling for an Engineer without chat history, even if sequential. Keep cohesive features and common-cause fixes together. Split work too large to review or recover. Include business and operational outcomes. Use product for multiple outcomes. Give each a task and check, even in one file. Require each to pass independently in isolation with only its prerequisites. Agree interfaces, data and invariants. Test real handoffs together. Use depends_on for prerequisites and shared writes, never integration alone.

1. Reuse applicable records. If missing, capture the authorized behavior in a stable feature or rule first. Preserve parent approvals and links. Use related_to for partial work, [supersedes](records.md#common-fields) for full replacements. Mask secrets and private identifiers with labeled placeholders. Otherwise copy the user's full request verbatim, including opening text and exclusions. Preserve line breaks and original order. Map every nonblank line to criteria (lines: [1], expect, proves). Cite stable acceptance sources outside edits. Keep descriptions being edited separate from governing sources.
2. Before local planning, register missing checks in chimera.yml. Inspect commands including `always`, sensitivity and integration. Set [reusable](records.md#checks-in-chimerayml) true for deterministic checks with tracked inputs, false otherwise. Mark new independent checks `parallel_safe: true` only if safe together. Preserve existing choices and protections. Follow [GitHub approvals](guide.md). Automate objective checks. Give software tasks distinct checks. Reserve the combined command for --integration. Keep unfinished dependencies out of always. List only tested files in `covers`, including integration and tests outside acceptance_tests. For documentation test presence and meaning. Reject incomplete content. Allow equivalent wording unless exact text matters. Require sensitivity for critical rules. Use required result review for judgment without duplicate manual observations. For bugs follow [regression rules](cli.md#software-regression-checks).
3. Pipe [new tasks](cli.md#submit-tasks) to `plan ROUTE --submit` or request to `plan ROUTE TASK-ID ...`. Add --also for shared routes, --review on request, --integration CHECK for multiple tasks. Draft separately via `new task "Title"`. Compare every obligation and exclusion in the original request with the criteria before editing. On changes or reset reread the full request, files and `context TASK-ID`.

   **Lead updates.** Use prose for one task. For multiple tasks show this request’s compact Markdown table after registration, before edits. Use confirmed states. No extra display calls. Group changes in one line. Flag blockers immediately. Refresh mid-work only on request or material plan changes.
4. For [required reviews](cli.md#review-selection) give a fresh Verifier the request, decisions and root. Wait for required approval. Lead investigates and maintains records. Start ready tasks together with `start TASK-ID ...`. [Delegate](coordinate.md#delegate) disjoint ready tasks with `wave --prepare ID ...` before start. For existing workers use `brief TASK-ID --role engineer`. Respect user and project limits.
5. For uncertainty prototype early. `check TASK-ID` gives feedback only. Preserve exceptions, limits, dates, units, owners, escalation and rationale. Resolve conflicts with the owner. [Update affected documentation](knowledge.md#maintain) or [reconcile TASK-ID](cli.md#documentation-evidence). [amend](cli.md#amend-a-request) changed requirements. For live trials use `proves: [live]` and [observe](cli.md#work-on-a-task) with independent Verifier. Only user gives product-owner signoff.
6. Finish prerequisites first. Run `finish` with all IDs on final files. Subsets stay pending. For `review result`, repeat `finish` once after result approval. Only `REQUEST VERIFIED` confirms the request. Resume via `status TASK-ID --handoff`.

   **Lead's final reply.** Always include both parts in order before the table.
   - **Result** — User outcome, verdict, evidence and gaps. Separate local checks from live results. Elapsed time only when measured end to end.
   - **Try** — One safe example and expected result. If blocked, use **Next** instead — who can unblock it and how.

   For multiple tasks end with the updated `ID | Outcome | Status` table.

## acceptance
Freeze requirements before edits. Define expected results independently. If judging documentation, check meaning, exceptions and impact across original and revised records. Protect tests. Add sensitivity checks for critical rules. For human judgment specify role, trial and evidence files. See [fields](records.md#tasks) and [GitHub](guide.md).

## Completion
Check each owner, prerequisite and independent result. Cover integration and shared invariants.
