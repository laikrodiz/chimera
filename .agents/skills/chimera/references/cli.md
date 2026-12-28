# Commands
At root use `python3 .chimera/chimera.py COMMAND`. Use COMMAND --help for missing options. Exit 1 blocks. Exit 2 indicates usage or missing context.

## Plan a local change
Follow [plan](plan.md#decompose). For existing records pipe the full request to `plan ROUTE TASK-ID ...`. On resume confirm authority, full saved request, context, linked records, files and evidence. Handoffs can abbreviate.

## Submit tasks
Apply the [planning rules](plan.md#decompose), including masking, scope and checks. Use separate lines per outcome or distinct active feature or process sources. Copy the full masked request verbatim. Keep repeats and blank lines. Use literal | for multiline YAML. Quote text containing " #".

Pipe JSON or YAML to `plan ROUTE --submit`. Example for `plan product --submit --integration titles-together` with real IDs and checks substituted.

```yaml
request: |
  List public titles in order.

  Export that list as CSV in order.
tasks:
  - outcome: List public titles in order
    source: [F-LIST]
    owns: [src/list.py]
    lines: [1]
    check: list-titles
  - outcome: Export public titles as CSV
    source: [F-EXPORT]
    owns: [src/export.py]
    depends_on: [1]
    acceptance:
      - {lines: [2], expect: Export the list in order, check: export-titles}
```

depends_on takes task IDs or one-based positions. Use acceptance for multiple criteria. Add proves, sensitivity or manual fields (method: manual, role, evidence) per criterion. Use `--also ROUTE` and task-specific guidance like `skills: [security/privacy]`. Check routes. Default Lead, standard. For security, incident or migration set mode: rigorous. Include known nonsecret `delivery: {ref: "destination"}` without implying permission.

Register [checks](records.md#checks-in-chimerayml) first. Set `reusable: false` if uncertain. Keep review policy and [rules](records.md#action-and-resource-rules). Use --start only if authorized. Resume with start after blockers clear.

## Review selection
independent_review defaults to auto. Both stages apply for product, multiple tasks, rigorous, critical, security, migration, privacy, secrets, dependency, incident and release. "on" requires both, "off" disables auto. --review forces both.

## Software regression checks
For new local command sensitivity, signal only the expected defect with exit 1 and final line `CHIMERA_SENSITIVITY AC-1`. Use the actual ID.

For each software bug add a focused automated criterion with `proves: [reproduction, cause, regression]`. Under tests/ exercise the public interface and isolate the defect. Pass silently with exit 0. Only its confirmed failure prints `CHIMERA_REGRESSION AC-1` as final line with exit 1. Substitute actual ID. Never signal setup failures or unrelated errors. Check the exact input and exception type when an exception is the defect.

For supporting files use separate checks with `proves: [integrity]` and `CHIMERA_INTEGRITY AC-2` on confirmed mismatch only. Scope covers precisely. Protect acceptance tests. Report edited tests. Unchanged behavior needs independent evidence. Never change route to avoid proof. Rebuild packages from restored source. Each changed deliverable needs a restoration probe. Each regression must catch a restoration. Require passing isolated controls and consistent retries.

## Documentation evidence
After any documentation change follow [documentation evidence](amend.md#documentation-evidence). Use `reconcile TASK-ID` only for named unchanged records with a reason for each ID.

## Local completion
start snapshots requirements, tests and checks. Reserve `start --restart ID --reason "…"` for baseline repairs. Report changes. When ready, skip early `check` and manual suite reruns. Use combined `finish` after edits. Resolve preflight gaps and instability. Skipped checks prove nothing. Direct finish checks project files only. It cannot accept tasks. Without Git cover all files. Only REQUEST VERIFIED accepts the plan. After [authorized handover](deliver.md#release), `move TASK-ID delivered` records an accepted task with delivery.ref and current evidence.

## Work on a task
`new TYPE "Title"` drafts. validate checks records. check-scope checks ownership. For staged Git integration follow [coordination](coordinate.md#scheduling-and-integration) and land before final verification. For real manual evidence write files first. Default Verifier runs `brief TASK-ID --role verifier` then `observe TASK-ID AC-ID pass "observation" --by "Verifier NAME" --revision REV` with brief revision. Use fail for failures. Repeat after relevant edits. Human roles require actual people.

## Evidence and reviews
Use one fresh [Verifier](coordinate.md#child-model-profile) per required stage and revision. Supply the root, original request with secrets masked, and decisions. Start with `review plan TASK-ID` or `review result TASK-ID`. Follow the packet without editing. Predict adverse outcomes before reading code. Read omitted items and affected callers. changed and test_files are hints. Check exclusions, decomposition, tests and documentation against plan.json originals. Preserve limits, exceptions, dates, owners and recovery steps. Reject gaps and weak tests.

Use full review revision throughout, never a brief or finish hash. If witness_required, pipe independent Python assertions on boundaries and exclusions to `witness TASK-ID --by "Verifier NAME" --revision HASH`. Assert on variables. Trusted code only. Copies retain local privileges.

Pipe a short JSON finding per required key to the same review with matching --by, --revision and --approve. For rejection use --reject with a failing key and evidence. Fix before recheck.

## Rolling work
Follow [worker commands](coordinate.md#worker-commands) for isolation and collection. Once workers and checks have stopped, run `collect ID ID ...` promptly. Use `collect TASK-ID` for one or interrupted collection. At `REQUEST VERIFIED` report `Storage kept` paths. Never remove a host worktree.

## Scratch
Use [scratch](setup.md#scratch) for disposable files. Keep proof and active previews separate.

## Find and read
Use list, search, show ID --section HEADING, history ID, due, impact --path FILE, context TASK-ID and status --handoff. Check mandatory context before editing.

## chimera.yml
See [setup](setup.md#chimerayml) for parallel checks and worker limits.

## Amend a request
Follow [amend](amend.md) before changing requirements, checks or boundaries.

## Start a project
See [setup](setup.md#start-a-project).

## Maintenance
See [setup](setup.md#maintenance) for check settings, storage, updates and upgrades.

## Optional GitHub gate
See [setup](setup.md#optional-github-gate).
