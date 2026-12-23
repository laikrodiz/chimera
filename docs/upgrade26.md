# Chimera 2.6

Incremental amendments let the Lead correct a recorded local request while preserving existing work. You can revise several requirements, extend an outcome or add an independent task. A defect against an unchanged requirement is still a repair. Keep approved instructions for a future edition separate from the current plan.

## Upgrade

Use a separate copy of the 2.6.0 source package. Complete pending work on your current version first. Back up the project and its private evidence. The installer continues to defer upgrades during active work. From the project root, check the version and preview the upgrade.

```sh
PACKAGE="/path/to/chimera"
python3 "$PACKAGE/tools/chimera.py" --version
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
```

Read any findings. Preserve custom guidance. When the preview is correct, apply the upgrade.

```sh
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py doctor
```

Load the new project skill in a fresh session. The installer keeps owner files, task IDs and project settings. No additional service or hook is required. The protected GitHub workflow does not use this command.

When you amend a request that was verified before the last managed upgrade, the engine compares the old and new checker files with the installation manifest and the backup in `.chimera/local/upgrade.previous.zip`. It reopens affected tasks for fresh checks. Original work files and their before-work snapshots stay intact. If the backup is unavailable, the request spans several upgrades or the installed checker has unrecognized edits, the engine can refuse the amendment. Preserve the old evidence and use a separate follow-up request if the original installation cannot be matched.

## Preview a correction

Read `status TASK-001 --handoff` and the full plan it identifies. In this example the first task owns the playlist page. The second owns the download. The user replaces line 2. The project already defines a check named `sorted-export`.

```sh
python3 .chimera/chimera.py amend TASK-001 --submit --supersede 2 --reason "Owner changed download order" --dry-run <<'PLAN'
request: |
  Sort the download by title. Keep all duplicates.
tasks:
  - id: TASK-002
    outcome: Download every song title in alphabetical order
    expect: Titles are sorted and repeats survive
    check: sorted-export
PLAN
```

Each `--supersede N` replaces one existing line in place. If you give several line numbers, the correction must supply a replacement for each in the same order. Additional lines append. Other line numbers remain stable. Supply only changed tasks. For multiple criteria, identify the ones that change by ID. Leave unrelated criteria out of the submission.

For an additional independent outcome, append a request line and include a [new task without an ID](../.agents/skills/chimera/references/cli.md#submit-tasks). Map it to the new line. Supply a combined check with `--integration` when the request grows to several tasks. Use exact task IDs for existing dependencies.

| Preview | Lead action |
|---|---|
| Revise | Pause the assigned Engineer. Check the revised outcome, requirements and evidence. |
| Recheck | Pause the assigned Engineer. Check what depends on the revision, including shared files and interfaces. |
| Keep | Preserve the task and its current evidence. An independent Engineer can continue in an isolated copy. |
| Add | Start the new task after its prerequisites and any required review. |

The engine follows declared dependencies, linked tasks, overlapping paths and evidence, check coverage, shared resources and governing records. A task whose saved result is already stale needs a recheck. The Lead must also trace connections absent from the records. Declare the connection or include the affected acceptance criteria. If the scope is uncertain, expand verification before relying on old evidence.

## Apply and verify

1. Stop affected workers. Resolve any pending Git integration for this plan. Repeat the preview command without `--dry-run`. The engine recalculates the impact before writing.
2. Check the changed lines and the task records. The request keeps its history. Deliverables stay in place. Task filenames stay stable even if the title changes. The engine preserves the original before-work file snapshots.
3. If plan review is required, give a fresh Verifier the original request and correction. Wait for approval before changing affected files or collecting workers. Started tasks remain started. Start new or unstarted work in dependency order.
4. Update affected descriptions. Keep the approved exceptions, limits and rationale. If a description is still accurate, record the reason with `reconcile`. Keep original governing records and link a successor when a requirement changes.
5. Check the revised behavior. Repeat affected manual observations. Run `finish` with **every task ID**. The combined check and required result review still apply. After required approval, run the full finish again.

The old request receipt, reviews, task snapshots and retired worker copies are archived under `.chimera/local/amendments/`. The command prints the archive path. Inspect retired copies before reusing edits. Uncollected edits remain private. Chimera never applies them to the revised task automatically.

## When verification expands

- A changed governing record can reopen other tasks. It requires fresh independent review. Earlier risks and proof requirements stay attached. Editing a frozen source in place can block the amendment.
- An existing changed test blocks the command. If the owner authorized that test correction, pass `--revise-test PATH` for each edited test. This triggers a full recheck and independent review. Keep existing check definitions stable. Prefer new named checks.
- A changed combined check or a new request-wide risk can require a recheck of all members. Earlier approvals never authorize the new request.
- To restructure ownership, remove a task, or replace the entire plan, use the [full replacement procedure](../.agents/skills/chimera/references/cli.md#amend-a-request). Start separate work for already delivered changes. An amendment cannot create missing original files for a regression test.

The preview runs no project checks. It cannot establish that the revised product works. Only a fresh full verification establishes completion.
