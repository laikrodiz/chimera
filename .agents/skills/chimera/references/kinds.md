# Kinds of project

The lifecycle is the same for any deliverable: agree what done means, produce it, check it, have the right person accept it, deliver it, see whether it worked. Only the words and the checks change. Read this when the project is not software, or mixes several kinds.

## Translation

| Lifecycle word | Software | Document, course, media | Process, operations, organization | Research, analysis, data | Event, campaign, purchase, physical |
|---|---|---|---|---|---|
| Deliverable | code, service | guide, policy, course, script | procedure, workflow, role change | report, data set, recommendation | plan, brief, order, prototype |
| Build | build/implement | build/produce | build/produce, design/processes | build/produce | build/produce |
| Objective checks | tests | sections, exact statements, links, length, no placeholders | required parts (owner, steps, exceptions), forms complete | required sections, data columns, sources cited | checklist items exist, budget table complete |
| Judgment | code review | clarity, tone, accuracy | a pilot run with the people who do the work | method soundness, conclusions follow from data | fitness, supplier quality, safety |
| Known-bad sample | mutant, bad fixture | a copy missing the required statement | a procedure with no exception path | a table with a missing source | a plan missing a mandatory item |
| Release | deploy | publish | roll out, train, switch over | hand over, present | launch, order, ship, hold |
| Incident | outage, bug in production | wrong or harmful published text | the process failed on a real case | a decision made on a wrong number | something went wrong on the day |
| Outcome | usage, errors, revenue | fewer questions, completions | cycle time, error rate | the decision it informed | attendance, leads, cost |

## Setting up a project

`python3 .chimera/chimera.py init --kind software|document|process|research|general [--workflow github]` writes a starter `chimera.yml` with useful built-in checks for that kind. Mixed projects pick the main kind and add checks for the rest.

## Rules of thumb

- Keep deliverables as files in the repository where possible. Work that lives in another tool gets an export or dated snapshot committed, so the gate and the reviewer see the exact version accepted.
- Turn every objective requirement into a built-in check (`builtin:` in `chimera.yml`). Keep judgment as a manual criterion with a role and `evidence:` files the judge reads.
- A critical rule judged by people needs a human judge; agent approval is not enough.
- Where the real world is the test (a pilot, a walkthrough, a dry run), record what happened in `evidence/` and let the owner judge it.
- Business results are measured on the objective after delivery, never claimed at acceptance.
