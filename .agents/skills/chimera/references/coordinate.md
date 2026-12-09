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

**Delegate** — Run multi-agent pipelined waves by default on `standard` and `rigorous` work using disjoint write zones, contract-first pre-allocation, and deterministic scope checks.

### Roles and disjoint write zones

| Role | Writable zone | Model profile |
|---|---|---|
| **Coordinator** (main agent) | `tasks/**`, `chimera.yml`, integration merges | Primary model and effort |
| **Scout** | None (read-only) | One capability tier below Coordinator (same provider, medium effort) |
| **Engineer** | Declared `owns:` paths in an isolated Git worktree (or disjoint folder outside Git) | Same model and effort as Coordinator |
| **Maintainer** | `knowledge/**` and `PROJECT.md` only | One capability tier below Coordinator (same provider, medium effort) |
| **Verifier** | None in repo (temporary test outputs outside repo or under `.chimera/local/` only) | One capability tier below Coordinator (same provider, medium effort; fresh independent context) |

### Child model profile

- **Engineers** always use the **Coordinator's exact model and reasoning effort** unless the user asks for a different model.
- **Scout, Maintainer, and Verifier** must **explicitly** select the current-generation model **one capability tier below the Coordinator from the same model provider**, at **medium reasoning effort**, using the host's model and effort controls (do not leave model unset if the host defaults to inheriting the Coordinator's full model):
  - Keep the Coordinator's provider connection; a gateway is not a model family.
  - Check the host's active model catalog and known tier relationships (for example: OpenAI/Codex Astra → Sol → Terra; Anthropic Opus → Sonnet → Haiku; Google/Antigravity flagship/Pro → Flash → Flash Lite).
  - Never infer capability rank from list order, price, or similar names. Reuse the resolved support model until the Coordinator or available catalog changes.
- **Fallback:** If that exact one-tier-lower profile is unavailable or uncertain, explicitly select the Coordinator's exact model at medium reasoning effort. If that model lacks medium effort, keep the Coordinator's effort.
- **Overrides and safety:** Honor explicit user overrides for the fields specified. If the host cannot select or reliably inherit the resulting profile, report the blocker — never silently switch providers. A launch request is not proof of the executed model.

### Pipelined wave protocol (avoid idle waiting)

1. **Discover in parallel (Wave 0):** Launch 1–3 **Scouts** in parallel by area (architecture, tests/tooling, constraints) while the Coordinator reads `PROJECT.md` and frames module boundaries.
2. **Lock contracts and pre-allocate IDs:** Settle interfaces first. Coordinator runs `python3 tools/chimera.py new ...` up front so sequential IDs (`TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`) never collide across parallel branches. Give every parallelizable task an explicit `owns:` list of paths/globs.
3. **Schedule with `ready --all`:** Run `python3 tools/chimera.py ready --all` to identify tasks that are ready and have non-overlapping `owns:` patterns. Never force artificial splits on a single coupled file (for example, a single-file app uses 1 Engineer alongside parallel Scouts, Maintainer, and Verifier).
4. **Build and document in parallel (Wave 1):** Generate compact briefs with `python3 tools/chimera.py brief TASK-ID --role engineer|maintainer`. Launch parallel **Engineers** (one isolated Git worktree per Engineer in Git; strictly disjoint `owns:` directories outside Git) **at the same time as Maintainer** writing `knowledge/**` records.
5. **Pipeline integration and verification (Wave 2):** As soon as an Engineer finishes and commits locally in its worktree, Coordinator runs `python3 tools/chimera.py integrate <worktree-or-branch> --task TASK-ID`. Chimera checks every changed file against `owns:` from the Coordinator's repo and refuses out-of-scope edits before merging. Launch an independent **Verifier** (`brief TASK-ID --role verifier`) on the integrated snapshot while other Engineers finish independent tasks.
6. **Reconcile and finish:** After all tasks integrate, let Maintainer apply any small documentation delta, run Verifier on the combined result when tasks interact, and run `python3 tools/chimera.py finish TASK-ID`.

### Resource boundaries, naming, and portability

- **Subagent naming:** Every subagent title or display name MUST start with its exact role (`Scout`, `Engineer`, `Maintainer`, or `Verifier`) followed by a short focus or task ID (for example `Scout Audio`, `Scout Tests`, `Engineer TASK-001`, `Maintainer Docs`, `Verifier TASK-001`, `Verifier Combined`). Never drop the role prefix (never bare `Engine`, `UI`, or `Worker`).
- Isolate shared runtime resources across parallel agents: assign each Engineer and Verifier an ephemeral server port, a separate build/temp directory outside the repo, and a private browser profile.
- Use the active host's native subagent and worktree isolation tools (for example Antigravity `invoke_subagent`, Claude Code `Agent`, Codex `spawn_agent`, or T3 `delegate_task` with `isolation: "worktree"`). If the host has no subagent tool, execute the same waves sequentially without failing.
- Give Engineers and Verifiers separate identities; a Verifier never certifies work done in its own builder context.
- Never auto-pick sides on a merge conflict; resolve manually and re-verify.

### Output

Use `python3 tools/chimera.py brief TASK-ID --role scout|engineer|maintainer|verifier` to generate self-contained briefs containing goal, role, model profile, writable scope, resource boundary, must-follow records, acceptance criteria, out of scope, and report format.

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
