# Commands
At root use `python3 .chimera/chimera.py COMMAND`. Use COMMAND --help for missing options. Exit 1 blocks. Exit 2 indicates usage or missing context.

## Plan a local change
Follow [plan](plan.md#decompose). For existing records pipe the full request to `plan ROUTE TASK-ID ...`. Resume with `status --handoff` first. Confirm authority, full saved request, context, linked records, files and evidence. For truncated or amended text read the indicated plan. Follow the pending step. Load planning guides before new or changed work. A handoff cannot authorize effects or replace a Verifier.

## Submit tasks
Apply the [planning rules](plan.md#decompose), including masking, scope and checks. Each task needs its own request line or a distinct active feature or process. A multi-line split that relies on these sources requires independent review. Use a distinct native check per software outcome. Copy the full masked request verbatim. Keep repeats and blank lines. Use literal | for multiline YAML. Quote text containing " #".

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

Register [checks](records.md#checks-in-chimerayml) first. Use [input rules](records.md#checks-in-chimerayml). Set `reusable: false` if uncertain. Keep review policy and [rules](records.md#action-and-resource-rules). Use --start only if authorized. Resume with start after blockers clear.

## Review selection
independent_review defaults to auto. Both stages apply for product, multiple tasks, rigorous, critical, security, migration, privacy, secrets, dependency, incident and release. "on" requires both, "off" disables auto. --review forces both.

## Software regression checks
For new local command sensitivity, signal only the expected defect with exit 1 and final line `CHIMERA_SENSITIVITY AC-1`. Use the actual ID.

For each software bug add a focused automated criterion with `proves: [reproduction, cause, regression]`. Under tests/ exercise the public interface and isolate the defect. Pass silently with exit 0. Only its confirmed failure prints `CHIMERA_REGRESSION AC-1` as final line with exit 1. Substitute actual ID. Never signal setup failures or unrelated errors. Check the exact input and exception type when an exception is the defect.

For supporting files use separate checks with `proves: [integrity]` and `CHIMERA_INTEGRITY AC-2` on confirmed mismatch only. Scope covers precisely. Protect acceptance tests. Report edited tests. Unchanged behavior needs independent evidence. Never change route to avoid proof. Rebuild packages from restored source. Each changed deliverable needs a restoration probe. Each regression must catch a restoration. Require passing isolated controls and consistent retries.

## Documentation evidence
After any documentation change follow [documentation evidence](amend.md#documentation-evidence). Use `reconcile TASK-ID` only for named unchanged records with a reason for each ID.

## Local completion
For read-only checks of active tasks, use `check TASK-ID ...` together. For acceptance use `finish`. A separate combined check waits for every task. Built-in checks can include task records when status updates cannot change the result. Even on one task, a status-sensitive built-in blocks acceptance. Shared commands and explicit peer inputs must avoid changing task files. A task's own command can inspect its record. Keep it independent of status. A check that also supplies task evidence still runs once.

start snapshots requirements, tests and checks. Reserve `start --restart ID --reason "…"` for baseline repairs. Report changes. When ready, skip early `check` and manual suite reruns. Use combined `finish` after edits. Resolve preflight gaps and instability. Skipped checks prove nothing. Direct finish checks project files only. It cannot accept tasks. Without Git cover all files. Only REQUEST VERIFIED accepts the plan. For delivery or confirmation use [release](deliver.md#release) and `status TASK-ID --delivery` first. New blocking evidence can withdraw a result approval for delivery with `review result TASK-ID --reject` using the approved revision and findings. After [authorized handover](deliver.md#release), `move TASK-ID delivered` records an accepted task with delivery.ref and current evidence.

Stop at verification. Keep private receipts. After interrupted verification follow `status --handoff`. Rerun started prerequisites before their consumers. Unchanged results can come from fresh checks. A known failure requires a new result review on reviewed work. Inspect external effects before retrying. An explicit refresh with `finish` still runs mandatory fresh checks. After two reproducible failures on identical inputs, diagnose and correct the cause. Only for a new diagnostic on those inputs add `--reassess "reason"` to check or finish. To refresh required live evidence while review is pending use finish with that reason. For costly repeats inspect `status TASK-ID --stats` (omit the ID for direct work). `repeat` identifies the largest total check time from extra fresh runs on matching revisions and tasks. `changed` compares check verdicts only. Investigate different verdicts first. A command that exits successfully but misses its required improvement counts as failing. One launch can serve several goals. Inspect individual results for the missed goal. Matching verdicts do not establish stable inputs. Never infer reuse or approval from history.

## Work on a task
`new TYPE "Title"` drafts. validate checks records. check-scope checks ownership. For staged Git integration follow [coordination](coordinate.md#scheduling-and-integration) and land before final verification. For real manual evidence write files first. Default Verifier runs `brief TASK-ID --role verifier` then `observe TASK-ID AC-ID pass "observation" --by "Verifier NAME" --revision REV` with brief revision. Use fail for failures. Repeat after relevant edits. Human roles require actual people.

## Evidence and reviews
Use `check_cost` when present to inspect mixed checks. A repeat on matching files can be necessary. Never weaken evidence for speed. Start each required stage with a fresh [Verifier](coordinate.md#child-model-profile). Exclude all plan reviewers from result review. Supply the root, masked original request and decisions. For focused corrections the same Verifier can return within that stage. Replace them on material scope or risk changes, dispute, lost independence or missing context.

On every revision run `review plan TASK-ID` or `review result TASK-ID`. Never edit. Predict adverse outcomes before opening code. Read omitted items and affected callers. changed and test_files are hints. Check exclusions, decomposition, tests and documentation against plan.json originals. Preserve limits, exceptions, dates, owners and recovery. Challenge every obligation, when its proof becomes available, and what could pass incorrectly. Recheck earlier findings, changes and side effects together.

Use full review revision throughout, never a brief or finish hash. If witness_required, pipe independent Python assertions on boundaries and exclusions to `witness TASK-ID --by "Verifier NAME" --revision HASH`. Assert on variables. Trusted code only. Copies retain local privileges.

Pipe one short JSON finding per required key to the same review with matching --by and --revision. For rejection report all material gaps together with --reject. Cite the requirement or harm and evidence. If blocked, use "Unassessed: reason" for affected keys. Never approve omissions. Use --approve only after complete inspection. Preferences alone cannot block. Fix before recheck.

If result review lists `comparison`, supply one entry per listed key inside that finding. Example `"comparison":{"T-A/AC-1":{"status":"met","evidence":"trial measured 42 to 37 ms at full load"}}`. Cite the listed check and actual finding. Use unmet or unproven to reject. A reporting task can meet its goal with a tie.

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
