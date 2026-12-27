# Faster local verification in Chimera 2.12

Use the usual [upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish pending work first. Keep the entire private `.chimera/local/` directory in project backups. The upgrade keeps your project settings. Existing plans and reports remain readable.

**Upgrading from 2.11.0?** The Lead now records a reuse decision for each command in a new local plan. If a command has no decision, Chimera names it before saving the plan. Older plans can still run unclassified commands. Those commands run fresh each time. See [how to choose a setting](upgrade211.md#choose-a-command).

## How the engine chooses what to run

The Lead connects tests during planning. When you run `check` or `finish` with several task IDs, Chimera checks the plan and the required inputs. It uses the project settings to schedule the work. No extra agent or command is required.

1. For a final check, resolve known blockers before running commands. A missing manual observation or an uncovered edit can stop the request here.
2. Reuse an eligible passing measurement only while the inputs match. Keep each requirement and its coverage separate.
3. Where safe, run independent task checks together. Use the existing worker limit. Start checks with no timing history or longer previous runs first within an eligible group.
4. If a task check blocks completion before the combined check starts, defer the separate combined check. A required project-wide check still applies. Correct the failure and rerun `finish` with all IDs.
5. Check the current files, environment and saved evidence. Enforce all required reviews. Only `REQUEST VERIFIED` confirms the local request.

An early `check` supplies feedback and cannot approve a task. A separate Verifier still tests the result independently when required. An unchanged repeat groups equivalent results and lists the individual report paths. Failures, warnings, changed evidence and review instructions remain visible.

## Which checks can run together

For each local command the Lead decides whether a result is [reusable](upgrade211.md#choose-a-command). Separately, a new check can specify `parallel_safe: true` if it is safe to run alongside other independent checks. Check wrappers, temporary files, ports, devices and shared state. Leave that setting off when unsure.

- Local checks in one task or one project-wide group retain the [existing scheduling rules](upgrade241.md#choose-independent-checks).
- To move a check ahead of another task's status update, Chimera requires both `reusable: true` and `parallel_safe: true`, with identifiable inputs. The selected tasks must be independent. Their automated checks must qualify together. A dependency, a serial project-wide command, a manual criterion, a built-in task check, a sensitivity test, a declared build output or a bug repair keeps the existing task order.
- A command that reads other tasks' progress or private reports needs `reusable: false`. Commands can read inputs indirectly. The engine cannot infer every dependency. Preserve the order of checks with shared effects.
- `check_workers` limits local check processes. The default is four. Use one for serial execution. These settings do not launch more agents or change the protected GitHub workflow.

## What changes on disk

For a multi-task plan with at least 256 visible file entries, Chimera stores common file paths and hashes under `.chimera/local/baselines/`. Each task keeps its own starting state, including the exact task records it saw. Separate starts can share the same inventory when inputs match. A changed input produces a different inventory. Single-task plans and small starts keep their file maps in `start.json`.

A missing or corrupt inventory blocks verification. Restore the original inventory from a trusted project backup. Do not copy a newer inventory over it. If you have integrations that read private evidence, use the installed engine's `local_work.load` for `start.json` to resolve shared file maps. Keep the matching engine with your backups.

On supported macOS and Linux file systems, isolated copies can share unchanged disk blocks until a file is edited. Each copy remains independently writable. When cloning is unavailable, Chimera copies the bytes. Keep enough free space for ordinary copies. The [existing cleanup protections](upgrade210.md) still apply.

See the [2.12 validation report](validation212.md) for measurements and limits.
