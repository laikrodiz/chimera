# Chimera 2.2

This package includes the delivery and upgrade fixes from 2.0.1, the update controls from 2.1 and the project maintenance tools from 2.2. It keeps the existing Lead, Engineer and Verifier roles. Planning, approval and combined testing still use the local task records.

## Install from a package

Use Python 3.10 or later with the package requirements installed. Unpack the ZIP. Run these commands from the project directory with the path to the unpacked package.

```sh
PACKAGE="/absolute/path/to/chimera"
python3 "$PACKAGE/tools/chimera.py" --root . doctor
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

For a new project, use `init --kind software` instead of the upgrade steps. The other kinds are `document`, `research`, `process` and `general`. For an older project, read the [2.0 migration notes](upgrade20.md) first.

To install the shared skill from the extracted package, run `python3 "$PACKAGE/tools/chimera.py" update --install`. This updates `~/.agents/skills/chimera`. Existing provider links that use that folder will see the same version. Other copies and running sessions do not switch automatically. Keep each project's own installation in Git, including `.chimera/install.json`. Keep `.chimera/local/` private.

## Choose an update policy

`python3 .chimera/chimera.py update` reports local information. Use `update --mode MODE` to set the workstation policy.

| Mode | Behavior |
|---|---|
| `pinned` | Skip remote checks and automatic upgrades. |
| `notify` | Announce a new stable version once. This was the default through 2.8.1. |
| `auto` | Allow compatible updates from the official release or a newer installed package before new recorded work. This is the default for [new shared installations from 2.9](upgrade29.md#install-and-update). |

Set `updates: pinned` in a project's `chimera.yml` to keep that project fixed. An explicit `init --upgrade` from an external package remains a manual maintenance operation.

- The shared installation or an explicit workstation preference enables automatic checks before `new` and `plan`. An isolated standalone checkout can use `update --check`. The check uses GitHub's published latest release and a daily cache. An unavailable service leaves the project usable. Set `CHIMERA_OFFLINE=1` to suppress automatic checks.
- Use `update --apply` for an eligible update. Automatic updates require a compatible major version. The updater checks the downloaded ZIP against the SHA-256 digest in the release metadata and checks the package version. Enabling this mode means trusting that publisher and release service to supply executable code. Project files cannot opt the workstation into automatic updates.
- Finish open work first. Active tasks, unfinished integrations and pending reviews defer upgrades. The protected GitHub workflow requires manual maintenance. A change to the checker can invalidate previous evidence. Never repeat an external delivery just to refresh a record.
- After an automatic update the requested command runs once in the new runtime. Read the updated skill before continuing. No additional service, provider hook or permanent agent is required.

## Preserve custom work

Preview the upgrade. Chimera recognizes bundled files from supported releases and stores the installed file hashes for later comparison. A modified bundled file stops replacement. Preserve the change in project-owned guidance, restore the matching original and preview again. Keep extra project templates and references. Use `init --bridges` to restore missing agent instructions. Do not use `--force` to repair an installation.

Each upgrade saves the previous contents of changed files before replacement. An error restores those contents. If the process stops abruptly, first confirm the installer has stopped. From the complete extracted package use `python3 "$PACKAGE/tools/chimera.py" --root . init --recover` for the project, or `update --recover` for the shared installation. If a file changed again after the interruption, preserve that edit and resolve the conflict before retrying. Run `doctor` afterward. The latest successful upgrade keeps one recovery ZIP per installation. The shared skill and project are separate installations.

## Keep the project current

Run `doctor` at milestones. Review missing check scripts, open proposals that overlap completed work, missing evidence, obsolete component mappings and unusually broad tasks. The diagnostic checks direct script paths. It cannot infer dependencies hidden in arbitrary commands.

- **Retired tests.** Move a former check definition from `checks` to `archived_checks` only after resolving open references and removing it from current checks, integration and `always`. The archive keeps old definitions readable. It cannot verify current work.
- **Replacement requirements.** Features and policies now support `supersedes` alongside rules and decisions. Replace only a whole requirement of the same kind. Keep explicit authority and scope on the replacement. Use `history ID` to follow the chain. Retain active compatibility requirements.
- **Context size.** Use `related_to` for background and `context_paths` for an indirectly linked decision with a narrow scope. For example, `context_paths: ["src/editor/**"]` limits a standalone editor decision. Direct links, acceptance sources, critical or risky decisions, mandatory dependencies and declared policy scopes still apply. Context overflow remains a visible error.
- **Storage.** Run `doctor --storage` for a read-only inventory of private project data. It counts bytes without opening file contents or following links. Check Engineer copies for uncollected edits. Keep regression originals, review evidence and recovery copies. Cleanup requires separate permission.

## Resume and deliver

Use `status --handoff` to find pending requests or the most recent recorded completion. If multiple requests are open, select one with `status TASK-ID --handoff`. The summary gives the project, version, owner, relevant records, review status and next action. It lists changed paths since verification for tasks with a saved file snapshot. For the other tasks it compares the plan baseline. Use the same private state directory. Older work without a completion receipt can require an explicit ID.

On a combined request, moving one accepted task to delivered no longer invalidates the other task's approval. Establish delivery references before result review. Changes to those references, code, tests or required evidence still trigger verification.
