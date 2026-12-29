# Routing
Select engineering methods by the problem or by name. For planned changes start with the plan. It includes submission syntax. Open other sections only for a specific need. Read each complete section with its Principles, subheadings and required links. Use [kinds](kinds.md) for setup, [steering principles](principles.md) for redirection, [records](records.md) for schemas and [maintenance](setup.md#maintenance) for upgrades.

## Start, route, and reorient
### Common routes
Only covered small edits are lightweight. Resume with `status TASK-ID --handoff` and the full request. For [plan/decompose](plan.md#decompose) choose product for multiple outcomes, feature for new behavior, [bug](cli.md#software-regression-checks) for every recorded repair, rule for decisions, document, process or research by output.

Combine all applicable routes with `--also ROUTE`, even in ordinary files. Include permissions, private data, secrets, dependencies, migrations, critical rules, incidents, performance and release. Match paths, links, chimera_actions and chimera_resources per task. Default standard. Security, migration and incident require rigorous. Check [threats](security.md#threat-model) on new boundaries or rigorous work. Test exclusions with synthetic markers across every output channel including logs.

If order, delays, retries, concurrency or interruption threaten a rule, read [design/state](design.md#state). Require automated `proves: [sequence]` per affected task. Test actual effects. Pure calculations need no state machinery. Use proves on the matching acceptance criterion. Request-wide proof can span tasks. Each task carries its own risks.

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
Stop. Run `impact --changed --situation "…"`. [Amend](amend.md#amend-a-request) before changing contracts. Keep required proof.

- Ambiguity → product/intent. Repeated failure or repair beyond one module → diagnose/root-cause and a recorded task. Event order → design/state.
- Data → security/privacy. Credentials → security/secrets. Supplier, API or dependency → security/supply-chain. Compliance → security/risk.
- Cleanup → build/refactor. Repetition → [build/automate](build.md#automate). Repeated corrections → [improve/enforce](improve.md#enforce). Estimates → product/prioritize.
- Alternatives → coordinate/compete. Unattended → coordinate/autonomous.
- Commit, branch or pull request → deliver/integrate. Rollout → operate/readiness. Value → operate/outcomes.
- Workflow issues → improve/evaluate or improve/skills on request.
