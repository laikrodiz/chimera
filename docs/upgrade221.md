# Start and resume work in Chimera 2.21

Use the [normal upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish active work with its existing engine first. No new settings or record migration are required.

## Resume local work

Run `python3 .chimera/chimera.py status --handoff`. If multiple requests are open, specify the task ID before `--handoff`. Read the full request, its amendments and the governing records. Check the actual files. If the preview says `TRUNCATED`, the remainder is in the indicated plan. A shortened description can omit constraints.

The handoff lists configured checks. It does not execute them or grant permission. Inspect their effects before retrying. A previous pass can require a new observation, a prerequisite or independent review. Follow the indicated step. A verified local result does not authorize delivery.

## Start a change

For a new local task, combine registration and start with `plan ROUTE --submit --start` when the owner authorizes implementation. Independent plan review still blocks the start. Use separate tasks for independent outcomes. Keep the integration check and all applicable routes. For planning only, omit `--start`.

Test the uncertainty that could change the next edit before building dependent work. Once the files are ready, go straight to the combined `finish`. It can name both the checks it ran and those it reused. A restoration finding names the command that actually detected a restored file. Check the scope of any edited script. A reported command cannot establish that every assertion in it is useful.

After result approval, finish the request once. At `REQUEST VERIFIED`, report the result. Inspect the saved evidence for an unresolved fact. If the inputs, risks or instructions change, reassess the affected work.

## Contributing to Chimera

The Lead can run `python3 -B evals/guide_checks.py` from the source root to check guide changes before an expensive trial. The selection is advisory. Read its named failures together. Correct the source and verify the full request through Chimera.

The source runner uses temporary files to retain observations until each worker exits. A failed batch does not cancel the other batches. It prints a sorted report and a compact final index. Save the command output if many failures exceed the local evidence tail. Detailed diagnostics can include test source, so keep secrets out of test code. On POSIX the runner stops a timed-out worker's process group. A process that creates a separate session can escape that group.

For repeat comparisons use the [session procedure](validation221.md#repeat-the-measurement). These contributor tools stay out of the installed skill.
