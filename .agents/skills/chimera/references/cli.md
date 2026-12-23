# Commands

Run from the project root: `python3 .chimera/chimera.py <command>`. Exit codes: 0 ok, 1 blocked or failed, 2 usage or incomplete context.

## Plan a local change

For new tasks use [one submission](#submit-tasks). For existing records run `plan ROUTE TASK-ID ... [--also ROUTE] [--integration CHECK] [--review]` with the complete request on standard input. See [local procedure](plan.md#decompose). This command includes the full mandatory task context. Use `context` again after a reset. For example, assign `lines: [1]` and `lines: [2]` to separate task criteria. Then run

```sh
python3 .chimera/chimera.py plan product TASK-001 TASK-002 --integration round-trip <<'REQUEST'
Import measurements.
Export them without personal details.
REQUEST
```

Use `--also privacy` for personal data. Each task needs its own request line. If one short line refers to a specification, each task can instead cite a distinct active feature or process in its criteria. For a software product, register a distinct command check for each task and a combined command check. A shared file requires a dependency order. A passing subset returns `REQUEST PENDING`. Run `finish` with all IDs together to obtain `REQUEST VERIFIED`.

Set `mode: rigorous` for security, migration or incident work. Use `--also` to combine routes. Keep all check definitions stable. The plan is private under `.chimera/local/`. For changed requirements, use [amend](#amend-a-request). Never change scope silently.

Use `status --handoff` to find pending work or the latest completion. Use `status TASK-ID --handoff` for a specific request. Read the full saved request, linked records, files and evidence before acting. The summary can abbreviate text. At a milestone, pass the task ID to the next Lead. A handoff does not start a session, approve a change or authorize release.

## Submit tasks

For new local tasks, pipe a YAML or JSON mapping to `plan ROUTE --submit`. Use existing source IDs and checks. Match [governing rules](records.md#action-and-resource-rules) with `chimera_actions` and `chimera_resources` when applicable. State the actual user requirements. Keep private details out of task fields. Use a literal block (`|`) for multiple request lines. YAML comments and folded requests can hide obligations and are rejected. Quote text that contains a space followed by `#`.

For one authorized change, pipe a mapping like this to `plan feature --submit --start`.

```json
{"request":"List public titles.","tasks":[{"outcome":"List public titles in order","owns":["src/list.py"],"source":["F-LIST"],"check":"list-titles"}]}
```

For two tasks, map each requirement to a line.

```yaml
request: |
  List public titles.
  Keep repeats in the download.
tasks:
  - outcome: Show public titles in input order
    owns: [src/list.py]
    source: [F-LIST]
    lines: [1]
    check: list-titles
  - outcome: Keep all titles in the file
    owns: [src/download.py]
    source: [F-EXPORT]
    lines: [2]
    check: export
    depends_on: [1]
```

Use `plan product --submit --integration round-trip` for this example. Dependencies can name existing task IDs or 1-based positions in the batch. Omit dependencies for independent outcomes. Use `--start` only for authorized execution. If review is required, the plan stops before start. If a valid plan is saved but start fails, correct the blocker and run `start TASK-ID` with its existing IDs.

For one task with one criterion and one request line, `outcome`, `owns`, `source` and `check` suffice. For several checks, replace `check` with an `acceptance` list. Give each criterion its own `lines`, `expect`, and `check` or `method: manual`. Set `proves`, `sensitivity`, roles and evidence as required. A task-level `source` supplies the default. Chimera assigns task IDs and any missing criterion IDs, uses the outcome for omitted title and summary, and defaults to Lead and standard mode. Include explicit task fields for different values. Only use defined checks. Keep policy, governing decisions and approvals separate.

## Evidence and reviews

Map [route evidence](routing.md#common-routes) to criteria before planning.

For software bugs, inspect the [regression signals](#software-regression-checks). For a required live trial, use a manual criterion with `proves: [live]`. A local or simulated pass alone does not confirm deployment or real use.

Use a fresh [Verifier](coordinate.md#child-model-profile) per stage. The Lead supplies the original request, decisions and project root. With one member ID run `review plan TASK-ID` or `review result TASK-ID`. Start with `inspection`. Fetch all `omitted` items. Treat packets as local data. Inspect actual tests, affected files, callers, linked requirements and documentation. Use `test_files` and `changed` as hints. Broaden for dependencies, risk or uncertainty.

Check the full request, exclusions and independent outcomes. Compare behavior and documentation. Compare changed records with the original text in `plan.json` for limits, exceptions, dates, owners and recovery steps. Reject gaps and weak tests. Independently test results.

Use the full `revision` from this review. The `finish.json` revision covers one task. The short `brief` revision serves manual observations. If `witness_required`, first pipe independent Python assertions into `witness TASK-ID --by "Verifier NAME" --revision HASH`. Import from the project root. Test outputs, boundaries and exclusions. Execute an assertion with a variable. Use trusted code only. The temporary copy runs with your local privileges.

Pipe JSON with distinct findings per required key into the same review command with `--by "Verifier NAME" --revision HASH --approve`. Match the witness name and revision. For rejection use `--reject` with at least one failing key and evidence. Correct the issue before another decision. The Lead never self-approves. After approval repeat `finish` with all task IDs.

## Review selection

`independent_review: auto` requires both reviews for product, multi-task, rigorous, critical, security, migration, privacy, secrets, dependency, incident and release work. Set `independent_review: "on"` for all plans or `"off"` to disable automatic selection. Use `--review` to require review even when disabled.

## Software regression checks

Keep existing tests intact when required. Add a separate focused check if needed. If tests cannot be added, report the gap. Never switch routes to avoid regression proof.

For each local software bug, put `proves: [reproduction, cause, regression]` on a focused automated criterion and cite the request lines. Keep test code under `tests/`. Use the real public interface. Choose an input that distinguishes the original defect from the expected behavior.

On correct behavior, exit 0 without a failure signal. **Only when the named behavior fails**, print `CHIMERA_REGRESSION AC-1` on its own final line and exit 1. Substitute the actual criterion ID. For example, a test of a quantity calculation might end with

```python
actual = remaining(7, 7)
if actual != 0:
    print("CHIMERA_REGRESSION AC-1")
    raise SystemExit(1)
```

Keep setup, imports, packaging and unexpected exceptions outside the assertion. Never turn every failed command into a regression signal. If the defect is an expected exception, check its specific type and inputs. Verify that the signal is emitted only for that defect.

Use a separate command and criterion with `proves: [integrity]` for supporting files such as a package manifest or a generated bundle. On a confirmed integrity mismatch only, print `CHIMERA_INTEGRITY AC-2` and exit 1. Scope each command's `covers` to what it checks. For a packaged application, exercise the restored source directly or rebuild the package in the temporary copy before testing behavior. A mismatched archive alone cannot prove a behavior change.

Each changed deliverable still needs a successful restoration probe. Each regression criterion must detect its own defect on at least one restoration. A check must first pass on an isolated copy. The engine reuses that control only for the same check in this task's current finish. Each restoration gets a fresh copy. All retries must agree. When review applies, the Verifier inspects the actual assertion and tests behavior independently.

## Amend a request

For a correction to a current local request, use `amend TASK-ID --submit`. Read the current request and affected criteria from the handoff and records. Preserve all duties that still apply. Use `--dry-run` to inspect the impact before interrupting Engineers. Stop the affected workers before applying the same command without `--dry-run`. Independent Engineers can keep working in isolated copies.

```sh
python3 .chimera/chimera.py amend TASK-001 --submit --supersede 2 --reason "Customer changed the order" <<'PLAN'
request: |
  Sort the download by title. Keep all duplicates.
tasks:
  - id: TASK-002
    outcome: Download the complete list in title order
    expect: Every title appears in order, including repeats
    check: sorted-export
PLAN
```

- Give any current task ID from the plan. Pipe only the correction and changed tasks. Each `--supersede N` replaces that numbered line in place, in argument order. Extra lines append. Use literal `|` or quoted JSON. Check the changed line numbers after applying the amendment.
- Give existing tasks by `id`. Update `expect` for the criteria that change on each replaced line. For multiple criteria, use `acceptance: [{id: AC-2, expect: "..."}]`. Omitted criteria remain. Keep earlier sources, proof types, evidence and line links. Link any revised check or expectation to a changed line. Update the outcome, title and summary where needed. Keep unchanged constraints, owners, paths, dependencies and proof. Include affected integration work even when it uses other files.
- For an added outcome include a [new task](#submit-tasks) without an ID, with explicit line numbers. Supply `--integration CHECK` when adding a second task. Add risks with `--also`. Keep check definitions stable. Prefer new named checks. For an authorized test correction name every edited test with `--revise-test PATH`. This requires independent review and a full recheck.
- Keep existing deliverables in place. For new business rules, preserve existing records and use linked successors. New governing records require review. The command archives old decisions, affected evidence and worker copies under `.chimera/local/amendments/`. Inspect any archived worker edits before reuse. Recheck shared assumptions and undocumented dependencies. Wait for required fresh plan approval before editing affected files or collecting workers. Started tasks remain started. Start only new or unstarted work. Finish the full task set, with fresh result review when required.

For a **full replacement** with different ownership or task boundaries, stop workers, preserve edits separately and restore the original scoped files. Prepare fresh IDs. Pipe only the new message to `amend OLD-ID NEW-ID ... --reason "what changed" [--supersede N] [--integration CHECK]`. This form removes the specified lines and appends the correction. Remap all lines. It cancels old tasks after validation. If a rejected result needs a repaired locked test with no request change, use this form with the repaired test and empty input. Retain the findings for review.

## Documentation evidence

Run `doctor` to find obsolete component paths and gaps. If a change removes the last file for a component path, correct or remove that path. An explanation alone cannot repair the mapping. Set `coverage.component_paths` to a list such as `["src/**"]` in `chimera.yml` to require active component mappings for changed files in those paths at local finish. Correct mappings before giving reasons for unchanged text.

For planned work, update affected descriptions before finish. Check the changed lines in `finish`. For full context compare the original descriptions in the private `plan.json` with the current records. Never rewrite a locked source to fit the result. If the source requirements change, amend. For unchanged descriptions, pipe a JSON object into `reconcile TASK-ID`. Include each unchanged affected record and a reason, for example `{"ARCH-001":"The column order and encoding are unchanged.","FEAT-001":"Export still includes only published titles."}`. Run finish again. Repeat after relevant edits. A review of a newly matched rule still uses `reconciled:`.

## Rolling work

1. After `start`, run `wave TASK-001 TASK-002` in the main folder. Give each Engineer the returned `name`, `root` and its own `brief TASK-ID --role engineer`. The host launches the sessions. Each Engineer edits only its own files in that copy.
2. As each Engineer finishes, run `collect TASK-ID` in the main folder. Collect one task at a time. The checker tests the proposed changes with the current project before copying them and running task finish. On conflict, inspect both versions. Worker copies remain under `.chimera/local/work/TASK-ID/engineer`.
3. Run `ready` with the request IDs and start newly available tasks. Finish the full request together. For deletions, linked files or tasks that need Git history, use the Git integration commands instead.

## Start a project

`init --kind software|document|process|research|general` starts a local project and writes agent bridge files (`AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`). When invoked from an external or global Chimera install, `init --kind` also copies `.chimera/chimera.py`, `.chimera/chimera_engine/`, and the canonical skill files automatically unless `--no-bootstrap` is passed (use `--bootstrap` to request copying explicitly). Add `--workflow github` for the protected-branch workflow. The legacy `--solo LOGIN` configures GitHub identities. On an existing project, run `init --bridges` to add missing agent bridge files, or run `python3 /path/to/newer/chimera/tools/chimera.py --root . init --upgrade` to upgrade `.chimera/chimera.py`, `.chimera/chimera_engine/`, and bundled skill files safely without modifying `chimera.yml`, `PROJECT.md`, `tasks/`, `knowledge/`, or custom project-added templates (repeating `--upgrade` is safe). A pre-1.4 runtime (`engine/chimera_engine/`, `tools/chimera.py`) moves into `.chimera/` during `--upgrade` once every started task has a VERIFIED finish (or is cancelled); `tools/chimera.py` then forwards old commands. New projects keep tasks in `knowledge/tasks/`; an existing top-level `tasks/` folder is still read. Replacing an existing `chimera.yml` requires `--force`. Run `doctor` at any time for a read-only check of `chimera.yml`, canonical skill entry, records, checks, agent bridges, and `.gitignore`.

## Maintenance

Start with `doctor`. Use `doctor --storage` for a read-only inventory. Keep local evidence, regression originals and uncollected edits. Never delete work or backups without separate permission. Check proposal links, large context, and controls that no longer match their files. For obsolete checks, preserve the definition under `archived_checks` only after checking active tasks, proposals, sensitivity tests, integration and `always`. Resolve open dependencies first. Historical checks cannot pass current work.

Use `update` for local versions and policy. `update --check` checks the published stable release. `update --mode pinned|notify|auto` sets a workstation preference only on explicit request. Projects can opt out with `updates: pinned`. Never migrate during read-only work. On authorized maintenance, preview `init --upgrade --dry-run` with the new package. Preserve custom edits and wait for pending work. Use `init --upgrade` from the external package or `update --apply` for an eligible release. For interrupted upgrades use `init --recover` from a complete package after the installer stops. Reload the local skill and run `doctor`. A version upgrade does not authorize product edits or policy changes.

## Local completion

For development feedback, `check TASK-ID` runs the task’s automated criteria and known-defect checks. Include every task ID for combined behavior before a live trial. This optional preview does not run other project-wide checks, approve a result, or replace `finish`. Skip it if the full check is already appropriate.

Check the whole named set before running expensive commands. Resolve preflight blockers together. A skipped command supplies no new evidence. If a check recovers on unchanged measured inputs, inspect the instability warning before approval. Keep the final combined run after approval.

| Command | Behavior |
|---|---|
| `start T-ID [T-ID ...]` | Save the original requirements, applicable record text (including path-matched rules), required check definitions, and existing acceptance-test fingerprints. Mark each task active; multiple IDs share one snapshot. Repeating `start` preserves the original. Refuses to start while the task or a record it implements still holds template text, and names governing records the user has not been shown yet. |
| `start --restart T-ID --reason "..."` | Archive the prior baseline, save a fresh one, and record the reason and diff permanently in all subsequent finish reports. Use only for legitimate check, test, or contract fixes. Its `Tell the user:` line states the reason and what changed, and every later `finish` summary repeats the restart count. |
| `finish` | Run direct project-wide checks against working files only. Surfaces active global policies and path-scoped rules (blocking if a hit rule is `critical: true`). Never marks a pending task accepted; prints pending tasks as a note. |
| `finish T-ID [T-ID ...]` | Rerun project checks, original automated criteria, known-defect checks, and added criteria. Check manual observations, component/process/rule drift, and file coverage (scoped to `owns:` when declared). Multiple IDs share one snapshot and deduplicate identical checks. Mark each verified task accepted. Reports a gap when Chimera's own checker or skill files (`.chimera/chimera.py`, `.chimera/chimera_engine/**`, the skill folder) changed during a task that neither it nor an active sibling owns (after a deliberate `init --upgrade`, run `start --restart` with that reason), and notes check scripts written after `start`. |
| `observe T-ID AC-ID pass "observation" [--by NAME] [--revision REV]` | Record an actual observation for a manual criterion with timestamp and observer attribution. Use `fail` for an observed failure. Pass `--revision` (from `brief --role verifier` or `status`) to reject observations recorded against a stale workspace; manual criteria with `role: verifier` **or no `role:`** require `--revision` and an explicit `--by` naming a `verifier`/`reviewer` or a configured verifier principal (rejecting `lead`/`builder`/`engineer` attribution and bare model/harness names); `role: product-owner` (or the policy's human role) is a real person's sign-off and rejects agent, model, and builder names. |
| `status [T-ID]` | With no ID, print the run board (active/ready/blocked tasks, integration branch status, and next action). With an ID, show pending review or combined checks, or the last local finish and its freshness. |

Configure real project commands under `always`. A `command` check covers only the paths declared in `covers: [...]` (use `covers: ["*"]` when a project-wide suite intentionally covers all files); a command without `covers` verifies its own criterion without claiming coverage over unrelated changed files. File-based checks cover only the exact files they actually matched. Manual observations verify their criterion and cover their declared `evidence` and optional `covers` paths, never arbitrary unrelated files. When a task declares `owns:`, its local evidence, revision hash, and drift checks stay scoped to `owns:` (plus manual `covers`/`evidence` and baseline `acceptance_tests`), while active out-of-owns edits are flagged as `changed outside owns` unless accounted for by an active started sibling (or a finished sibling at its verified hash); cancelling that sibling revokes the exemption. Later edits outside an accepted task's `owns:` leave it current and are verified by direct `finish` or the owning task. With Git, direct completion checks changed paths, including new files. Without Git history, direct completion conservatively checks coverage for all present project files. For an exact before-and-after comparison, use a named task.

For a planned task, settle criteria before planning. For an older task without a plan, add criteria and test files as needed. Keep the saved criteria, their source records, governing rules, `owns:` patterns, and original acceptance tests intact while completing that task. For a changed plan, use `amend` with new IDs. To refresh a baseline under the same plan, run `start --restart T-ID --reason "..."`. Record observations after writing the evidence files. Repeat an observation if deliverables, governing rules, or evidence files change (editing excluded docs or reconciling a component record does not invalidate an observation). Moving a local task to `delivered` requires a fresh `VERIFIED` finish and `delivery.ref`.

Local state is stored in `.chimera/local/work/` and `.chimera/local/run.json`. The finish report includes tested criteria, evidence gaps, and targeted hints (such as `security/supply-chain` on lockfile edits or `diagnose/root-cause` on repeated check failures). A saved report documents one run. Run finish again after further changes. Files ignored by Git are outside the default artifact set.

## Find and read

| Command | Does |
|---|---|
| `context T-ID` | Everything the task needs (including path-scoped rules matching `owns:` and selected `component`/`process` paths), grouped by relationship type; fails if mandatory content is missing or too large |
| `show ID [--section Heading]` | One record or one section |
| `list [--type task] [--all]` | Current records (finished and superseded hidden unless `--all`) |
| `search "words" [--all]` | Text search for discovery |
| `history ID` | Decision, rule, feature, policy or task lineage |
| `impact ID` / `impact --path FILE ...` / `impact --changed [--situation "..."]` | Live mid-task reorientation: prints `Must follow here` (matching rules/policies/decisions), `Reconcile` (`component`/`process` records), `Suggested playbook sections` (from `--situation`), and `Candidates to review` |
| `due [--days 14]` | Reviews, outcome measurements and waivers coming due |

Broken or draft files are skipped with a warning; they never stop you reading other records.

## Work on a task

| Command | Does |
|---|---|
| `new TYPE "Title" [--owns PATH ...] [--depends-on ID ...]` | New record with the next sequential ID (`TASK-001-title.md`), from the template; `--owns` and `--depends-on` pre-fill task fields |
| `ready [TASK-ID ...] [--all] [--slots N]` | Check one task, a request-scoped list of tasks, or all open tasks; shows active, parallel-ready waves (start checks approval), overlapping `owns:`, and blocked tasks (including stale prerequisites) |
| `brief TASK-ID --role engineer\|verifier [--max-chars N]` | Generate a self-contained assignment with scope, context and model guidance. In local mode `brief TASK-ID --role verifier` records a marker; `observe` on a Verifier criterion requires it at the same `--revision` (re-run `brief` after any fix; `start --restart` clears it), and a stale `--revision` error names the files changed since that brief. |
| `check-scope TASK-ID [--files PATH ...] [--base REF]` | Verify changed files stay within the task's `owns:` patterns |
| `integrate SOURCE --task TASK-ID [--staged\|--direct] [--no-merge] [--commit]` | Check `owns:` scope and integrate a Git worktree/branch (into a run-owned `chimera/integrate-<run>` worktree for multi-task waves, or direct squash for a single task) or copy a non-Git staging directory atomically |
| `land [--commit] [--keep-worktrees] [--abort]` | Land the staged `chimera/integrate-<run>` worktree onto the primary checkout (squashed by default, or `--commit` to fast-forward), preserving unrelated uncommitted user edits, blocking ignored-file overwrites, and auto-retiring clean merged run worktrees (`--abort` safely discards a staged run without touching main or worker worktrees) |
| `claim TASK-ID` | Set `claimed_by` to you (`CHIMERA_PRINCIPAL`) and status `active` |
| `check TASK-ID [TASK-ID ...]` | Preview the selected started tasks. Naming the entire local plan also runs integration. No acceptance. Protected GitHub workflows keep the single-task Git preview. |
| `status TASK-ID --handoff` | Current local request, evidence location, remaining action and review state |
| `status [TASK-ID]` | Run board with no ID; with an ID, freshness, revision tag, and changed fingerprints |
| `move TASK-ID STATE` | Change status locally |
| `validate` | Structure of all records (including `paths:` warnings on blanket `*`/`**` rules) |
| `doctor` | Read-only check of policy, canonical skill, records, checks, agent bridges, and `.gitignore` |

## Optional GitHub gate

```
python3 .chimera/chimera.py gate --platform local --base main     # preview on your machine
python3 .chimera/chimera.py gate --platform github --report r.json # in protected CI only
```

Locally, `CHIMERA_PRINCIPAL=builder-bot CHIMERA_SIMULATED_APPROVALS=verifier-bot` previews what the real gate will need. The output always says PROVISIONAL there. `--no-checks` evaluates authority, lifecycle, drift, and approvals without executing candidate code; `--checks-only` runs only the trusted base policy and task checks (used in a separate tokenless CI job in `integrations/github/chimera-gate.yml`).

`codeowners` prints a CODEOWNERS file from the authority classes in `chimera.yml`, as a second layer of protection on the platform.

## chimera.yml

The protected policy. Key sections: `principals` (login → kind, roles), `authority` (path classes → role), `contract_role`, `acceptance` (per mode: `reviews`, `human_role`, `author_may_fill` for solo work), `acceptance_tests`, `artifacts.exclude`, `environment` (lockfiles and tool versions), `checks` (`command` argv, or `builtin`/`against`; timeout, retries, env allowlist), `always` (checks run on every change), `waivers` (check, reason, approved_by, expires), `context.max_chars`.

Local tests run in order unless the project marks adjacent independent commands with `parallel_safe: true`. The top-level `check_workers` limit defaults to 4. Set it to 1 for serial execution. Use isolated inputs and outputs. Keep shared databases, builds and their consumers, graphics and timing checks serial. Count workers inside each test runner when setting the limit. No extra agents are needed.

Group progress by request. A draft or prepared brief does not mean work started. For planned work, report the full request verdict, including any pending review, even when individual tasks passed.
