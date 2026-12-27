# Reusing checks and builds in Chimera 2.11

For a planned local request, `check` gives early feedback. Use it when the answer can change an implementation decision. If the work is ready, go straight to `finish` with all the task IDs. After a required result review, run combined `finish` once. It checks the current evidence and the review decision. Only the final command can issue `REQUEST VERIFIED`.

<picture>
  <source media="(max-width: 683px)" srcset="workflow/reuse-mobile.svg">
  <img src="workflow/reuse.svg" alt="A local test and a live service check pass. After independent review, Chimera reuses the eligible local result when the inputs still match. It checks the service again because its state can change.">
</picture>

## Upgrade an existing project

Follow the [project upgrade guide](getting-started.md#upgrade-an-existing-project). Run `init --upgrade --dry-run` with the new installer, inspect the changes, then use `init --upgrade`. Keep your project policy and records. An upgrade can change a running task's checker. Follow the normal restart instructions for an intentional checker change. Old reports remain available as history. They cannot supply a new reusable measurement.

`doctor` and upgrade previews report local commands without a reuse decision. They do not execute those commands or change the policy. During authorized maintenance the Lead inspects the checks and fills in missing decisions. Existing settings stay in place. If a command is locked by active work, finish that work first. Changing a check definition can invalidate previous evidence.

An older plan can still run an unclassified command. It runs fresh each time. An incremental amendment preserves locked definitions and requires decisions on newly introduced commands. Unrelated commands, built-ins and archived checks do not block planning. GitHub gates still start fresh.

## Choose a command

For a new local plan, the Lead must classify each command used by acceptance criteria, sensitivity trials, `always` or `--integration`. The same rule applies to commands in new migration proposals. A missing decision stops the plan or preview before it saves any tasks. It does not start another review.

The Lead reads the command, scripts and dependencies. Use `reusable: true` only if Chimera can track all inputs and identical inputs give a stable result. Use `reusable: false` if anything relevant can change independently or the inputs are uncertain. The engine requires an explicit choice. It cannot prove the choice is correct.

```yaml
checks:
  unit:
    command: [python3, -m, unittest, tests.test_totals]
    covers: [src/totals.py]
    reusable: true
  service:
    command: [python3, tests/check_service.py]
    reusable: false
environment:
  files: [requirements.txt]
  commands:
    dependency: [python3, -c, "import yaml; print(yaml.__version__)"]
```

The example assumes a project that has those files and uses PyYAML. Declare the actual tool versions and dependencies of your project. Keep version commands read-only and free of secrets. Use `env` for explicitly allowed variables. Chimera records a digest of the inherited environment for a reusable command. Normal output redaction still applies.

- A reusable command may read visible project files, declared environment inputs and measured build outputs. It must not depend on progress fields, private receipts, unspecified ignored files, remote state, a clock, or an external service. Use `false` for tests that need repeated samples.
- `covers` describes what a check proves. It does not list everything that can change the answer. Chimera compares the visible project snapshot for commands, including files outside coverage. An unrelated edit can cost a rerun. Built-ins compare their selected files and link targets.
- `parallel_safe` only controls scheduling. A command can be safe to run concurrently and still require a fresh execution every time.
- The staged Engineer copy, installed project, independent witness and GitHub run have distinct responsibilities. They do not inherit one another's passes. Restoration trials still require a clean control and the original defects. Reuse requires the matching complete trial and intact originals.

## Share a build

If several tests rebuild the same package, extract that work into one serial acceptance check. List the exact generated files under `outputs`. Use a project-relative path for each regular file. Do not use a directory, glob, symbolic link or private Chimera path. Keep generated files out of the source inventory. Run the producer first. Consumers should open the measured files directly.

```yaml
checks:
  package:
    command: [python3, tests/build_and_check.py]
    reusable: true
    outputs: [dist/app.zip]
  smoke:
    command: [python3, tests/smoke.py, dist/app.zip]
    reusable: true
```

Give each command its actual coverage. A successful producer must leave its declared files present. Chimera compares file contents and modes. The reviewer can test a copy of the measured package. Removing or changing the package blocks delivery. If a repair produces different bytes, the original approval cannot cover the new package. Chimera cannot remove builds hidden inside other scripts.

## Deliver already verified work

Find the verified request with `status TASK-ID --handoff`. Status never executes version commands. Confirm the current request with combined `finish`. Read the output identities in `finish.json`. Check the authorized target, configuration, access restrictions, release procedure and rollback plan. If all obligations still apply to this exact package and target, use the existing procedure once. Test the live result and record the actual delivery. A new target, changed protections or missing evidence requires a fresh assessment. Verification never authorizes a deployment.

## Inspect repeated work

Each local task keeps its report under `.chimera/local/work/<ID>/finish.json`. Inspect `checks.<name>.execution`. `reuse_disabled` means the project explicitly selected `false`. `not_declared` means the command has no decision. `shared` identifies another consumer within the run. `unchanged` points to a prior measurement. The recorded attempt time belongs to that execution. A successful retry after a failure does not become a reusable pass.

The first task in ID order keeps one private `runs.json` for the plan. Removing this file costs a rerun. Its checksum detects accidental damage. Local users with write access are trusted. A checksum cannot authenticate their identity or make an incorrect input declaration safe. On POSIX systems, concurrent checks of the same plan wait for a reusable result under a file lock. Different plans and isolated copies do not share that lock.

See the [reuse measurements](validation211.md), [classification trials](validation2111.md) and [scheduling guide](upgrade212.md).
