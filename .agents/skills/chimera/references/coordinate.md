# Coordinate

## Principles
- Keep accountability with a named Lead and one owner per deliverable.
- Resolve blocking dependencies before parallelizing independent work.
- Use the smallest sufficient worker set; Lead owns root-cause diagnosis and design judgment.
- Exchange self-contained briefs, compact findings, and artifact references.
- Isolate concurrent mutation. Natural-language cooperation is insufficient for shared-state safety.

## Route
| Section | Situation |
|---|---|
| [delegate](#delegate) | Assign a task or independent verification. |
| [compete](#compete) | Compare independent approaches or obtain independent judgment. |
| [autonomous](#autonomous) | Work continues unattended, across sessions, or through many iterations. |

## delegate

The Lead investigates, designs, plans, maintains records and integrates. Trace callers, contracts and tests. Report evidence and gaps. Delegate only independent work that saves time or supplies required verification.

### Assignments

- **Engineer TASK-007** builds TASK-007 in an isolated copy. Use the full task ID and `brief TASK-ID --role engineer`. Write only owned files. A separate research or documentation deliverable can be a task. Leave project records to the Lead. Keep the Lead out of active worker files.
- **Verifier** inspects actual work without editing it. Give plan and result reviews to different fresh sessions. Follow [review commands](cli.md#evidence-and-reviews). Only manual observations need the revision from `brief TASK-ID --role verifier`.

### Child model profile

Honor explicit overrides. Engineers match the Lead’s model and effort. For bounded, routine plan reviews and scripted trials, use a fresh Verifier one tier lower at medium effort. Escalate ambiguity or conflicting evidence before approval. For rigorous work, sensitive changes, design, security, architecture or difficult result reviews use the Lead’s tier at high effort. If a lower tier is uncertain or unavailable, use the Lead’s model at medium effort or retain its effort if necessary. Check the actual model. Never switch providers without permission. Report unsupported assignments.

### Scheduling and integration

Use `ready` with this request’s IDs. Respect dependencies, slot limits and user preferences. For substantial independent tasks, settle interfaces, ownership and invariants before parallel work. Otherwise build sequentially. Start eligible tasks before dispatch. Preserve all checks and reviews.

- [Rolling copies](cli.md#rolling-work): run `wave`, assign one Engineer per returned root, then `collect` one result at a time. Recheck readiness after each result.
- [Git worktrees](cli.md#work-on-a-task): use isolated branches for history, deletions or linked files. With commit permission, integrate each task into the run checkout with `integrate <worktree-or-branch> --task TASK-ID`. Run `land` before verifying. Preserve dirty worktrees. If the base moved, inspect before using `land --abort`. New worktrees branch from HEAD and need prior changes committed. Never commit without permission.
- Finish prerequisites before dependents. Reconcile documentation and verify the combined request on the final files. A passing subset leaves the request pending.

### Cancellation and recovery

For a changed request, preview the [amendment](cli.md#amend-a-request). Pause workers under Revise and Recheck. Keep independent copies running. Collect only after required plan approval. Never collect a retired assignment.

- Historical task status (`active`, `ready`) never authorizes automatic resumption after a reset or interruption. Run `python3 .chimera/chimera.py status` and inspect actual working-tree files and worktrees first.
- When cancelling a subagent or run, confirm the underlying command or background process actually stopped. Late results from a cancelled worker cannot restore cancelled authority.
- Preserve dirty, disputed, or unverified worktrees until Lead inspects them.

### Resource boundaries and portability

- Name workers `Engineer TASK-007` or `Verifier TASK-007`. Use a focus such as `Verifier Combined` for a joint review. If the host assigns names, use these labels in briefs and reports.
- Isolate shared runtime resources across parallel agents: assign each Engineer and Verifier an ephemeral server port, a separate build/temp directory outside the repo, and a private browser profile.
- Use the active host's native subagent and worktree isolation tools (for example Antigravity `invoke_subagent`, Claude Code `Agent`, Codex `spawn_agent`, or T3 `delegate_task` with `isolation: "worktree"`). If the host has no subagent tool, execute the same waves sequentially without failing.
- Give Engineers and Verifiers separate identities; a Verifier never certifies work done in its own builder context.
- Never auto-pick sides on a merge conflict; resolve manually and re-verify.

### Completion

Account for every assignment. Check each Engineer’s scope and the combined result. Retire only clean, verified worktrees.

## compete

**Compete** — Generate independent solutions and compare them consistently when uncertainty justifies multiple approaches.

- Define the question, constraints, artifact requirements, and a small set of evaluation criteria in advance.
- Give candidates equivalent briefs and relevant source material. Isolate their generation to preserve useful independence.
- Select distinct approaches or model families when available and appropriate; do not claim independence that the setup does not provide.
- Judge artifacts and demonstrated behavior, using blinded evaluation where practical. Avoid rewarding confidence or verbosity.
- Choose the strongest coherent approach. Incorporate compatible ideas deliberately and verify the synthesized result separately.
- Investigate disagreement as possible ambiguity or untested assumptions. Treat convergence as supporting evidence with shared-bias limits.
- Report failed candidates, unavailable models, and substitutions. Bound cost before repeated rounds.

### Completion

The selected approach wins under declared criteria, and the final artifact passes verification beyond the comparison itself.

## autonomous

**Autonomous** — Run unattended or long-duration work with explicit authority, checkpoints, stop conditions, and recoverable state.

- Establish goal, acceptance, available tools, authorized actions, resource limits, stop conditions, and escalation paths.
- Demonstrate a reliable verification loop before scaling unattended execution.
- Address high-impact uncertainties early. Run bounded cycles: hypothesis, smallest change, check, retain or revert.
- Persist artifacts, meaningful decisions, current state, and next steps at useful checkpoints. Preserve one concise canonical decision trail with evidence references.
- Resume from actual system state and current context. Detect stalled work through artifacts and activity, then change strategy rather than repeating blindly.
- Keep irreversible or outside-authority choices pending the appropriate authorization; continue independent safe work where possible.
- Protect acceptance criteria and tool permissions from convenient self-modification. Local checks require external protections when bypass resistance matters.
- Audit significant decisions against actual execution. Avoid logging every trivial action.

### Completion

Work terminates or hands over predictably with verified progress, recoverable artifacts, and explicit unresolved obligations.

## Completion

Account for every assignment, verify resulting artifacts, resolve overlaps, and report uncovered scope. A missing worker result cannot count as a successful check.
