# Commands

Run from the project root: `python3 tools/chimera.py <command>`. Exit codes: 0 ok, 1 blocked or failed, 2 usage or incomplete context.

## Start a project

`init --kind software|document|process|research|general` starts a local project and writes agent bridge files (`AGENTS.md`, `CLAUDE.md`, `.claude/skills/chimera/SKILL.md`). When invoked from an external or global Chimera install, `init --kind` also copies `tools/chimera.py`, `engine/chimera_engine/`, and the canonical skill files automatically unless `--no-bootstrap` is passed (use `--bootstrap` to request copying explicitly). Add `--workflow github` for the protected-branch workflow. The legacy `--solo LOGIN` configures GitHub identities. On an existing project, run `init --bridges` to add missing agent bridge files, or run `python3 /path/to/newer/chimera/tools/chimera.py --root . init --upgrade` to upgrade `tools/chimera.py`, `engine/chimera_engine/`, and bundled skill files safely without modifying `chimera.yml`, `PROJECT.md`, `tasks/`, `knowledge/`, or custom project-added templates (repeating `--upgrade` is safe). Replacing an existing `chimera.yml` requires `--force`. Run `doctor` at any time for a read-only check of `chimera.yml`, canonical skill entry, records, checks, agent bridges, and `.gitignore`.

## Local completion

| Command | Behavior |
|---|---|
| `start T-ID` | Save the original requirements, applicable record text, required check definitions and existing acceptance-test fingerprints. Mark the task active. Repeating `start` preserves the original. |
| `start --restart T-ID --reason "..."` | Archive the prior baseline, save a fresh one, and record the reason and diff permanently in all subsequent finish reports. Use only for legitimate check, test, or contract fixes. |
| `finish` | Run direct project-wide checks against working files only. Never marks a pending task accepted; prints pending tasks as a note. |
| `finish T-ID` | Rerun project checks (once per check), original automated criteria, known-defect checks and added criteria. Check manual observations, component/process drift, and file coverage. Mark a verified task accepted. |
| `observe T-ID AC-ID pass "observation" [--by NAME]` | Record an actual observation for a manual criterion with timestamp and observer attribution. Use `fail` for an observed failure. State who performed the trial and what happened. |
| `status T-ID` | Show the last local finish result and whether its inputs changed. |

Configure real project commands under `always`. A `command` check covers only the paths declared in `covers: [...]` (use `covers: ["*"]` when a project-wide suite intentionally covers all files); a command without `covers` verifies its own criterion without claiming coverage over unrelated changed files. File-based checks cover only the exact files they actually matched. Manual observations verify their criterion and cover their declared `evidence` and optional `covers` paths, never arbitrary unrelated files. With Git, direct completion checks changed paths, including new files. Without Git history, direct completion conservatively checks coverage for all present project files. For an exact before-and-after comparison, use a named task.

Add criteria and test files as needed. Keep the saved criteria, their source records, governing rules and original acceptance tests intact while completing that task. For an intentional change to the original requirements, open a new task or run `start --restart T-ID --reason "..."`. Record observations after writing the evidence files. Repeat an observation if deliverables, governing rules, or evidence files change (editing excluded docs or reconciling a component record does not invalidate an observation). Moving a local task to `delivered` requires a fresh `VERIFIED` finish and `delivery.ref`.

Local state is stored in `.chimera/local/work/`. The finish report includes tested criteria and evidence gaps. A saved report documents one run. Run finish again after further changes. Files ignored by Git are outside the default artifact set.

## Find and read

| Command | Does |
|---|---|
| `context T-ID` | Everything the task needs, grouped by relationship type; fails if mandatory content is missing or too large |
| `show ID [--section Heading]` | One record or one section |
| `list [--type task] [--all]` | Current records (finished and superseded hidden unless `--all`) |
| `search "words" [--all]` | Text search for discovery |
| `history ID` | Decision lineage |
| `impact ID` / `impact --path FILE` | Records that may be affected |
| `due [--days 14]` | Reviews, outcome measurements and waivers coming due |

Broken or draft files are skipped with a warning; they never stop you reading other records.

## Work on a task

| Command | Does |
|---|---|
| `new task "Title"` | New record with the next sequential ID (`TASK-001-title.md`), from the template |
| `ready [TASK-ID] [--all]` | Check one task's readiness, or list active, parallel-ready, overlapping, and blocked tasks |
| `brief TASK-ID --role scout\|engineer\|maintainer\|verifier` | Generate a self-contained subagent brief with role boundaries, model profile, and context |
| `check-scope TASK-ID [--files PATH ...] [--base REF]` | Verify changed files stay within the task's `owns:` patterns |
| `integrate SOURCE --task TASK-ID [--no-merge] [--commit]` | Check `owns:` scope and integrate a Git worktree/branch (or non-Git staging folder) safely |
| `claim TASK-ID` | Set `claimed_by` to you (`CHIMERA_PRINCIPAL`) and status `active` |
| `check TASK-ID` | Run the task's checks locally (Git-based provisional preview with four fingerprints; in local mode prefer `finish TASK-ID`) |
| `status TASK-ID` | Is the last local run still fresh? If not, which fingerprint changed and why |
| `move TASK-ID STATE` | Change status locally |
| `validate` | Structure of all records |
| `doctor` | Read-only check of policy, canonical skill, records, checks, agent bridges, and `.gitignore` |

## Optional GitHub gate

```
python3 tools/chimera.py gate --platform local --base main     # preview on your machine
python3 tools/chimera.py gate --platform github --report r.json # in protected CI only
```

Locally, `CHIMERA_PRINCIPAL=builder-bot CHIMERA_SIMULATED_APPROVALS=verifier-bot` previews what the real gate will need. The output always says PROVISIONAL there. `--no-checks` evaluates authority, lifecycle, drift, and approvals without executing candidate code; `--checks-only` runs only the trusted base policy and task checks (used in a separate tokenless CI job in `integrations/github/chimera-gate.yml`).

`codeowners` prints a CODEOWNERS file from the authority classes in `chimera.yml`, as a second layer of protection on the platform.

## chimera.yml

The protected policy. Key sections: `principals` (login → kind, roles), `authority` (path classes → role), `contract_role`, `acceptance` (per mode: `reviews`, `human_role`, `author_may_fill` for solo work), `acceptance_tests`, `artifacts.exclude`, `environment` (lockfiles and tool versions), `checks` (`command` argv, or `builtin`/`against`; timeout, retries, env allowlist), `always` (checks run on every change), `waivers` (check, reason, approved_by, expires), `context.max_chars`.
