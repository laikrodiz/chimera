# Storage and cleanup in Chimera 2.10

Chimera can retire a temporary project copy after the work is safe in the main project. A Python check makes that decision. There is no background job, scheduled scan or extra AI agent.

## What goes away

| Material | When Chimera can remove it |
|---|---|
| An Engineer copy created by 2.10 | After collection, all required reviews and verification of the **whole request**. The worker edits must still match both the verified files and the main project. |
| Managed temporary builds, captures and test diagnostics | After successful verification of the associated work. Failed checks and pending reviews keep the files. |
| Managed local release builds | After you mark a newer build successful. Chimera keeps the two latest successful builds, unfinished builds and protected copies. |
| Older, canceled or superseded Engineer copies | Only after a cleanup preview, your confirmation and verification of a private recovery ZIP. Unresolved copies stay in place. |

Chimera keeps project records, regression originals, verification evidence, recovery files and backups. This cleanup path leaves Git worktrees alone.

## Preview an existing project

Install the shared skills from the full 2.10 package with `python3 tools/chimera.py update --install`. Open a new chat in the local project. Enter **`/chimera-clean`** yourself, or select **`$chimera-clean`** in a client with a skill selector. The shared tool can inspect older local projects before you upgrade their checkers. To enable automatic retirement of new copies, [upgrade the project checker](getting-started.md#upgrade-an-existing-project) to 2.10.

1. Review the paths, sizes, planned recovery ZIPs and reasons for keeping other copies. Sizes are file lengths. Compression and shared disk blocks affect the amount of space you can actually recover.
2. Reply **Yes** to the question in that chat to apply the preview, or **No** to cancel. Ask for a preview only if you just want the report.
3. If the selected files change, get a fresh preview. An answer can apply only once. The agent identifies the human reply. The checker validates the preview and cannot authenticate the sender independently.

Use `python3 .chimera/chimera.py doctor --storage` for a read-only inventory of private storage. The `clean` command previews eligible copies. Neither command scans arbitrary project folders for things to delete.

## Put temporary files in the right place

Run the following commands in the main project. The tool prints a directory. Point your build or test tool at that directory. Keep source files, session data, required evidence and permanent release artifacts elsewhere.

| Work | Command |
|---|---|
| A small direct edit | `python3 .chimera/chimera.py scratch` |
| An active planned task | `python3 .chimera/chimera.py scratch TASK-001` |
| A disposable local release build | `python3 .chimera/chimera.py scratch --release v12` |
| Mark that build successful after delivery | `python3 .chimera/chimera.py scratch --released v12` |

Use a unique release name. Only a successful delivery should advance release retention. An Engineer uses `.chimera/local/scratch/` **inside its own copy**. The Lead runs all workflow commands in the main project. Stop workers before collection.

**Existing tools keep their current output settings.** If a tool writes to a project folder such as `output/`, `dist/` or `node_modules/`, Chimera leaves that folder alone. Configure the tool to use managed storage for disposable output. Keep a project-specific policy for old files outside it.

## Protect a live preview

Put a file named `.keep` in the directory before starting a preview. Remove the marker only after the preview stops. Use the same marker to keep a copy for investigation. The next eligible verification, release or approved cleanup can reconsider the directory.

The checker looks for open files, working directories and process arguments on macOS and Linux. A process can use a path without keeping an open file or naming the directory in its arguments. Always pin live previews. When process inspection is unavailable, the checker keeps the copies. Other reasons for keeping a copy include links, unsupported file metadata, registered evidence, Git tracking and checked document links. Review any warnings about a retained copy.

## Recover a worker edit

Approved cleanup writes recovery ZIPs under `.chimera/local/recovery/` and checks their contents before removing the copies. **Keep the ZIPs private.** They can contain unpublished drafts and ignored files.

Each ZIP saves worker edits, added files and inputs that no longer match the project. It omits unchanged files still available in the main project. It records directory entries and file modes. Keep a separate backup of the full project.

1. Extract the ZIP into a new, empty private folder.
2. Read `CHIMERA-RECOVERY.json`. Check the source, paths, hashes, permissions and removed paths. Some extractors ignore stored permissions.
3. Compare the extracted files with the current project. Restore only the edits you need. Never apply the list of removed paths automatically.

If cleanup stops, keep the remaining copies and any ZIPs. Inspect both before requesting another preview. A storage warning cannot turn a failed check into a pass.

[Test results and limits](validation210.md)
