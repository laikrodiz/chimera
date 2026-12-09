# Improve

## Principles
- Learn from actual artifacts and execution records; distinguish durable patterns from isolated incidents.
- Prefer structural constraints and deterministic tools over more permanent instructions.
- Improve an existing mechanism before adding another.
- Define the expected benefit and check that it materializes.
- Keep process overhead proportionate to the work it protects.

## Route
| Section | Situation |
|---|---|
| [enforce](#enforce) | A recurring mistake or critical rule depends on voluntary compliance. |
| [evaluate](#evaluate) | Change models, prompts, workflows, or verification methods. |
| [skills](#skills) | Agents select the wrong guidance, repeat reading, or miss necessary context. |

## enforce

**Enforce** — Prevent recurring mistakes or protect important invariants through structural constraints and meaningful checks.

- Identify the repeated failure class from concrete incidents and its earliest preventable cause.
- Prefer architecture that makes the error impossible, then suitable types, static checks, CI, or behavioral tests.
- Use natural-language guidance for judgment that cannot be encoded adequately. Avoid treating human vigilance as a permanent substitute for feasible enforcement.
- Remove misleading examples, unsupported interfaces, and easy incorrect paths that future workers could imitate.
- Make violations produce actionable messages describing the supported alternative.
- Demonstrate that the safeguard catches a representative previous error without blocking valid work.
- Keep enforcement ownership and bypass permissions explicit; a check editable by its subject offers limited protection.
- After verification, remove redundant instructions and obsolete implementation paths. Retain the reason for a consequential safeguard where future changes need it.

### Completion

The relevant failure is structurally prevented or reliably detected, with a demonstrated signal and proportionate maintenance cost.

## evaluate

**Evaluate** — Evaluate changes to agents, prompts, models, skills, or processes against representative tasks and independent criteria.

- Establish a baseline, relevant quality and cost metrics, and promotion criteria before the experiment.
- Use representative tasks, natural prompts, and isolated environments. Keep expected answers and the suspected fix out of the evaluated worker's context.
- Change one experimental variable where possible; use ablations to identify which additions help.
- Prefer deterministic scoring. For subjective criteria, blind judges to configurations and counterbalance presentation order where practical.
- Inspect real artifacts and transcripts to confirm the intended behavior occurred. Do not infer compliance from a final claim.
- Repeat trials sufficiently to expose variation. Report failures, dropouts, substitutions, and uncertainty alongside successes.
- Check whether verbosity, extra context, or leaked answers explain apparent improvement.
- Retain changes with demonstrated benefit relative to their cost; revise or remove ineffective guidance.

### Completion

A reproducible comparison supports the process change within explicit limits.

## skills

**Skills** — Improve skill selection, concise instructions, and context routing after observed execution problems.

- Find a concrete missed decision, wrong route, repeated reading, or unnecessary instruction in actual work.
- Improve trigger descriptions and references before adding another skill or permanent rule.
- Give each principle one authoritative home. Put shared rules in the parent and situational details in a concise child.
- Register the root entry point; load children only when triggered. Keep reference depth bounded and paths mechanically valid.
- Replace enforceable prose with tools or checks. Preserve essential constraints until their replacement works.
- Remove duplicated, obsolete, and ineffective guidance. Use examples only where they resolve a real ambiguity.
- Validate metadata, links, and reachable routes. Forward-test representative tasks without supplying hidden answers.
- Measure retrieval completeness, omitted constraints, unnecessary reads, and outcome quality; context length alone is insufficient.
- Version changes alongside their rationale and evidence. Keep user-directed preferences authoritative.

### Completion

The revised hierarchy routes reliably with less unnecessary context and no lost mandatory guidance.

## Completion

A demonstrated failure class is prevented or reduced, useful evidence is retained, and redundant guidance is removed after its replacement works.
