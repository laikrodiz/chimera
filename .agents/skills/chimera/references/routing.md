# Routing
Load matching sections only. Choose [kind](kinds.md). See [principles](principles.md), [records](records.md), [maintenance](cli.md#maintenance).

## Start, route, and reorient
[Knowledge](knowledge.md) · [Product](product.md) · [Design](design.md) · [Security](security.md) · [Plan](plan.md) · [Build](build.md) · [Verify](verify.md) · [Diagnose](diagnose.md) · [Coordinate](coordinate.md) · [Deliver](deliver.md) · [Operate](operate.md) · [Improve](improve.md)

### Common routes
For verified builds see [delivery](deliver.md#release). Covered small edits alone are lightweight. For [plan/decompose](plan.md#decompose) choose product for multiple outcomes, feature for new behavior, bug for every recorded repair, rule for decisions, document, process or research by output.

Combine all risks. Consider permissions, private data, secrets, dependencies, migrations, critical rules, incidents, performance and release even in ordinary files. Match paths, links, chimera_actions and chimera_resources per task. Default standard. Security, migration and incident require rigorous. Check [threats](security.md#threat-model) on new boundaries or rigorous work. Test exclusions with synthetic markers across every output channel including logs.

Could event order, delay, repetition, concurrency or interruption break a rule? Read [design/state](design.md#state). Require automated `proves: [sequence]` per affected task. Test actual effects. Pure calculations need no state machinery. Map evidence to criteria.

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
Stop. Run `impact --changed --situation "…"`. [Amend](cli.md#amend-a-request) before changing contracts. Keep required proof.

- Ambiguity → product/intent. Repeated failure or repair beyond one module → diagnose/root-cause and a recorded task. Event order → design/state.
- Data → security/privacy. Credentials → security/secrets. Supplier, API or dependency → security/supply-chain. Compliance → security/risk.
- Cleanup → build/refactor. Repetition → [build/automate](build.md#automate). Repeated corrections → [improve/enforce](improve.md#enforce). Estimates → product/prioritize.
- Alternatives → coordinate/compete. Unattended → coordinate/autonomous.
- Commit, branch or pull request → deliver/integrate. Rollout → operate/readiness. Value → operate/outcomes.
- Workflow issues → improve/evaluate or improve/skills on request.
