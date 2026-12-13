# Security, risk and compliance

## Principles
- Know what you protect, from whom, and what failure costs. Apply effort in proportion.
- Validate at every trust boundary; give each actor (person, service, agent) the least privilege that works.
- Keep secrets out of code, records, prompts, logs and evidence.
- Treat dependencies, suppliers and models as part of your system, with owners and update paths.
- Record accepted risk explicitly, with its owner and a review date.

## Route
| Section | Situation |
|---|---|
| [threat-model](#threat-model) | New feature, integration, agent capability or trust boundary; any rigorous task |
| [privacy](#privacy) | Personal, customer, employee or confidential data is collected, stored, shared or deleted |
| [secrets](#secrets) | Credentials, keys, tokens or signing material are created, used or rotated |
| [supply-chain](#supply-chain) | Adding or upgrading a dependency, supplier, model or external service |
| [risk](#risk) | Regulatory, contractual, financial or reputational exposure |

## threat-model

**Threat model** — Find realistic threats to a change and decide controls before building.

- Draw the flow: actors, data, trust boundaries, entry points, stored state, external calls. Include agents and their tools.
- For each boundary ask: who could spoof, tamper, deny, leak, escalate or abuse automation here?
- Rank threats by impact and likelihood. Prefer controls that remove the possibility (design) over detection over procedure.
- Give agents and services least privilege; separate the identity that builds from the identity that approves or deploys.
- Turn each control into a checkable criterion where possible (input validation test, permission test, scanner rule).
- Record residual risk the owner accepts, with a `review_by` date.

### Output

```
Boundary: <where> · Asset: <what> · Threat: <how> · Impact: <H/M/L>
Control: <design/check/procedure> · Criterion: <AC-ID or none> · Residual: <accepted by, review_by>
```

### Completion

Every material threat has a control or an accepted, dated risk; controls appear in acceptance criteria.

## privacy

**Privacy and data classification** — Handle personal and confidential data with purpose, minimization, access control and deletion.

- Classify data: public, internal, confidential, personal, sensitive personal. Record the class on the component or process.
- State the purpose for each personal field. Collect less; keep it for a defined period; delete or anonymize on schedule.
- Restrict access by role. Log access to sensitive data. Keep it out of prompts, test fixtures, evidence and logs; use synthetic data.
- Check where data travels: suppliers, models, regions, backups. Each needs a legal basis and an owner.
- Support people's rights where they apply: access, correction, deletion, export.
- Add criteria for storage, deletion, access denial and redaction. Test exclusions across all output channels, including logs.

### Completion

Each personal data flow has a purpose, class, retention, access rule and a check that it holds.

## secrets

**Secrets** — Create, store, use and rotate credentials without exposing them.

- Never write secrets into code, records, tasks, prompts, fixtures or evidence. Use the platform's secret store.
- Scope each secret to one purpose and the least privilege; prefer short-lived tokens and workload identity.
- Keep secrets away from candidate code under verification. Checks run without secrets unless `chimera.yml` lists one explicitly.
- Add a secret scanner to the always-run checks. A leaked secret is revoked first, then cleaned from history.
- Record owner, rotation period and blast radius for every long-lived credential.

### Completion

No secret is in the repository or evidence; each credential has an owner, scope and rotation.

## supply-chain

**Supply chain and licensing** — Admit and maintain dependencies, suppliers and models deliberately.

- Before adding a dependency, ask: is it needed, maintained, widely used, and is its license compatible?
- Pin versions with a lockfile; list the lockfile under `environment.files` so a change invalidates verification.
- Run vulnerability and license checks as always-run checks. A known critical vulnerability blocks; others get an owner and date.
- For suppliers, models and APIs: record the contract, data shared, failure behavior, and an exit plan.
- Update on a schedule; review release notes for behavior changes, not only security fixes.

### Completion

Every new dependency or supplier has a reason, an owner, a pinned version and automated vulnerability and license checks.

## risk

**Risk and compliance** — Identify regulatory, contractual, financial and reputational risk and decide who accepts it.

- Name the obligations that apply: regulation, contracts, industry rules, internal policy. Link the authoritative source as a policy record.
- Describe each risk as cause → event → consequence, with likelihood and impact.
- Decide: avoid, reduce, transfer or accept. Only the owning authority accepts a risk; record it as a decision with `review_by`.
- Turn compliance requirements into rules with checks where possible; keep human attestations for the rest.
- Keep evidence the obligation needs (records, approvals, retention), not every log.

### Completion

Applicable obligations are policy records; each material risk has an owner, a treatment and a review date.

## Completion

Material threats have a control, an owner or an explicitly accepted risk with a review date. Security-relevant checks run in the gate.
