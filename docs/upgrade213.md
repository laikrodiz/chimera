# Collecting work and recovering space in Chimera 2.13

Chimera can collect several independent assignments in one command. It still checks each change in a temporary copy and again after it enters the main project. This catches failures that another change could hide. The verification rules and review settings stay the same.

## Collect stopped workers

Run commands in the main project. Use the existing installation and a single workspace for each assignment. If different workers finish at different times, collect each as soon as it stops. Never wait for the rest to finish.

```sh
python3 .chimera/chimera.py collect TASK-001 TASK-002
```

- Supply active, prepared workers from one plan with separate files and no dependencies on each other. Stop their test processes first.
- Chimera applies the assignments in order. If a check fails, it stops before the next assignment. Earlier successful changes stay in place. A failure in the main project can leave the failing assignment installed. Inspect its evidence before correcting it.
- A group that completes the set runs the combined verification. Follow any pending review instruction. After result approval use `finish` with the full list. Only `REQUEST VERIFIED` confirms the request.
- Single-assignment `collect TASK-001` still works. If tasks remain, keep working on those tasks. A completed prerequisite can unlock the next worker immediately.

## Recover after interruption

Use `status TASK-001 --handoff`. If collection stopped during installation, run `collect TASK-001` again. The engine checks its saved installation record against the worker, the plan, the original inputs and the installed files.

If the patch is already in place, the engine can finish without copying it again. A changed environment or another worker's edits trigger fresh staging checks. If nothing was installed, the engine stages the work again. If the patch is partial, changed or uncertain, it preserves both copies and blocks completion. Inspect the files and reconcile them with the approved work. Do not edit the private records or force a verification pass.

## Where disk space goes

Use [managed scratch](upgrade210.md#put-temporary-files-in-the-right-place) for disposable logs, captures and builds. Pin a live preview with `.keep` before launch. Keep evidence, source files, session data and backups outside scratch.

After the whole request verifies, Chimera can remove its collected copies. If a process has a copy open, Chimera keeps it. The next successful verification or dispatch can retry up to eight pending retirements in one process inspection. This does not run extra tests. There is no background job. Use `doctor --storage` for a read-only inventory.

If a file changes during a hold, Chimera stops automatic cleanup of the disputed copy. Even a growing log can trigger this protection. A disputed scratch slot cannot be silently reused. Inspect its contents before starting [`/chimera-clean`](upgrade210.md#preview-an-existing-project). The preview identifies held scratch. If you confirm removal, the tool saves and checks a private recovery ZIP containing all its files. Protected copies, unregistered output and live previews stay in place. Recovery files can contain private information.

## Git worktrees

The host or person who created a worker checkout manages its lifetime. Both `land` and `land --abort` keep those checkouts. A shared repository or a clean Git status alone does not establish ownership. Chimera can retire only its own verified, idle integration checkout. Ignored files, active use, Git locks, changed ownership and failed inspections can prevent retirement. Use `land --keep-worktrees` to keep that checkout too.

After a squash, Chimera keeps the integration branch if its commits are not reachable from the destination branch. This preserves detached work. Use `git worktree list`, `status` and `.chimera/local/retained-worktrees.json` to locate remaining checkouts. Stop writers before landing. Inspection cannot prevent another process from starting a write after the final check.

## Upgrade

Follow the [project upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish pending work first. Older copies without ownership evidence stay protected. Upgrading does not sweep previous workspaces, host checkouts or ordinary output folders.

See the [2.13 validation report](validation213.md) for the tests, storage measurements and model trials.
