# Security, risk and compliance

## Principles
Minimize privilege. Record material risks, controls, owners and review dates.

## Route
| Section | Situation |
|---|---|
| [threat-model](#threat-model) | New feature, integration, agent capability or trust boundary; any rigorous task |
| [privacy](#privacy) | Personal, customer, employee or confidential data is collected, stored, shared or deleted |
| [secrets](#secrets) | Credentials, keys, tokens or signing material are created, used or rotated |
| [supply-chain](#supply-chain) | Adding or upgrading a dependency, supplier, model or external service |
| [risk](#risk) | Regulatory, contractual, financial or reputational exposure |

## threat-model
Trace assets, actors, boundaries, storage and external calls. Consider spoofing, tampering, disclosure, denial, escalation and agent abuse. Rank likelihood and harm. Remove hazards by design. Separate builder and approver. Validate inputs. Map controls to acceptance. Test allowed and denied behavior. Record accepted residual risk with review_by.

## privacy
Classify data, justify purpose, recipients, suppliers, regions and retention including backups. Name an owner for each transfer. Minimize collection. Enforce retention and deletion on schedule. Audit restricted access. Support applicable access, correction, export and deletion rights. Keep private data out of prompts and evidence. Test deletion, redaction and denial with synthetic markers on every output including logs.

## secrets
Keep secrets out of files, prompts, checks, logs and evidence. Use managed short-lived credentials per purpose. Isolate keys from candidate code. Track owner, exposure and rotation. Register secret scans under always. Revoke leaks first, then clean up.

## supply-chain
Require need, owner, maintenance and license fit. Pin versions in a lockfile. Track that lockfile in environment.files. Register vulnerability and license checks under always. Block critical findings. Assign others owners and dates. Review upgrades and supplier data, failure and exit terms.

## risk
Link applicable obligations. Evaluate cause, likelihood and harm. Avoid, reduce or transfer risk. Only the owner accepts it with a review date. Automate controls and retain required human evidence.

## Completion
Require controls in the gate. Document owners and review dates for accepted risks.
