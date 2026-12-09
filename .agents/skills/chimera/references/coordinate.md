# Coordinate

## Principles
- Keep accountability with a named coordinator and one owner per deliverable.
- Resolve blocking dependencies before parallelizing independent work.
- Use the smallest sufficient worker set and match capability to uncertainty.
- Exchange self-contained briefs, compact findings, and artifact references.
- Isolate concurrent mutation. Natural-language cooperation is insufficient for shared-state safety.

## Route
| Section | Situation |
|---|---|
| [delegate](#delegate) | Assign investigation, implementation, or review across workers. |
| [compete](#compete) | Compare independent approaches or obtain independent judgment. |
| [autonomous](#autonomous) | Work continues unattended, across sessions, or through many iterations. |

## delegate

**Delegate** — Auto-parallelize `standard` and `rigorous` work whenever conditions justify it (no user opt-in required), using disjoint write zones, contract-first pre-allocation, and deterministic scope checks. Dispatch each role only when it has a distinct result to produce.

### Roles and disjoint write zones

| Role | Writable zone | Auto-trigger condition | Model profile |
|---|---|---|---|
| **Coordinator** (main agent) | `tasks/**`, `chimera.yml`, integration merges | Always active | Primary model and effort |
| **Scout** | None (read-only) | Existing repo, unfamiliar tooling, or real design uncertainty (1–3 in parallel) | One tier lower (same provider, medium effort) |
| **Maintainer** | `knowledge/**` and `PROJECT.md` only | **Before `start`** (authoring governing records) and **during the task, before `finish`** (reconciling `ARCH`/`OPS` for changed paths) | One tier lower (same provider, medium effort) |
| **Engineer** | Declared `owns:` paths in an isolated Git worktree (or disjoint folder outside Git) | **2+ disjoint tasks** from `ready --all` run in parallel (1 coupled task = 1 Engineer) | Same model and effort as Coordinator |
| **Verifier** | None in repo (temporary test outputs outside repo or under `.chimera/local/` only) | Independent proof or real-world runtime/browser trials on `standard`/`rigorous` work | One tier lower (same provider, medium effort; fresh context) |

### Child model profile

- **Engineers** always use the **Coordinator's exact model and reasoning effort** unless the user asks for a different model.
- **Scout, Maintainer, and Verifier** must **explicitly** select the current-generation model **one capability tier below the Coordinator from the same model provider**, at **medium reasoning effort**, using the host's model and effort controls (do not leave model unset if the host defaults to inheriting the Coordinator's full model):
  - Keep the Coordinator's provider connection; a gateway is not a model family.
  - Check the host's active model catalog and known tier relationships (for example: OpenAI/Codex Astra → Sol → Terra; Anthropic Opus → Sonnet → Haiku; Google/Antigravity flagship/Pro → Flash → Flash Lite).
  - Never infer capability rank from list order, price, or similar names. Reuse the resolved support model until the Coordinator or available catalog changes.
- **Fallback:** If that exact one-tier-lower profile is unavailable or uncertain, explicitly select the Coordinator's exact model at medium reasoning effort. If that model lacks medium effort, keep the Coordinator's effort.
- **Overrides and safety:** Honor explicit user overrides for the fields specified. If the host cannot select or reliably inherit the resulting profile, report the blocker — never silently switch providers. A launch request is not proof of the executed model.

### Pipelined wave protocol (avoid idle waiting and baseline conflicts)

1. **Discover and settle contracts (Wave 0):** When uncertainty exists, launch 1–3 **Scouts** in parallel by area while the Coordinator frames interfaces. Pre-allocate sequential IDs with `python3 tools/chimera.py new ...` (`TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`) and set `owns:` on every parallelizable task.
2. **Author governing records BEFORE `start`:** Have **Maintainer** complete governing records (`FEAT`, `RULE`, `DEC`, `POL`, and acceptance `source` records) **before** running `start TASK-ID`, and keep them frozen during the task (later changes require `start --restart` or a new task).
3. **Schedule with `ready --all`:** Run `python3 tools/chimera.py ready --all` to find ready tasks with non-overlapping `owns:` patterns. Never force artificial splits on one coupled file.
4. **Build in parallel (Wave 1):** Run `start TASK-ID` on each task in the wave. Generate compact briefs with `python3 tools/chimera.py brief TASK-ID --role engineer`. When in Git, either commit records first or rely on the self-contained brief (uncommitted records do not appear on disk inside fresh Git worktrees). Launch parallel **Engineers** (one isolated Git worktree per Engineer in Git; strictly disjoint `owns:` directories outside Git).
5. **Pipeline integration, reconciliation, and verification (Wave 2):** As soon as an Engineer commits locally in its worktree, Coordinator runs `python3 tools/chimera.py integrate <worktree-or-branch> --task TASK-ID`. Chimera checks every changed file against `owns:` from the Coordinator's repo and refuses out-of-scope edits before merging. Launch **Maintainer** to reconcile affected `ARCH`/`OPS` records for changed paths **before `finish`** (update the record or list it under `reconciled:` in the task — never leave drift reconciliation until after `finish`), and launch an independent **Verifier** (`brief TASK-ID --role verifier`) on the integrated snapshot while remaining Engineers continue. Record manual Verifier trials via `python3 tools/chimera.py observe TASK-ID AC-ID pass|fail "<observed>" --by verifier`.
6. **Finish:** Run `python3 tools/chimera.py finish TASK-ID` once integration, `ARCH`/`OPS` reconciliation, and Verifier trials are complete.

### Cancellation and interrupted-work recovery

- Historical task status (`active`, `ready`) never authorizes automatic resumption after a reset or interruption. Inspect actual working-tree files, worktrees, and `status TASK-ID` first.
- When cancelling a subagent or run, confirm the underlying command or background process actually stopped. Late results from a cancelled worker cannot restore cancelled authority.
- Preserve dirty, disputed, or unverified worktrees until the Coordinator inspects them.

### Resource boundaries, naming, and portability

- **Subagent naming:** Every subagent title or display name MUST start with its exact role (`Scout`, `Engineer`, `Maintainer`, or `Verifier`) followed by a short focus or task ID (for example `Scout Audio`, `Scout Tests`, `Engineer TASK-001`, `Maintainer Docs`, `Verifier TASK-001`, `Verifier Combined`). Never drop the role prefix (never bare `Engine`, `UI`, or `Worker`).
- Isolate shared runtime resources across parallel agents: assign each Engineer and Verifier an ephemeral server port, a separate build/temp directory outside the repo, and a private browser profile.
- Use the active host's native subagent and worktree isolation tools (for example Antigravity `invoke_subagent`, Claude Code `Agent`, Codex `spawn_agent`, or T3 `delegate_task` with `isolation: "worktree"`). If the host has no subagent tool, execute the same waves sequentially without failing.
- Give Engineers and Verifiers separate identities; a Verifier never certifies work done in its own builder context.
- Never auto-pick sides on a merge conflict; resolve manually and re-verify.

### Output

Use `python3 tools/chimera.py brief TASK-ID --role scout|engineer|maintainer|verifier` to generate self-contained briefs containing subagent name, goal, role, model profile, writable scope, resource boundary, must-follow records, acceptance criteria, out of scope, and report format.

### Completion

All assignments are accounted for, `integrate` or `check-scope` verified every Engineer's boundaries, results integrate coherently, and the Coordinator can substantiate the final outcome.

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
