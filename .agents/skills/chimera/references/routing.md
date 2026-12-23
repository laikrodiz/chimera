# Routing reference

## Start, route, and reorient

Start with [intent and scope](../SKILL.md). Choose the [project kind](kinds.md) and rigor. Apply all relevant obligations. Use the branch guides for detail. Use the shift table when scope changes.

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

Use `lightweight` direct `finish` only for covered small edits. For recorded work follow [plan/decompose](plan.md#decompose). Use `product` for multiple outcomes, `feature` for new behavior, `bug` for repairs, `rule` for a business decision, or `document`, `process`, `research` as applicable.

Combine risks even in ordinary files. Check authorization and trust boundaries (`security`), private data, secrets, dependencies, migrations, incidents, performance, releases and critical rules. Use `--also` only for request-wide routes. For task-specific rules match declared `chimera_actions`, `chimera_resources`, links and paths. Keep all applicable risks. Drafts start at `standard`. Security, migration and incident require `rigorous` mode. Follow the specific risk guides. Test privacy exclusions with synthetic markers on every output channel including logs and diagnostics.

Can repetition, delay, reordering, concurrency or interruption break a required behavior? If so, read [design/state](design.md#state). Add `proves: [sequence]` to each affected task's automated check. Exercise adverse events and verify actual effects. A pure calculation or formatting change needs no state machinery.

Map all required evidence to acceptance `lines`, `expect` and `proves`. Add sensitivity checks for critical rules.

| Route | Required evidence |
| --- | --- |
| bug | reproduction, cause, regression |
| performance | baseline, comparison |
| rule or security | allowed, denied |
| privacy | exclusion |
| secrets | exposure |
| dependency | dependency-review |
| migration | preservation, recovery |
| incident | containment, recovery, prevention |
| process | normal, exception, pilot |
| research | sources, method, findings |
| release | readiness, authorization |
| refactor | equivalence |

### When the work shifts mid-task

Open the relevant sections and run `impact --changed`. If new obligations change a locked contract, stop and [amend the request](cli.md#amend-a-request) before proceeding.

| Mid-task shift | Open |
|---|---|
| Request or requirements turn vague, conflicting, or ambiguous | `product/intent` |
| Fix failed on repeated attempts or outgrew one module | `diagnose/root-cause` *(open task if direct)* |
| Repeated, concurrent, delayed or interrupted operations can break a rule | [design/state](design.md#state) · add `sequence` proof |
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
