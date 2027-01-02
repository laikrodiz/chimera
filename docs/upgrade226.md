# Upgrading to Chimera 2.26

Finish active work with its existing checker. Follow the [upgrade procedure](getting-started.md#upgrade-an-existing-project) for the shared skill and the project. Keep the project's policy and earlier evidence. A different checker or policy can invalidate a review. Never copy a decision to a different revision.

## What changes in every upgraded project

- Combined requests can run built-in documentation checks over task records when the answer cannot change as tasks become accepted. A valid link check can pass. A broken link still fails. A rule that depends on a changing status still blocks before launch. A command that names a changing peer record must wait for that peer or use evidence independent of task status.
- Updating a task status keeps inline and indented comments and preserves LF and CRLF line endings. The review uses the same update rule. A status change should not trigger another pass because the file was reformatted.
- The existing read-only command `python3 .chimera/chimera.py status TASK-ID --stats` includes `repeat`. Use it when investigating slow work. It does not launch checks or change acceptance.

The summary reports the command with the most measured repeat time in the retained history. Each extra finish or collection on the same recorded revision and task set can contribute one run for that command. It adds these repeat costs across matching groups. It considers fresh runs marked `reuse_disabled`. It excludes previews, retries inside a single check, prior passes reused without execution and required defect trials.

`runs` counts extra runs. `ms` is their recorded command time in milliseconds. Concurrent times can overlap. `changed` indicates a different check verdict between matching runs. Even if both pass, the service or input values may have changed. A null result means no qualifying repeat was found. Check `partial` before drawing conclusions. A history file can never grant approval.

## What changes only in Chimera's own project

Six existing acceptance suites can run concurrently in separate file copies and reuse a matching pass. This does not change the default for an application or reclassify any existing command. Keep live, timed, uncertain and independent samples fresh. Separate an expensive computation from a current observation only if the observation still tests what the receiver actually does with the product output.

To qualify a check, identify the code, helpers, fixtures, configuration and runtime it needs. Test it in a clean copy. Remove an input or break a helper and check that the test detects the defect. Confirm recovery after repair. Verify that an unchanged result survives review without another launch. File copies do not isolate the network, home directory or operating system. See [check settings](../.agents/skills/chimera/references/records.md#checks-in-chimerayml).

Use `finish` for the whole ready request. After required result review, run it once to complete the decision. Preserve new useful cases as project tests. At `REQUEST VERIFIED`, report the result or perform only the delivery the owner authorized. A manual shell invocation outside Chimera remains under the agent's control.

For a performance claim, define comparable conditions, the required change and an independent output reference before measurement. Retain unfavorable samples. The checker validates a declared comparison. It cannot infer an omitted promise or prevent a scorer from selecting a lucky sample. See the [validation report](validation226.md).
