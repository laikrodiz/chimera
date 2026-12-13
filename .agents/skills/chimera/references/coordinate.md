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
| [delegate](#delegate) | Assign investigation, implementation, or review across workers. |
| [compete](#compete) | Compare independent approaches or obtain independent judgment. |
| [autonomous](#autonomous) | Work continues unattended, across sessions, or through many iterations. |

## delegate

**Delegate** — The Lead builds a single task directly. When `ready` finds two or more independent tasks, compare the time that can overlap with the time to start workers, explain interfaces, integrate and retest. Use sequential work for trivial edits or uncertain savings. Use parallel Engineers for substantial independent work when the expected saving is clear. Follow explicit user preferences within the available slots and safety constraints. No separate opt-in is needed. A scheduling choice never changes task boundaries, dependencies, checks or review requirements.

For example, the Lead can make two small copy edits in sequence. Two independent importers with settled interfaces and separate tests can run together. Reassess after each task. Keep the Lead out of active worker files. Give support roles distinct outputs.

For [rolling work](cli.md#rolling-work), use the returned name and folder. If the host sets the display name, put the full role and task ID in the brief and progress reports.

### Roles and write zones

| Role | Writable zone | Auto-trigger condition | Model profile |
|---|---|---|---|
| **Lead** (main agent) | All project files when building solo; task records, `chimera.yml`, integration & landing when coordinating 2+ Engineers | Always active | Primary model and effort |
| **Scout** | None (read-only) | Map unfamiliar files, interfaces, and evidence (1–3 in parallel; reuse for follow-ups; Lead owns root-cause diagnosis and design judgment) | One tier lower (same provider, medium effort) |
| **Maintainer** | `knowledge/**` and `PROJECT.md` only | **Before `start`** (authoring substantial governing records) and **before `finish`** (reconciling `ARCH`/`OPS` for changed paths; reuse the same Maintainer) | One tier lower (same provider, medium effort) |
| **Engineer** | Declared `owns:` paths in an isolated copy or Git worktree | Substantial disjoint work with settled interfaces and a clear time saving | Same model and effort as Lead |
| **Verifier** | None in repo (temporary test outputs outside repo or under `.chimera/local/` only) | Independent proof or real-world runtime/browser trials on `standard`/`rigorous` work (always fresh context; Lead never records `observe --by verifier` for code Lead wrote) | Task-matched (fresh context): 1–2 tiers below Lead (medium effort) for scripted test runs & walkthrough trials; Lead's tier (high effort) for `rigorous`, architecture, design, or security review |

### Child model profile

- **Engineers** always use **Lead's exact model and reasoning effort** unless the user asks for a different model.
- **Scout and Maintainer** must **explicitly** select the current-generation model **one capability tier below Lead from the same model provider**, at **medium reasoning effort**, using the host's model and effort controls (do not leave model unset if the host defaults to inheriting Lead's full model):
  - Keep Lead's provider connection; a gateway is not a model family.
  - Check the host's active model catalog and known tier relationships (for example: OpenAI/Codex Astra → Sol → Terra; Anthropic Opus → Sonnet → Haiku; Google/Antigravity flagship/Pro → Flash → Flash Lite).
  - Never infer capability rank from list order, price, or similar names. Reuse the resolved support model until Lead or the available catalog changes.
- **Verifier** stays one role whose model tier is chosen for the verification task at spawn time:
  - **Scripted tests and routine trials** (running existing checks, CLI/UI walkthroughs, `observe`): explicitly select **1–2 capability tiers below Lead** (same provider, medium effort) to save cost.
  - **Adversarial, architectural, security, or `rigorous` review** (`mode: rigorous`, `verify/review`, `security/*`, `design/*`, or complex correctness challenges): select **Lead's tier (flagship)** at high effort in a fresh context so it can challenge Lead effectively. Use a different model family/provider only when the user explicitly names or approves one—never silently switch providers.
  - **Reuse guard:** Always start a fresh Verifier for independent certification. If a Verifier session is ever reused for a quick follow-up check, verify its model tier matches the task—never reuse a lower-tier Verifier for work that requires flagship review.
- **Fallback:** If a target lower-tier profile is unavailable or uncertain, explicitly select Lead's exact model at medium reasoning effort. If that model lacks medium effort, keep Lead's effort.
- **Overrides and safety:** Honor explicit user overrides. If the host cannot select or reliably inherit the resulting profile, report the blocker — never silently switch providers. A launch request is not proof of the executed model.

### Pipelined wave protocol (fast, safe, and non-blocking)

1. **Discover and settle contracts (Wave 0):** When uncertainty exists, launch 1–3 **Scouts** in parallel (`brief --role scout --question "..."` works before tasks exist) while Lead frames interfaces. Pre-allocate sequential IDs with `python3 .chimera/chimera.py new task "Title" --owns ... --depends-on ...` (`TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`).
2. **Author governing records BEFORE `start`:** Settle governing records (`FEAT`, `RULE`, `DEC`, `POL`, and acceptance `source` records) **before** running `start` (Lead handles small edits directly; Maintainer handles substantial shared docs), and keep them frozen during the task (later changes require `start --restart` or a new task).
3. **Schedule this request's wave:** Run `python3 .chimera/chimera.py ready TASK-001 TASK-002 [--slots N]`. If only one task is ready, Lead builds it directly. If several are ready and coordination would cost more than it saves, start and finish one at a time. Disjoint `owns:` is necessary, not sufficient for parallelism: before launching parallel **Engineers**, freeze any shared interfaces, schemas, or runtime invariants in governing contracts (`ARCH`/`DEC`/`RULE`) or task bodies—or serialize the tasks with `depends_on:` if the interface is still fluid.
4. **Start wave and build (Wave 1):** Run wave `python3 .chimera/chimera.py start TASK-001 TASK-002` (freezes `owns:` and pre-matches path-scoped rules automatically). Generate compact briefs with `python3 .chimera/chimera.py brief TASK-ID --role engineer`. When in Git, either commit records first or rely on the self-contained brief. While Engineers work, Lead reads ahead on Wave 2 contracts and never polls.
5. **Safe run-owned integration within a wave:** As each Engineer commits locally in its worktree, Lead runs `python3 .chimera/chimera.py integrate <worktree-or-branch> --task TASK-ID` (every integrated task must already be started via `start`). For 2+ open tasks in Git, Chimera merges into a run-owned integration worktree (`.chimera/local/worktrees/<run>` on branch `chimera/integrate-<run>`) with `--no-overwrite-ignore` and hidden index-flag checks — keeping the main checkout untouched while the wave's Engineers finish.
6. **Land, reconcile, verify, and wave-finish:** When the wave's tasks are integrated, run `python3 .chimera/chimera.py land` to apply the staged run cleanly to the main working tree (preserving unrelated local edits, auto-retiring clean merged worktrees, and preserving any dirty ones; use `land --abort` if main moved and you want to discard the staged run and re-integrate). Reconcile affected `ARCH`/`OPS` and path-scoped rule records, then launch a fresh independent **Verifier** on the landed working tree (`brief TASK-ID --role verifier` prints the exact `Tested revision:` hash for `observe --revision <rev> --by verifier`), and run wave `python3 .chimera/chimera.py finish TASK-001 TASK-002` (runs shared `always:` checks once on one snapshot and marks Wave 1 `accepted`). Once Wave 1 is `accepted`, `ready` unlocks Wave 2 (`start TASK-003 ...`); if Wave 2 will use Git worktrees (which branch from `HEAD`), commit Wave 1 first (or land with `land --commit`) so Wave 2 worktrees see Wave 1's files. Run `python3 .chimera/chimera.py status` at any time for the full run board.

### Cancellation, reuse, and interrupted-work recovery

- Reuse an existing Scout for follow-up questions and the pre-start Maintainer for reconciliation; always start a **fresh** Verifier for independent certification, and if a Verifier session is ever reused for a quick follow-up check, confirm its model tier meets the task's requirement (never reuse a lower-tier Verifier for flagship review).
- Historical task status (`active`, `ready`) never authorizes automatic resumption after a reset or interruption. Run `python3 .chimera/chimera.py status` and inspect actual working-tree files and worktrees first.
- When cancelling a subagent or run, confirm the underlying command or background process actually stopped. Late results from a cancelled worker cannot restore cancelled authority.
- Preserve dirty, disputed, or unverified worktrees until Lead inspects them.

### Resource boundaries, naming, and portability

- **Subagent naming:** Every subagent title or display name MUST start with its exact role (`Scout`, `Engineer`, `Maintainer`, or `Verifier`) followed by a short focus or task ID (for example `Scout Audio`, `Scout Tests`, `Engineer TASK-001`, `Maintainer Docs`, `Verifier TASK-001`, `Verifier Combined`). For Engineers always use the full task ID after the role, including any leading zeros. Never drop the role prefix (never bare `Engine`, `UI`, or `Worker`).
- Isolate shared runtime resources across parallel agents: assign each Engineer and Verifier an ephemeral server port, a separate build/temp directory outside the repo, and a private browser profile.
- Use the active host's native subagent and worktree isolation tools (for example Antigravity `invoke_subagent`, Claude Code `Agent`, Codex `spawn_agent`, or T3 `delegate_task` with `isolation: "worktree"`). If the host has no subagent tool, execute the same waves sequentially without failing.
- Give Engineers and Verifiers separate identities; a Verifier never certifies work done in its own builder context.
- Never auto-pick sides on a merge conflict; resolve manually and re-verify.

### Output

Use `python3 .chimera/chimera.py brief [TASK-ID] --role scout|engineer|maintainer|verifier [--question "..."]` to generate self-contained briefs containing subagent name, goal, role, model profile, writable scope, tested revision (for Verifier), resource boundary, must-follow records, acceptance criteria, out of scope, and report format.

### Completion

All assignments are accounted for, `integrate` / `land` verified every Engineer's boundaries and retired clean worktrees, results integrate coherently, and Lead can substantiate the final outcome.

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
