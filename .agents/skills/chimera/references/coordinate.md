# Coordinate

## Principles
Lead owns investigation, design, records and integration. Keep reviewers independent.

## Route
| Section | Situation |
|---|---|
| [delegate](#delegate) | Assign a task or independent verification. |
| [compete](#compete) | Compare independent approaches or obtain independent judgment. |
| [autonomous](#autonomous) | Work continues unattended, across sessions, or through many iterations. |

## delegate
Honor user limits. Finish dependencies first. Keep small work with Lead. Delegate only when enabled, isolated and likely faster after integration. Use one workspace per assignment at dispatch. Settle interfaces, invariants and exclusive writes. For shared steps, [choose one proven tool](build.md#automate) before dispatch. Keep it read-only and separate outputs. After approval, use [wave --prepare](#worker-commands) for the selected unstarted tasks. Give each Engineer TASK-ID only its assignment. Lead owns records. Keep others out of owned paths. Isolate ports, builds, temporary files, stores, data and browser profiles for workers and Verifiers.

### Child model profile

Respect overrides. Match Engineer model and effort to Lead. For routine plans or scripted trials use a Verifier one tier lower at medium effort. For sensitive, rigorous or difficult work use Lead tier at high effort. Escalate doubts. If unavailable use Lead model at medium or current effort. Check actual model. No unauthorized provider switch. Report limits. Group compatible observations. Use existing evidence for result review unless a distinct trial, new risk or specific doubt requires more.

### Scheduling and integration

Use [rolling copies](#worker-commands) or [Git](cli.md#work-on-a-task). Collect promptly. For independent workers already stopped use `collect ID ID ...` once. Start eligible tasks while others finish. During checks inspect dependencies without changing inputs. Fresh Git worktrees omit uncommitted changes. Inspect the base before aborting. Land staged work before final verification. Never guess conflict resolution. Report helper names, scopes and constraints together. Review records and check the whole request.

### Cancellation and recovery

On change [preview](amend.md#amend-a-request). Pause affected workers. Never collect retired work. Confirm cancellation actually stopped processes. Preserve dirty, disputed or unverified copies until Lead inspection. Past status never authorizes resumption. Check current authority, full request, context, working files and worktrees. Discard late results from canceled workers.

### Worker commands

After approval, [delegate](#delegate) unstarted tasks with `wave --prepare ID ID ...`. Dispatch only on success with the returned root, name, owns and brief. For active tasks inspect work before `wave ID ...` and `brief TASK-ID --role engineer`. No extra worktree. For deletions, links or history use Git and `integrate SOURCE --task TASK-ID`. Land staged work. The host keeps its worktrees.

Once workers and tests have stopped, use `collect ID ID ...` in main without waiting for a group, or `collect TASK-ID` for one or interrupted collection. It checks before and after installation and finishes complete sets. Stop on failure. Preserve edits. Resume only pending IDs. Follow review instructions. At `REQUEST VERIFIED` eligible copies retire. Report `Storage kept` paths and reasons. Honor later clearance notices. Never rerun checks for cleanup. Only the user initiates `clean`.

## compete
Bound cost. Give isolated candidates equal inputs and criteria. Judge actual artifacts blind when feasible. Investigate disagreement. Report substitutions and failures. Recheck the integrated choice.

## autonomous
Agree scope, authority, budgets, stop conditions and handoff. Demonstrate verification first. Test risky assumptions early. Checkpoint artifacts, decisions, evidence, current state and next steps. Detect stalls from results and change strategy. Never expand permissions or weaken acceptance. Defer irreversible decisions beyond authority. Respect stop conditions. Use external protection when an agent must be unable to alter its own controls.

## Completion
Account for every assignment. Missing results leave scope unverified. Report unresolved overlaps.
