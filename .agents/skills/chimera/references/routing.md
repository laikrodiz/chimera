# Routing reference

## Start, route, and reorient

1. Read `PROJECT.md` (plus `context TASK-ID` for a task; read **Must follow** and **Contracts** in full) and inspect relevant files.
2. Confirm intent is clear (see **Intent before edits** / `product/intent`) before creating tasks or editing.
3. Pick deliverable kind (`software`, `document`, `process`, `research`, `other`; load [kinds](kinds.md) if non-software) and rigor (`lightweight`, `standard`, `rigorous`).
4. Load **only** the branch playbook and `## <leaf>` needed right now (avoid bulk-reading unrelated playbooks); reorient on shifts via `python3 .chimera/chimera.py impact --changed --situation "<shift>"`:

| Branch | Load when |
|---|---|
| [Knowledge](knowledge.md) | Entering/resuming, impact, decisions, reconciling records |
| [Product](product.md) | Intent alignment, business purpose, scope, UX, priorities |
| [Design](design.md) | Rules, processes, contracts, state, exploration |
| [Security](security.md) | Threats, privacy, secrets, supply chain, risk |
| [Plan](plan.md) | Splitting work, dependencies, acceptance |
| [Build](build.md) | Implementing, producing, refactoring, migrating, automating |
| [Verify](verify.md) | Tests, runtime trials, reviews, formal checks |
| [Diagnose](diagnose.md) | Root causes, bottlenecks, measurements |
| [Coordinate](coordinate.md) | Multi-agent waves, model tiering, competition, autonomous runs |
| [Deliver](deliver.md) | Commits/PRs, releases, rollouts, handover |
| [Operate](operate.md) | Readiness & signals, incidents, postmortems, outcomes |
| [Improve](improve.md) | Structural prevention, evals, skill updates |

### Common routes

- **Tiny covered fix:** `build/implement → verify/tests` (`lightweight`, direct `finish`)
- **Greenfield product:** `product/intent → product/business → product/features → product/experience → design/explore → design/contracts → plan/decompose → plan/acceptance → build/implement → verify/tests → verify/runtime → knowledge/maintain` (`standard`)
- **New feature:** `knowledge/retrieve → product/intent (if drafty) → product/features → design/contracts → plan/decompose → plan/acceptance → build/implement → verify/tests → knowledge/maintain` (`standard`)
- **Cross-module / risky bug:** `knowledge/retrieve → diagnose/root-cause → build/implement → verify/tests` (`standard`)
- **Performance / latency / cost:** `knowledge/retrieve → diagnose/measure → build/implement → verify/tests` (`standard`)
- **Rule / decision change:** `knowledge/decisions → design/rules → plan/acceptance → build/implement → verify/tests` (`standard`)
- **Auth / permissions / trust boundary:** `security/threat-model → design/contracts → build/implement → verify/review` (`rigorous`)
- **Data migration / shared state:** `design/state → security/threat-model → build/migrate → verify/runtime → deliver/release` (`rigorous`)
- **Production incident:** `operate/incident → diagnose/root-cause → build/implement → operate/postmortem → improve/enforce` (`rigorous`)
- **Document / process / research:** `knowledge/retrieve → design/processes (if workflow) → plan/acceptance → build/produce → verify/review → deliver/communicate` (`standard`)

### When the work shifts mid-task

Open the relevant sections and run `impact --changed`. If new obligations change a locked contract, stop and [amend the request](cli.md#amend-a-request) before proceeding.

| Mid-task shift | Open |
|---|---|
| Request or requirements turn vague, conflicting, or ambiguous | `product/intent` |
| Fix failed on repeated attempts or outgrew one module | `diagnose/root-cause` *(open task if direct)* |
| Personal or confidential data enters scope | `security/privacy` |
| Keys, tokens, or credentials appear | `security/secrets` |
| Dependency, supplier, API, or lockfile changes | `security/supply-chain` |
| Legal, contractual, or compliance obligation appears | `security/risk` |
| Behavior-preserving cleanup or restructuring | `build/refactor` |
| Predictable manual step keeps repeating | `build/automate` |
| Choosing what to build next, sequencing, or effort range | `product/prioritize` |
| Big design uncertainty or competing approaches | `coordinate/compete` |
| Unattended, overnight, or multi-session run | `coordinate/autonomous` |
| Asked to commit, branch, or open a PR | `deliver/integrate` |
| First rollout, service signals, or measuring business value | `operate/readiness` · `operate/outcomes` |
| Repeated wrong route, prompt or model change, or weak workflow *(on request)* | `improve/evaluate` · `improve/skills` |
