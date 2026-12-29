# Planning and recovery in Chimera 2.20

Use the [normal upgrade procedure](getting-started.md#upgrade-an-existing-project). Finish active work with its existing engine first. No command, review mode, user setting or service was added. The protected GitHub workflow is unchanged.

## Preserve the request

Keep the original wording, including exclusions, repeated sentences and blank lines. Number nonblank lines for acceptance criteria. The local plan keeps the original formatting when it differs from the numbered text. Replanning with different blank lines retains the first version. Change scope through an amendment.

For multiple independently useful outcomes, each task needs its own request line or a distinct, effective feature or process. The wider exception for shared lines in a multi-line request requires an independent review, even when automatic review is off. Cite the distinct record on a criterion with its own check and request lines. Retain the separate software commands, combined check and any required reviews. Existing one-line plans and single-task repairs retain their existing rules. Reviewers judge the meaning of the split and reject cosmetic tasks and unused tests.

## Start independent work together

Define each interface and assign disjoint writes. If a task needs verified output from another task or they share writes, keep `depends_on`. Run the necessary prerequisite check before starting its consumer. An integration test alone creates no ordering requirement. Use `check` for focused feedback when it changes the next edit. Run a combined `finish` on the complete candidate. The reviewer examines real results. After approval, complete the required refresh. Stop at `REQUEST VERIFIED`.

## Recover an interrupted verification

A local planned finish suspends the old receipt before starting checks. The engine saves the unfinished scope and observed failures in a temporary private record. Delivery and result review wait for current evidence. If the run stops, continue with `finish` for all affected tasks. If all tasks have started, give all their IDs. If a prerequisite stopped before its consumer could start, repeat the failed prerequisite group first. A successful prerequisite can unlock development. Only the combined finish restores the whole-request receipt.

Recovery ignores old positive check results. A recorded failure changes the reviewed evidence. An earlier approval cannot cover another failure of the same check. A clean interruption with unchanged evidence can keep its independent decision after successful remeasurement. A damaged marker requires conservative recovery. If an external effect may have occurred, inspect the target before retrying anything. Never repeat an external action merely to get a receipt.

The local process can record only observations it receives. A process kill between a check exiting and the engine recording that result can leave an unknown outcome. Recheck it. Local files are trusted. Serialization of concurrent finish and delivery commands uses POSIX file locks. Use one writer on other systems. Recovery is not a power-loss or distributed transaction guarantee.

## Select project checks

The source project now reuses six more fixture checks after testing them in isolated snapshots. Existing projects keep their check settings. A snapshot is an explicit declaration of inputs. Use it only when each input, executable and relevant environment value is accounted for. A changed input invalidates the corresponding evidence. Live, timed, uncertain and independently sampled checks remain fresh. Project health, packaging and installed integration checks run each time they are required. No command is automatically relabeled. An unchanged chat handoff alone needs no repeat.

See [the measurements and limitations](validation220.md).
