# Chimera 2.8

The Lead can prepare a set of independent Engineer assignments in one command. The local checker can run independent project tests together before it copies an Engineer’s work into the main project. This release also includes the [shorter instructions and review changes](upgrade27.md) tested in the 2.7 candidate.

## Prepare a set of Engineers

Use this option after the required plan approval, when the Lead has chosen to delegate. Agree on the interfaces first. Select unstarted tasks from one local plan. Each must have an independent outcome, exclusive files and satisfied dependencies. If you need scheduling advice, run `ready` with the task IDs.

```sh
python3 .chimera/chimera.py wave --prepare TASK-001 TASK-002
```

The command checks the entire selection. It starts the tasks, creates isolated copies and returns one JSON object. The object has an entry for each requested task ID. Each entry contains `name`, `root`, `owns` and the full `brief`. Status and governance notices go to standard error. Keep these records private.

The host assigns each Engineer its own name, folder and brief only after a successful exit. The command does not launch agents. If a selected task is blocked, fix the problem or select a smaller ready set. A required approval cannot be replaced by a readiness check.

If tasks have already started, use the existing `wave` and `brief TASK-ID --role engineer` commands. If preparation stops during copying, no assignment list is published. Inspect the active tasks and any existing copies. Preserve worker edits. Recover missing copies with plain `wave` and generate each brief separately. Avoid duplicate dispatch. For Git history, links or deletions, follow the [Git integration procedure](../.agents/skills/chimera/references/cli.md#work-on-a-task).

## Collect completed work

Run `collect TASK-ID` in the main project for one Engineer at a time. An unrelated Engineer can keep working. If an accepted task unlocks a dependent task, the Lead can prepare the new assignment from the updated project. Do not edit the inputs being checked.

1. Chimera checks ownership and conflicts, then tests the proposed changes in a temporary copy.
2. Within the `always` list, only adjacent independent commands marked `parallel_safe: true` may overlap. The existing `check_workers` limit applies. A built-in or unmarked check separates groups even if that check already ran for the task. Repeated commands in a group run in order.
3. A failing group blocks copying. Other checks in that group can run. Later groups wait. The Lead must resolve changes to the worker or destination before collection can proceed.
4. After the copy, the checker runs fresh checks in the main project. A failure at this stage can leave edits to repair. It cannot grant completion.
5. The Lead checks the whole request with all task IDs. Independent result review, documentation checks and the final rerun still apply.

Keep checks that share a build folder, device, port, store, or timing measurement serial. Use `check_workers: 1` to run checks in sequence. See [check configuration](upgrade241.md#choose-independent-checks). The protected GitHub gate is unchanged.

## Upgrade

Follow the [upgrade procedure](getting-started.md#upgrade-an-existing-project) with the 2.8 package. You can upgrade directly from 2.6. No new settings or roles are required. The existing marks for parallel checks now apply during collection. Recheck that these commands are independent in a temporary project copy. Keep the current project settings, business records and review policy.

See the [2.8 test results](validation28.md) for measurements and limits.
