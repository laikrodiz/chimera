# Moving a project to Chimera 2.26.1

Upgrade an idle copy first. An installation in your home directory and the checker inside a project have separate versions. Keep the current checker available until its work and deliveries are settled.

## Before the upgrade

1. Run `python3 .chimera/chimera.py --version` and `python3 .chimera/chimera.py doctor` in the project. Finish active work with that version. Stop other writers during the upgrade.
2. Check any approved delivery with `python3 .chimera/chimera.py status TASK-ID --delivery` when the installed version supports it. If the receiver already has the item, confirm the destination and actual bytes. Do not send it again. [Record the handoff](../.agents/skills/chimera/references/deliver.md#release) with the old checker. If it has not been sent, keep the approval and wait for the owner's decision. An upgrade never grants permission to deliver or cancel.
3. Back up the entire project, including the hidden `.chimera/local/` directory, configuration, local edits and records. Keep the backup outside the project. Use a disposable copy for a trial. Respect the project's update policy. Only change `auto`, `notify` or `pinned` settings with the owner's permission.

## Preview and apply

Run the following from the project directory with a trusted, unpacked 2.26.1 source package. Replace the path with the path to that package.

```sh
python3 /path/to/chimera/tools/chimera.py --root . init --upgrade --dry-run
```

If replacing the files would invalidate an eligible delivery, the preview and the actual upgrade stop before writing files. The message names the affected task. An older updater that uses this preview will also defer. The check reads existing evidence without running project checks or configured environment commands. An uncertain runtime can keep an approval on hold. If the installer cannot read task records, related evidence or a folder from the approved product, restore access and repeat the preview. An inaccessible folder can appear empty even when it still contains the approved files. Do not delete the record to force an upgrade. Earlier invalidations, recorded handoffs and canceled work do not by themselves prevent an upgrade. This check cannot restore an approval that was already lost.

Review the proposed files. Resolve pending work and preserve custom edits. If the preview is clean and you have permission to upgrade, run the following.

```sh
python3 /path/to/chimera/tools/chimera.py --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Confirm version `2.26.1`. Repeat the preview. It should propose no additional changes. Compare the project records, private evidence and policy with the backup. A clean preview alone does not clear active work.

**Before the first new plan**, inspect commands in `always` and any other checks that lack a `reusable` setting. Older projects can still need that decision after installation. Keep timed tests, live services and uncertain inputs fresh with `reusable: false`. Use `true` only for repeatable checks with fully tracked inputs. Preserve locked settings and existing choices. [Check settings](../.agents/skills/chimera/references/records.md#checks-in-chimerayml) explain the scope. The installer does not change this policy for you.

## If an upgrade stops

A refusal before writing needs no rollback. If the installer was interrupted during replacement, stop it first. Use the same trusted tool with `--root . init --recover`, inspect the files and run the previous version's `doctor` command. If an upgrade completed and you must go back, preserve any later work separately and restore the complete backup to a separate directory. Do not mix versions of the checker and private records. Do not repeat external actions based on a restored file.

## What to expect

- The checker edits the top-level task status. It reads back the result before issuing a request receipt. If a write stops partway through a group, some tasks can already show acceptance. Follow `status --handoff` to complete recovery. A partial update does not establish a verified request.
- A built-in rule that depends on a task remaining active blocks acceptance before commands launch. This applies to one task, part of a plan and a complete request. Checks that give the same answer after the change can still run. A task's own command can still read its record. Chimera cannot determine whether arbitrary code depends on status. Keep product checks independent of that field.
- A successful command can report a missed target. The measurement then fails. A shared command can pass one requirement and fail another. Inspect each task's evidence for the specific reason. The history counts actual launches. Earlier history is not rewritten.

See the [validation report](validation2261.md) for what was tested and what remains project-specific.
