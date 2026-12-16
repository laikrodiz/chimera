# Chimera 2.0 for existing projects

This source version follows 1.9.0. The examples below use the local workflow. Protected GitHub reviews still use the project's protected policy and authenticated approvals.

## Upgrade a project

Finish open work first. Keep a copy of the project and its private evidence. From the project root, use the new source checkout or the extracted package.

```sh
python3 /path/to/chimera/tools/chimera.py --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Expect `2.0.0`. The upgrade preserves the project configuration and knowledge records. Check the warnings before starting work. A runtime change can invalidate earlier evidence. Old plans retain their original review scope. Recheck the plan and repeat required verification after an upgrade. A successful combined finish with the 2.0 engine writes a completion receipt. Older completions need a fresh finish to display the full verdict in a handoff.

## Keep the component map current

`doctor` reports active component patterns with no files. If a software project already has components, it also compares their paths with files covered by project checks. This estimate excludes tests and skips universal wildcards. It can include assets and supporting documents.

To require mappings for changed files, add a list to the existing `coverage` section in `chimera.yml`. Preserve the other settings.

```yaml
coverage:
  code_requires_command_check: true
  component_paths: ["src/**"]
```

Local `finish` checks current files in those paths for active component records. Without a Git baseline, direct checks inspect all present files. Update the record's `paths` and description when a component moves. For a planned change, a reason for unchanged prose cannot remove the last mapping from a changed file that still exists. Unchanged legacy gaps can be fixed separately.

## Match risk to the work

A policy may apply across a product while one part requires extra checks. For example, the following fields in an active policy apply privacy requirements across all source files and add authorization checks for accounts.

```yaml
paths: ["src/**"]
risks: [privacy]
risk_paths:
  security: ["src/accounts/**"]
```

Each affected task needs its own evidence on criteria that cite request lines. Here an account task must be rigorous and demonstrate allowed access, denied access and privacy exclusions. A display task needs privacy evidence. Both stay in the same combined review. Broad ownership patterns can trigger several risks. Explicit request routes such as `--also security` still apply across the request.

Use `security`, `migration`, `privacy`, `secrets` or `dependency` in `risk_paths`. Give the record `paths` or global scope. Existing `risks` remain in force. Only change them with authority to change the policy. A path filter cannot detect every risk in the behavior itself.

## Preserve history

- Reuse the proposal ID when the outcome still fits. Link partial work with `related_to: [TASK-010]`. The proposal stays open.
- To replace the entire unplanned proposal, put `supersedes: [TASK-010]` on its replacements. Update open dependencies first. A valid local plan marks the old task canceled. If an earlier plan already locked the request, use `amend`.
- For a replacement rule, copy the requirements and scope that still apply. Add `supersedes: [RULE-001]` to the new rule. Activate it now or set `effective_from`. References follow the effective rule. The original stays in history. A date or a sentence in the body alone cannot establish the link.
- Run `history ID` for the chain. Run `list --all` to see older records.

## Resume in a fresh session

At a completed milestone, give the next Lead one task ID and the same working directory. Keep `.chimera/local/` available. A new clone alone does not include that private state.

```sh
python3 .chimera/chimera.py status TASK-011 --handoff
```

The summary shows the request, task states, record IDs, evidence location and next action. Check the full request and current files before acting. A pending result review and a pending final combined check are separate states. The handoff reads current evidence. It cannot grant approval or open a new chat. The host or user controls session changes.

## When result approval carries over

For new local plans, Chimera can ignore unrelated task records and excluded text reports under `evidence/` with extensions `.md`, `.txt`, `.csv` or `.json`. Linked work, owned files, declared check inputs, tests, environment files and manual evidence remain in scope. Other files stay in scope by default. Keep all check and trial inputs explicit. Chimera cannot infer hidden reads by arbitrary commands.

If a combined check covers a deployment report, editing that report still requires review. If the check actually tests only implementation behavior, correct its declared coverage before planning. Give release verification its own check for the report. Never remove a real input to retain approval.

