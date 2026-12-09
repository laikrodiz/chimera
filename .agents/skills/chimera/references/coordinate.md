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

**Delegate** — Assign independent work to agents or people with bounded ownership, sufficient context, and verifiable outputs.

- Define the objective, scope, inputs, authority, expected artifact, acceptance, and reporting format in each brief.
- Provide relevant records and source references. Include mandatory constraints; avoid dumping unrelated history.
- Give coupled work one owner. Parallelize independent tasks only after required interfaces and prerequisites are settled.
- Isolate writers through workspaces, branches, files, or another enforced boundary. Define who integrates results.
- Match capabilities and reasoning effort to uncertainty and consequence; reserve intensive models for work that benefits from them.
- Use fresh workers for independent judgments. Resume a worker when its costly execution state matters.
- Request concise findings with artifact and evidence references. Keep bulk logs outside the coordinator's context.
- Verify worker results against the actual artifact. Track failures, missing outputs, substitutions, and uncovered scope explicitly.

### Output

```
Goal · Role (builder or verifier) · Task ID · Writable scope · Must-follow records
Expected artifact · Acceptance · Report format · Out of scope
```

Give builders and verifiers separate identities; a verifier never reviews work done under its own identity.

### Completion

All assignments are accounted for, results integrate coherently, and the coordinator can substantiate the final outcome.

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
