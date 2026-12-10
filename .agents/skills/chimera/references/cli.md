# Commands

Run from the project root: `python3 .chimera/chimera.py <command>`. Exit codes: 0 ok, 1 blocked or failed, 2 usage or incomplete context.

## Start a project

`init --kind software|document|process|research|general` starts a local project and writes agent bridge files (`AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`). When invoked from an external or global Chimera install, `init --kind` also copies `.chimera/chimera.py`, `.chimera/chimera_engine/`, and the canonical skill files automatically unless `--no-bootstrap` is passed (use `--bootstrap` to request copying explicitly). Add `--workflow github` for the protected-branch workflow. The legacy `--solo LOGIN` configures GitHub identities. On an existing project, run `init --bridges` to add missing agent bridge files, or run `python3 /path/to/newer/chimera/tools/chimera.py --root . init --upgrade` to upgrade `.chimera/chimera.py`, `.chimera/chimera_engine/`, and bundled skill files safely without modifying `chimera.yml`, `PROJECT.md`, `tasks/`, `knowledge/`, or custom project-added templates (repeating `--upgrade` is safe). A pre-1.4 runtime (`engine/chimera_engine/`, `tools/chimera.py`) moves into `.chimera/` during `--upgrade` once every started task has a VERIFIED finish (or is cancelled); `tools/chimera.py` then forwards old commands. New projects keep tasks in `knowledge/tasks/`; an existing top-level `tasks/` folder is still read. Replacing an existing `chimera.yml` requires `--force`. Run `doctor` at any time for a read-only check of `chimera.yml`, canonical skill entry, records, checks, agent bridges, and `.gitignore`.

## Local completion

| Command | Behavior |
|---|---|
| `start T-ID [T-ID ...]` | Save the original requirements, applicable record text (including path-matched rules), required check definitions, and existing acceptance-test fingerprints. Mark each task active; multiple IDs share one snapshot. Repeating `start` preserves the original. Refuses to start while the task or a record it implements still holds template text, and its `Tell the user:` line names governing records the user has not been shown yet. |
| `start --restart T-ID --reason "..."` | Archive the prior baseline, save a fresh one, and record the reason and diff permanently in all subsequent finish reports. Use only for legitimate check, test, or contract fixes. Its `Tell the user:` line states the reason and what changed, and every later `finish` summary repeats the restart count. |
| `finish` | Run direct project-wide checks against working files only. Surfaces active global policies and path-scoped rules (blocking if a hit rule is `critical: true`). Never marks a pending task accepted; prints pending tasks as a note. |
| `finish T-ID [T-ID ...]` | Rerun project checks, original automated criteria, known-defect checks, and added criteria. Check manual observations, component/process/rule drift, and file coverage (scoped to `owns:` when declared). Multiple IDs share one snapshot and deduplicate identical checks. Mark each verified task accepted. Reports a gap when Chimera's own checker or skill files (`.chimera/chimera.py`, `.chimera/chimera_engine/**`, the skill folder) changed during a task that neither it nor an active sibling owns (after a deliberate `init --upgrade`, run `start --restart` with that reason), and notes check scripts written after `start`. |
| `observe T-ID AC-ID pass "observation" [--by NAME] [--revision REV]` | Record an actual observation for a manual criterion with timestamp and observer attribution. Use `fail` for an observed failure. Pass `--revision` (from `brief --role verifier` or `status`) to reject observations recorded against a stale workspace; manual criteria with `role: verifier` **or no `role:`** require `--revision` and an explicit `--by` naming a `verifier`/`reviewer` or a configured verifier principal (rejecting `lead`/`builder`/`engineer` attribution and bare model/harness names); `role: product-owner` (or the policy's human role) is a real person's sign-off and rejects agent, model, and builder names. |
| `status [T-ID]` | With no ID, print the run board (active/ready/blocked tasks, integration branch status, and next action). With an ID, show the last local finish result, current revision tag, and whether inputs changed. |

Configure real project commands under `always`. A `command` check covers only the paths declared in `covers: [...]` (use `covers: ["*"]` when a project-wide suite intentionally covers all files); a command without `covers` verifies its own criterion without claiming coverage over unrelated changed files. File-based checks cover only the exact files they actually matched. Manual observations verify their criterion and cover their declared `evidence` and optional `covers` paths, never arbitrary unrelated files. When a task declares `owns:`, its local evidence, revision hash, and drift checks stay scoped to `owns:` (plus manual `covers`/`evidence` and baseline `acceptance_tests`), while active out-of-owns edits are flagged as `changed outside owns` unless accounted for by an active started sibling (or a finished sibling at its verified hash); cancelling that sibling revokes the exemption. Later edits outside an accepted task's `owns:` leave it current and are verified by direct `finish` or the owning task. With Git, direct completion checks changed paths, including new files. Without Git history, direct completion conservatively checks coverage for all present project files. For an exact before-and-after comparison, use a named task.

Add criteria and test files as needed. Keep the saved criteria, their source records, governing rules, `owns:` patterns, and original acceptance tests intact while completing that task. For an intentional change to the original requirements, open a new task or run `start --restart T-ID --reason "..."`. Record observations after writing the evidence files. Repeat an observation if deliverables, governing rules, or evidence files change (editing excluded docs or reconciling a component record does not invalidate an observation). Moving a local task to `delivered` requires a fresh `VERIFIED` finish and `delivery.ref`.

Local state is stored in `.chimera/local/work/` and `.chimera/local/run.json`. The finish report includes tested criteria, evidence gaps, and targeted hints (such as `security/supply-chain` on lockfile edits or `diagnose/root-cause` on repeated check failures). A saved report documents one run. Run finish again after further changes. Files ignored by Git are outside the default artifact set.

## Find and read

| Command | Does |
|---|---|
| `context T-ID` | Everything the task needs (including path-scoped rules matching `owns:` and selected `component`/`process` paths), grouped by relationship type; fails if mandatory content is missing or too large |
| `show ID [--section Heading]` | One record or one section |
| `list [--type task] [--all]` | Current records (finished and superseded hidden unless `--all`) |
| `search "words" [--all]` | Text search for discovery |
| `history ID` | Decision lineage |
| `impact ID` / `impact --path FILE ...` / `impact --changed [--situation "..."]` | Live mid-task reorientation: prints `Must follow here` (matching rules/policies/decisions), `Reconcile` (`component`/`process` records), `Suggested playbook sections` (from `--situation`), and `Candidates to review` |
| `due [--days 14]` | Reviews, outcome measurements and waivers coming due |

Broken or draft files are skipped with a warning; they never stop you reading other records.

## Work on a task

| Command | Does |
|---|---|
| `new TYPE "Title" [--owns PATH ...] [--depends-on ID ...]` | New record with the next sequential ID (`TASK-001-title.md`), from the template; `--owns` and `--depends-on` pre-fill task fields |
| `ready [TASK-ID ...] [--all] [--slots N]` | Check one task, a request-scoped list of tasks, or all open tasks; shows active, parallel-ready waves (with Lead-builds-directly guidance when only 1 task is ready), overlapping `owns:`, and blocked tasks (including stale prerequisites) |
| `brief [TASK-ID] --role scout\|engineer\|maintainer\|verifier [--question "..."] [--max-chars N]` | Generate a compact, workflow-aware subagent brief with role boundaries, model profile, tested revision (for Verifier), and context. `--role scout` can run without a `TASK-ID` using `--question` In local mode `brief TASK-ID --role verifier` records a marker; `observe` on a Verifier criterion requires it at the same `--revision` (re-run `brief` after any fix; `start --restart` clears it), and a stale `--revision` error names the files changed since that brief. |
| `check-scope TASK-ID [--files PATH ...] [--base REF]` | Verify changed files stay within the task's `owns:` patterns |
| `integrate SOURCE --task TASK-ID [--staged\|--direct] [--no-merge] [--commit]` | Check `owns:` scope and integrate a Git worktree/branch (into a run-owned `chimera/integrate-<run>` worktree for multi-task waves, or direct squash for a single task) or copy a non-Git staging directory atomically |
| `land [--commit] [--keep-worktrees] [--abort]` | Land the staged `chimera/integrate-<run>` worktree onto the primary checkout (squashed by default, or `--commit` to fast-forward), preserving unrelated uncommitted user edits, blocking ignored-file overwrites, and auto-retiring clean merged run worktrees (`--abort` safely discards a staged run without touching main or worker worktrees) |
| `claim TASK-ID` | Set `claimed_by` to you (`CHIMERA_PRINCIPAL`) and status `active` |
| `check TASK-ID` | Run the task's checks locally (Git-based provisional preview with four fingerprints; in local mode prefer `finish TASK-ID`) |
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

`new task`, `start`, `brief --role engineer|verifier`, `observe`, and `finish` end with one `Tell the user:` line built from the saved records (`brief` prints it on stderr so it stays out of the subagent prompt). Relay it to the user in plain words at that milestone.
