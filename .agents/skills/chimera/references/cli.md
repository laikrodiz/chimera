# Commands
At root use `python3 .chimera/chimera.py COMMAND`. See COMMAND --help for options. Exit 1 blocks. Exit 2 indicates usage or missing context.

## Start a project
With authorization run `python3 "<installed skill folder>/scripts/tools/chimera.py" --root . init --kind KIND`. For source use tools/chimera.py. Choose a [kind](kinds.md). Default local. For [protected branches](guide.md) add --workflow github. Use init --bridges for missing bridges. Configure actual checks. Run doctor.

## Plan a local change
Follow [plan](plan.md#decompose). For existing records pipe full request to `plan ROUTE TASK-ID ...`. Add --also ROUTE for request-wide risks. Require separate lines per outcome or distinct active feature or process sources for a shared specification. Handoff may abbreviate. On resume read the full saved request, current context, linked records, files and evidence. Confirm continuing authority.

## Submit tasks
Pipe JSON or YAML to `plan ROUTE --submit`. Mask secrets and private identifiers with labeled placeholders before local storage or display. Copy every other nonblank user request line verbatim in original order. Keep the opening and repeated lines. Use literal | for multiline YAML. Quote text containing " #". Keep private details out of task records.

```yaml
request: |
  List public titles.
tasks:
  - outcome: List public titles in order
    owns: [src/list.py]
    source: [F-LIST]
    check: list-titles
```

Use existing sources. Before submitting, register missing checks in [chimera.yml](records.md#checks-in-chimerayml). Classify new and existing commands, including `always`, with `reusable: true` or `reusable: false`. Scope each `covers` list to tested files, including unprotected test scripts. Reserve checks that require the complete build for --integration. Leave review policy intact. Default Lead, standard. For security, incident or migration set mode: rigorous. For multiple criteria replace check with acceptance entries (lines: [1], expect, check or method: manual, applicable proves, sensitivity, role, evidence). Match [rules](records.md#action-and-resource-rules). depends_on takes IDs or one-based positions. For multiple outcomes use product --integration CHECK. Add --start only if authorized. Resume saved plans with start after blockers clear.

## Evidence and reviews
Use different fresh [Verifier](coordinate.md#child-model-profile) sessions for plan and result. Inspect without editing. Supply the root, original request with secrets masked, and decisions. Start with `review plan TASK-ID` or `review result TASK-ID`. Follow the packet. For results predict adverse outcomes from the contract before reading code. Read omitted items and affected callers. changed and test_files are hints. Check exclusions, decomposition, tests and documentation against plan.json originals. Preserve limits, exceptions, dates, owners and recovery steps. Reject gaps and weak tests.

Use full review revision throughout, never a brief or finish hash. If witness_required, pipe independent Python assertions on boundaries and exclusions to `witness TASK-ID --by "Verifier NAME" --revision HASH`. Assert on variables. Trusted code only. Copies retain local privileges.

Pipe a short JSON finding per required key to the same review with matching --by, --revision and --approve. For rejection use --reject with a failing key and evidence. Fix before recheck.

## Review selection
independent_review defaults to auto. Both stages apply for product, multiple tasks, rigorous, critical, security, migration, privacy, secrets, dependency, incident and release. "on" requires both, "off" disables auto. --review forces both.

## Software regression checks
For each software bug add a focused automated criterion with `proves: [reproduction, cause, regression]`. Under tests/ exercise the public interface and isolate the defect. Pass silently with exit 0. Only its confirmed failure prints `CHIMERA_REGRESSION AC-1` as final line with exit 1. Substitute actual ID. Never signal setup failures or unrelated errors. Check the exact input and exception type when an exception is the defect.

For supporting files use separate checks with `proves: [integrity]` and `CHIMERA_INTEGRITY AC-2` on confirmed mismatch only. Scope covers precisely. Keep existing tests intact. Report missing regression evidence. Never change route to avoid proof. Rebuild packages from restored source. Each changed deliverable needs a restoration probe. Each regression must catch a restoration. Require passing isolated controls and consistent retries.

## Amend a request
Read the full current request and affected criteria. If an authorized local correction changes a locked check’s expected result, the Lead registers a new named check in chimera.yml before the preview. Keep the old definition for history. In the changed criterion supply its existing id, revised expect and new check name. Preserve all unaffected checks and approvals required by policy.

Pipe only the correction and changed tasks to `amend TASK-ID --submit --supersede N --reason "…" --dry-run`. Stop affected workers before applying without --dry-run. Replace numbered lines in argument order. Extra lines append. Preserve other obligations and deliverables. Check all resulting line numbers.

Specify existing id, revised expectations by criterion ID and changed line, including integration effects. Retain sources, proofs, dependencies and ownership. Add outcomes without ID with explicit lines, --integration CHECK and --also risks as needed. Keep named checks stable. Authorized --revise-test PATH per changed test requires review and recheck. Link new governing successors. Inspect archived edits before reuse. Recheck shared assumptions and affected integration work. Wait for fresh approvals before edits or collection. Start only unstarted tasks. Finish all.

If boundaries change, stop workers, preserve edits and restore original scope. Pipe new message to `amend OLD-ID NEW-ID ... --reason "…"` with fresh IDs. Here --supersede N removes lines before appending. Remap all lines. Retain findings.

## Documentation evidence
Run doctor. Fix obsolete or missing component paths. Compare full plan.json descriptions against actual results. Check meaning, including negation, exceptions and numbers. Text presence alone is insufficient. Update affected records. Amend changed requirements. Never edit frozen sources to pass. Use [maintenance](knowledge.md#maintain) for future-only decisions. Pipe JSON mapping unchanged IDs to specific reasons into `reconcile TASK-ID`. Repeat after edits. Use reconciled for newly matched rules.

## Rolling work
After required approval run `wave --prepare ID ID ...` on the exact unstarted set from one local plan. It checks readiness, starts tasks and returns JSON by ID with name, root, owns and brief. The host dispatches only after success. Use `ready` if unsure. For already active tasks inspect existing work, then use `wave ID ...` and `brief TASK-ID --role engineer`. Collect completed workers one at a time in main with `collect TASK-ID`. Preserve disputed edits. Finish the full set. For deletions, links or history use `integrate SOURCE --task TASK-ID` then land for staged work.

Stop workers before collection. Only the whole verified request retires unchanged, collected copies. Keep evidence outside disposable [scratch](#scratch).

## Scratch
For throwaway builds, test captures and diagnostics run `scratch TASK-ID` in the main project (`scratch` for direct work). Use the printed directory. It clears after success. Engineer copies have their own `.chimera/local/scratch/`. Keep proof, sessions and backups elsewhere. For a live preview put a `.keep` file in the directory before launch. Remove it only after shutdown.

Use `scratch --release NAME` for a disposable local release build. After successful publication run `scratch --released NAME`. The two most recent successful builds stay. Use a unique name each time.

## Maintenance
Start with doctor. When authorized to configure checks, inspect unclassified commands and their inputs. Set [reusable](records.md#checks-in-chimerayml) to true for deterministic checks with fully tracked inputs, false otherwise. Preserve explicit choices, scheduling and locked checks. Use doctor --storage for inventory. For older copies the user can launch `/chimera-clean`. Never delete work or backups without separate permission. Preserve evidence, backups and worker edits. Check broken proposals, context size, unused controls, outdated mappings and all dependents before moving obsolete definitions to archived_checks.
`update` shows policy. --check queries releases. Set --mode pinned|notify|auto only on request. Respect updates: pinned. For authorized upgrades wait for pending work. Preserve custom files. From new package run init --upgrade --dry-run then init --upgrade. If interrupted use init --recover after installer stops. Reload and run doctor. Never upgrade during investigation. An upgrade alone does not authorize product or policy edits.

## Local completion
start snapshots requirements, tests and checks. Use `start --restart ID --reason "…"` only for legitimate baseline repairs. Report changes. `check` gives early feedback only. Skip it when ready for `finish`. Resolve preflight gaps and instability. Skipped checks add no proof. Direct finish checks project files only and cannot accept a pending task. Without Git expect coverage of all files. After edits rerun combined finish. Only REQUEST VERIFIED accepts the plan. Delivery also requires delivery.ref.

## Find and read
Use list, search, show ID --section HEADING, history ID, due, impact --path FILE, context TASK-ID and status --handoff. Check mandatory context before editing.

## Work on a task
`new TYPE "Title"` drafts. validate checks records. check-scope checks ownership. For staged Git integration follow [coordination](coordinate.md#scheduling-and-integration) and land before final verification. For real manual evidence write files first. Default Verifier runs `brief TASK-ID --role verifier` then `observe TASK-ID AC-ID pass "observation" --by "Verifier NAME" --revision REV` with brief revision. Use fail for failures. Repeat after relevant edits. Human roles require actual people.

## Optional GitHub gate
[GitHub](guide.md) only. `gate --platform local --base main` previews. Protected jobs run `gate --platform github --report r.json`. codeowners prints ownership rules.

## chimera.yml
See [settings](records.md#checks-in-chimerayml). Only independent commands marked `parallel_safe: true` may overlap. Across tasks, Chimera also requires reusable results and stable inputs. check_workers defaults to 4. Budget nested workers. Use 1 for serial. Isolate input and output. Serialize shared state, build dependencies, graphics and timing.
