# Setup

## Start a project
With authorization run `python3 "<installed skill folder>/scripts/tools/chimera.py" --root . init --kind KIND`. For source use tools/chimera.py. Choose a [kind](kinds.md). Default local. For [protected branches](guide.md) add --workflow github. Use init --bridges for missing bridges. Configure actual checks. Run doctor.

## Maintenance
Start with doctor. When authorized to configure checks, inspect unclassified commands and their inputs. Set [reusable](records.md#checks-in-chimerayml) to true for deterministic checks with fully tracked inputs, false otherwise. Preserve explicit choices, scheduling and locked checks. Use doctor --storage for inventory. For older copies the user can launch `/chimera-clean`. Never delete work or backups without separate permission. Preserve evidence, backups and worker edits. Check broken proposals, context size, unused controls, outdated mappings and all dependents before moving obsolete definitions to archived_checks.
`update` shows policy. --check queries releases. Set --mode pinned|notify|auto only on request. Respect updates: pinned. For authorized upgrades wait for pending work. Preserve custom files. From the new package run init --upgrade --dry-run then init --upgrade. If either would invalidate a pending approval, stop. Check `status TASK-ID --delivery` in the old copy. Record an actual [handoff](deliver.md#release) there before upgrading. Never resend or mark an unsent item delivered. If interrupted use init --recover after installer stops. Reload and run doctor. Never upgrade during investigation. An upgrade alone does not authorize product or policy edits.

## Optional GitHub gate
[GitHub](guide.md) only. `gate --platform local --base main` previews. Protected jobs run `gate --platform github --report r.json`. codeowners prints ownership rules.

## chimera.yml
See [settings](records.md#checks-in-chimerayml). Only independent commands marked `parallel_safe: true` may overlap. Across tasks, Chimera also requires reusable results and stable inputs. check_workers defaults to 4. Budget nested workers. Use 1 for serial. Isolate input and output. Serialize shared state, build dependencies, graphics and timing.

## Scratch
In main, direct disposable builds, captures and logs to the directory printed by `scratch TASK-ID` (`scratch` for direct work). In Engineer copies use `.chimera/local/scratch/`. Success clears eligible files. Keep proof, sessions and backups elsewhere. Pin live previews with `.keep` before launch. Remove it only after shutdown.

For a reviewed release while others edit the project run `scratch --release NAME --from TASK-ID` before planning. Give the Lead and Verifiers the returned root. Plan the release there, binding the approved artifact and target. Use that root for every check and handoff. If original bytes are missing, supply the matching retained tree via `--source DIR`. Never reconstruct missing bytes by guesswork. Stop if dependencies or shared services cannot be isolated. If contention starts later, verify and review the exact copy before sending. Never switch packages during upload. After recording delivery or cancellation, close the copy and run `scratch --released NAME` in the parent to reclaim it. Uncertain changes stay for inspection.

Use `scratch --release NAME` for a disposable local release build. After successful publication run `scratch --released NAME`. The two most recent successful builds stay. Use a unique name each time.
