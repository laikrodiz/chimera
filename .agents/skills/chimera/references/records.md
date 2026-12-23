# Record model

Read this when creating or changing records. One file per record: YAML front matter, then Markdown.

## Types

| Type | Is | Admission test |
|---|---|---|
| `objective` | Intended business or user improvement | Beneficiary, metric and owner can be named |
| `capability` | Enduring ability of the business | Survives a change of implementation |
| `feature` | Observable behavior | A user or operator can say what it enables |
| `rule` | A condition the business requires | Allowed and disallowed cases can be stated |
| `decision` | A consequential choice and its reason | Future work would otherwise repeat or reverse it |
| `component` | Owner of a system responsibility | Inputs, outputs and failures are definable |
| `process` | Work across actors | Trigger, handoffs and outcome are identifiable |
| `policy` | Authoritative constraint with scope | Scope, authority and compliance method are clear |
| `task` | A bounded change | One owner can produce an independently acceptable result |

States: knowledge `draft | active | retired`; decisions `proposed | accepted | rejected`; tasks `proposed → ready → active → verified → accepted → delivered`. Cancel open work before acceptance. Delivered and canceled tasks stay closed. Drafts and proposed records only produce warnings, so unfinished work never blocks anyone.

## Templates

`python3 .chimera/chimera.py new <type> "Title"` copies the matching starter template from `assets/templates/<type>.md` with the next sequential ID (`TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`, `RULE-001`, `POL-001`, `OBJ-001`, `CAP-001`) and a readable filename (`PREFIX-NNN-<slug>.md`). Every template starts in a draft state (`draft`, or `proposed` for tasks and decisions), so an unfinished record only warns. Replace every placeholder before activating it. Edit the files under `assets/templates/` to customize templates for your project.

## Relationships decide what an agent reads

| Field | Points to | Context treatment |
|---|---|---|
| `constrained_by` | rule, policy | Must follow — full text, followed transitively |
| `governed_by` | decision, policy | Must follow — resolved to the decision in effect |
| `implements` | feature, component, process, capability | Contract — full text |
| `depends_on` | task | Status and summary; must be accepted before `ready` |
| `belongs_to` | objective, capability, feature, process | Background — summary only |
| `supports` | anything | Reference — title only |
| `related_to` | anything | On request — ID only |
| `supersedes` | decision, rule, policy, feature or task | Previous record of the same type. Use `history ID`. |
| `scope` | `[global]` or IDs | Rules, policies and decisions that apply automatically |

Acceptance `source` records are also loaded in full. Use the weakest link that is true: if a record only gives background, `belongs_to` or `related_to` keeps context small.

## Common fields

`id` (stable sequential ID such as `TASK-001`, `FEAT-001`, `ARCH-001`, `DEC-001`, `OPS-001`, `RULE-001`, `POL-001`, `OBJ-001`, `CAP-001`; `chimera new` assigns the next unused number), `type`, `title`, `summary` (one sentence), `status`, `owner`. Rules, policies and active decisions also need `authority` and `source`. Decisions need `recorded_at`, optionally `effective_from`. Any record may have `review_by`. Rules may be `critical: true` (their automated criteria then need a sensitivity check, and manual criteria a human judge). Components and processes list `paths` they describe. Rules, policies, and accepted decisions may also list optional `paths` (specific path globs, not blanket `*` or `**`; use `scope: [global]` for project-wide policies): `context` and `start` load matching path-scoped rules automatically, `impact --changed` surfaces them mid-task, and `finish` flags newly hit rules as drift until reconciled. Objectives carry `stage`, `metric`, `baseline`, `measure_at`.

Preserve old rules, features and policies. Use `supersedes` only for a complete replacement of the same type. Check continuing obligations, risk and scope first. An active successor with `supersedes: [RULE-001]` takes effect on `effective_from`, or immediately if omitted. Old links resolve to the current rule. Verify the replacement preserves all applicable paths and requirements. For local tasks, `plan` cancels an explicitly replaced, unplanned proposal after validation. Update dependencies first. Use `amend` for a locked request.

On rules, policies and decisions, `risks: [security]` applies wherever the record applies. To add risk on a subset of its paths, use `risk_paths: {security: ["src/accounts/**"]}` with `paths` or global scope. Supported keys are security, migration, privacy, secrets, dependency and sequence. For example, `risk_paths: {sequence: ["src/jobs/**"]}` requires sequence evidence only on matching tasks. Use `risks: [sequence]` when the whole record needs it. See [design/state](design.md#state). Do not remove a wider requirement without authority.

For a decision that applies only to part of a feature, use `context_paths: ["src/editor/**"]`. This can omit an indirectly linked decision with no further obligations outside those paths. Direct requirements, global rules, risk and critical decisions stay in full. Avoid broad links to unrelated history. Keep older contracts for compatibility tests.

## Action and resource rules

Use `chimera_actions: [publish]` or `chimera_resources: [invoices]` on a task and the applicable rule, policy or decision. Matching any exact name selects the current record and its requirements. Use `impact --action publish --resource invoices` for discovery. Names add requirements to explicit links and file rules. They cannot exclude a match. Keep mandatory protection on stable paths or global scope when an action may go undeclared. Active work must retain its approved scope.

## Tasks

Local mode saves contract fields at `start`. GitHub mode protects them at `ready`. Contract fields include `outcome`, `mode`, `acceptance`, `out_of_scope`, `constrained_by`, `governed_by`, `implements`, `depends_on`, `chimera_actions`, `chimera_resources`, `owns` (optional list of path/glob patterns that scope parallel writes, local evidence, revision hashes, and drift checks).

Local plans also lock `skills`. Outside that restriction, free fields include `status`, `claimed_by`, `progress`, `reconciled`, `delivery`, `skills`, and the Markdown body.

```yaml
acceptance:
- id: AC-1
  # Local plan: add lines for the actual request, e.g. lines: [1].
  source: [R-UNIQUE]
  expect: A sequence repeating M-01 is rejected with a sequence error.
  method: automated        # or manual (defaults to an independent Verifier; role: product-owner for the user's sign-off)
  check: bundle-repeat     # defined in chimera.yml
  sensitivity: mutant-x    # optional; required when a source rule is critical
- id: AC-2
  # Local plan: add lines for the actual request, e.g. lines: [1].
  source: [R-PLAIN]
  expect: A newcomer followed the guide without help.
  method: manual
  role: product-owner
  evidence: [evidence/walkthrough.md]   # optional; files the judge needs, must exist
  covers: [guide/onboarding.md]         # optional; paths this manual trial covers locally
```

## Checks in chimera.yml

A check either runs a program or a built-in file check inside the trusted engine:

```yaml
checks:
  unit-tests:      {command: [python3, -m, unittest], covers: ["src/**"], timeout: 600, retries: 2}   # use covers: ["*"] for a project-wide suite
  guide-sections:  {builtin: sections, files: [guide/onboarding.md], require: [Getting started, Refunds]}
  refund-sentence: {builtin: phrases, files: [guide/onboarding.md], require: ["Refunds are available within 30 days of purchase."]}
  refund-bad:      {against: refund-sentence, files: [checks/samples/no-refund.md]}   # sensitivity: must fail
  no-placeholders: {builtin: phrases, files: ["guide/*.md"], forbid: [TODO, TBD], allow_none: true}
  links:           {builtin: links, files: ["guide/*.md"]}
  length:          {builtin: words, files: [guide/onboarding.md], min: 150, max: 1200}
  data:            {builtin: table, files: [data/results.csv], columns: [id, source], nonempty: [source], min_rows: 10}
  deliverables:    {builtin: exists, files: [deliverables/plan.pdf], min_bytes: 1000}
```

Phrases match whole words, ignoring case and line breaks. `allow_none: true` passes when no file matches (useful for `always` checks before anything exists).

`coverage: {code_requires_command_check: true}` (written by `init --kind software`) means a manual criterion's `covers:` no longer covers changed files: code needs a passing command check (put trial scripts in `tests/` and list them under `always`), manual `evidence:` no longer exempts files (keep it under `evidence/`, excluded by `init`), and other non-code assets go in `artifacts.exclude`.

## Verification environment

In `chimera.yml`, list files and stable version checks that affect results. Use the actual runtime for the checks. For example, a project that uses PyYAML with a shared interpreter can set

```yaml
environment:
  files: [requirements.txt]
  commands:
    yaml-version: [python3, -c, "import yaml; print(yaml.__version__)"]
```

Use trusted, read-only commands without secrets. Set the same environment for the Lead and Verifiers. The engine compares command output at verification and delivery. Status and handoff skip commands. Specify versions behind wrappers and shared or non-Python dependencies here. For a tool inside the project, declare its stable input or version. Do not list a file the build regenerates.

## Size

Aim for 100–250 words per feature, component or task and 80–150 per decision. Past that, ask whether it is two records. Large logs and media belong in linked storage, not records.
