# Commands

Run from the project root: `python3 .chimera/chimera.py <command>`. Exit codes: 0 ok, 1 blocked or failed, 2 usage or incomplete context.

## Plan a local change

Run `plan ROUTE TASK-ID ... [--also ROUTE] [--integration CHECK] [--review]` with the complete request on standard input. See [local procedure](plan.md#decompose). This command includes the full mandatory task context. Use `context` again after a reset. For example, assign `lines: [1]` and `lines: [2]` to separate task criteria. Then run

```sh
python3 .chimera/chimera.py plan product TASK-001 TASK-002 --integration round-trip <<'REQUEST'
Import measurements.
Export them without personal details.
REQUEST
```

Use `--also privacy` for personal data. Each task needs its own request line. If one short line refers to a specification, each task can instead cite a distinct active feature or process in its criteria. For a software product, register a distinct command check for each task and a combined command check. A shared file requires a dependency order. A passing subset returns `REQUEST PENDING`. Run `finish` with all IDs together to obtain `REQUEST VERIFIED`.

Set `mode: rigorous` for security, migration or incident work. Use `--also` to combine routes. Keep all check definitions stable. The plan is private under `.chimera/local/`. For changed requirements, use [amend](#amend-a-request). Never change scope silently.

Use `status --handoff` to find pending work or the latest completion. Use `status TASK-ID --handoff` for a specific request. Read the full saved request, linked records, files and evidence before acting. The summary can abbreviate text. At a milestone, pass the task ID to the next Lead. A handoff does not start a session, approve a change or authorize release.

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

Keep the previous plan. Stop workers first. Preserve any edits separately and restore the old scoped files before amending. Prepare fresh task records. Use the current request line numbers to identify replaced lines. Keep all other lines in order and append the new lines. Map the resulting lines from 1 in the new criteria. Pipe **only the new message** to `amend OLD-ID NEW-ID ... --reason "what changed" [--supersede N] [--integration CHECK]`. Repeat `--supersede` only for lines explicitly replaced. Use `--also` for added work types. An amendment retains all previous routes and review requirements. It cancels old tasks after validation. Inspect the printed line mapping and repeat review if required. If a result was rejected because a locked test missed the defect, preserve your work separately, restore the planned deliverables, strengthen the existing test, then amend with empty standard input and a reason. The request stays unchanged. The new review includes the earlier findings.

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
| `check TASK-ID` | Run the task's checks locally (Git-based provisional preview with four fingerprints; in local mode prefer `finish TASK-ID`) |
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
