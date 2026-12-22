# Chimera 2.4

The Lead chooses how to implement a change. Chimera checks what must stay true, records the evidence and tells the Lead when a decision is still open. Existing projects keep their roles, review settings and record types.

## What changes during work

- **Small changes** keep the direct `finish` path. The build guide is available when needed. A covered fix with unchanged tests still reports project checks only.
- **Recorded work** starts with the complete request and the affected records. Choose every applicable route. A single repair may need evidence for a defect, privacy and event order. Plan output names the proof, the affected tasks and the next step. Generic implementation guides are optional. Read the applicable risk instructions and the governing records in full.
- **Planning** reports independent problems together where the records are valid enough to continue. A new proposed task moves to rigorous mode if security, migration or incident work requires it. A task-specific risk applies to that task. An explicit request-wide route applies to every task. Chimera shows the reason and keeps project policy unchanged. For an existing plan or a ready task, correct the mode explicitly.
- **Multiple outcomes** still need separate tasks, checks and a combined check. Keep this split with one Lead. `ready` gives scheduling advice. A start records the work contract. It does not reserve a parallel slot. Dispatch Engineers only for disjoint work. The working-copy and Git procedures still handle integration separately.
- **Review** still requires a fresh Verifier at each required stage. The Lead runs `finish` with all task IDs after result approval. A partial result, an approval alone or an earlier run in a different environment cannot establish completion.

[Sequence checks](upgrade23.md) still apply when repetition, delay, reordering, concurrency or interruption can affect the outcome. Choose the simplest implementation that preserves the rule. A test of the actual effects can be sufficient without a state library.

## Business records

Suppose a customer service team changes the refund threshold from 500 to 600. Wholesale orders still need approval from Finance. The effective date stays the same.

1. State the revised limit and the unchanged exceptions in the requirement. Cite the authoritative record.
2. Check both sides of the limit and the exception. Update the linked descriptions. Preserve the owner, dates, units and reason for the decision.
3. Compare the changed lines shown by `finish` with the requirement. The result Verifier gets the affected records or their paths. Check the original description in the private `plan.json` if the excerpt is incomplete.

The private plan contains the original summary and body of each affected description for a new plan. The preview shows at most 480 characters per changed record and three records in the terminal. Use `finish.json` and the current record for the rest. Older plans have hashes only. Record edits still need judgment. A shorter description can be accurate. A single changed digit can be wrong.

For an unchanged affected description, the Lead must give a specific reason through `reconcile`. For a changed governing rule, use the existing amendment procedure. Preserve the superseded record and its links.

## What makes a result current

Chimera compares the interpreter version, platform, check executables, Python virtual environment metadata and files declared in `environment.files`. It also checks the configured version commands during explicit verification, result review and delivery. A command must exit successfully and give stable output. A missing required file or an unavailable tool prevents fresh evidence.

- `status` and `status --handoff` do not run version commands. If commands are configured, passive output identifies the limits of the last result.
- If a shell differs, first try the original environment. If the change is intentional, run `finish` for the whole request under the new environment. A reviewed software change needs a fresh result witness and decision. The plan approval stays in place. A runtime change alone cannot clear a rejection or change a human observation.
- New declarations can be added during work. To remove a declaration or change a command before start, restore it or repeat planning and any required review. After start, an intentional change needs a reasoned `start --restart`. If some tasks have already started, keep the original declaration while starting the remaining tasks. Then make the intentional change and restart the affected tasks with `--reason`. Check the original contract first. Keep the plan and evidence history.
- Global packages, tools behind wrappers, packages within `node_modules` and same-version edits to installed packages can change without altering the observed facts. Declare a lockfile and a version command for each important runtime that the engine cannot see. [Configuration example](../.agents/skills/chimera/references/records.md#verification-environment)

Use only trusted commands. An independent witness runs in a temporary project copy. It retains the user's operating system and network permissions. Use an isolated host when the project requires one.

## Test an upgrade

Use a copy of the project and the local 2.4 package. Finish active work first. Back up the project and its private evidence. From the project root, set `PACKAGE` to the extracted `chimera` directory and run

```sh
python3 "$PACKAGE/tools/chimera.py" init --upgrade --dry-run
python3 "$PACKAGE/tools/chimera.py" init --upgrade
python3 .chimera/chimera.py --version
python3 .chimera/chimera.py doctor
```

Expect `2.4.0`. An existing delivered request stays closed. Its handoff can show historical verification. Earlier accepted work needs a new check before delivery because a 2.3 result lacks runtime evidence.

For an accepted task, run `finish` with all plan IDs. If it reports that Chimera files changed during the task, confirm the differences came from the deliberate upgrade. Only then run `start --restart TASK-ID --reason "upgraded Chimera"` for each affected task that returned to active. Repeat combined `finish`, any required result review and the final combined `finish`. Never restart to conceal unexpected changes.

[Validation and limitations](validation24.md) · [Installation recovery](upgrade22.md#preserve-custom-work)
