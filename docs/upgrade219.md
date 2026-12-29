# Planning local verification in Chimera 2.19

Use the [normal upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish active work first. No command, approval, role or project setting was added. Existing Boolean settings stay in place. The protected GitHub workflow is unchanged.

## Before upgrading a project with snapshot checks

Check how each command reaches its inputs. A `snapshot` check declares that the command reads only the selected copy and its declared runtime. It is not a sandbox. If a script uses an absolute path back into the project, an editable installation, or another undeclared way to read generated files, **remove its snapshot and set `reusable: false` before relying on its results**. A change to an unrelated build output will no longer force such a check to run again. Keep live, timed, externally dependent or uncertain checks fresh.

A reusable private copy can run before a build. When a later step produces an unrelated file outside that copy, the check can now keep its original result through review. The engine retains the full output dependency when a command passes configured environment variables, uses a project executable or has an ambiguous or project-local search path. It retains overlapping outputs and direct file operands. Ordinary commands still depend on generated outputs. The build, complete result, independent witness and delivery still check their required files. A changed input, missing file or invalid copy must be investigated.

## Designing a check

1. Inspect the scripts and fixtures. Separate predictable calculations from calls that read changing data. Preserve every assertion and a real test of the handoff.
2. Use `reusable: true` only with repeatable results and tracked inputs. Include tool and dependency probes where necessary. A disposable fixture built inside the command may qualify. Declare a small snapshot only when it contains every input.
3. Build once. Declare each generated file in `outputs`. Run the producer before any consumer. Only use `parallel_safe: true` when the work can safely overlap.
4. Use `reusable: false` when a separate verification must repeat an observation. Finish the complete request again after independent result approval. Stop at `REQUEST VERIFIED`. Delivery still needs authorization.

## Reading the review packet

The optional `check_cost` entry counts selected command names that require fresh runs, including sensitivity checks. In a result review, `last_finish_ms` is the elapsed time for the last measured complete local finish or installed collection on the matching file snapshot. `slowest_fresh` contains a check name and its measured milliseconds. A repeated check can appear as `repeat` on matching files or `after_edit` across changed files. These are execution facts. Even with identical files the world outside the project can change.

The summary ignores empty attempts, partial task sets and worker staging. It cannot grant approval or bypass a check. Missing or damaged history can leave only the count. Older records may use a different file fingerprint. Use `status TASK-001 --stats` for the [bounded local history](upgrade218.md#inspect-costs).

The experimental `reusable: review` setting was rejected. An interrupted failed check could leave an older pass eligible for acceptance. Keep the existing two choices. See the [validation report](validation219.md) for the measurements and limits.
