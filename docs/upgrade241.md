# Chimera 2.4.1

Chimera can report missing evidence before a long test run and run independent local commands together. Existing projects keep their current check order until you opt in. The Lead, Engineers and independent Verifiers keep their existing responsibilities.

## Upgrade a project

Use the external 2.4.1 source package. Run these commands from the project you want to upgrade. Replace the first path with your package location.

```sh
PACKAGE="/path/to/chimera"
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade --dry-run
python3 "$PACKAGE/tools/chimera.py" --root . init --upgrade
python3 .chimera/chimera.py doctor
```

Finish pending work before upgrading. Keep local evidence and project records. The preview can identify damaged records, obsolete component paths and gaps in coverage. Correct invalid records before upgrading. The upgrade preserves project policy, business records and custom files. Load the updated skill in a new session. See the [2.4 guide](upgrade24.md) for environment checks and evidence from earlier versions.

## Choose independent checks

Use the project's existing test runner to split a large suite. Chimera sees one command as one unit. If the project already has separate commands, you can configure their concurrency in `chimera.yml`. Merge the following example into a local project with these test directories. Check that the commands discover real tests.

```yaml
check_workers: 4
checks:
  domain:
    command: [python3, -m, unittest, discover, -s, tests/domain]
    covers: ["src/domain/**"]
    parallel_safe: true
  reports:
    command: [python3, -m, unittest, discover, -s, tests/reports]
    covers: ["src/reports/**"]
    parallel_safe: true
  integration:
    command: [python3, -m, unittest, discover, -s, tests/integration]
    covers: ["src/**"]
always: [domain, reports, integration]
```

The first two commands can overlap. Both must finish before `integration` starts. The project author decides which commands are independent. Check for shared ports, stores, build artifacts, devices and external services. Use separate temporary directories and test data where needed. Keep performance measurements and checks with shared state serial.

- The local limit is 1 through 8 worker processes. The default is 4. Set `check_workers: 1` to restore declared order. Each command may start workers of its own.
- Only adjacent eligible commands in the same execution phase can overlap. Tasks still finish in dependency order. A built-in check, a check against a known defect or an unmarked command separates groups. The protected GitHub workflow stays serial.
- A new check with no time estimate starts early. Otherwise longer commands start first using the previous report. Results appear in declared order. Only the engine writes the evidence.
- A run can share identical checks within one command. Every new `finish` runs the required checks again, including after approval. Changes to the worker limit invalidate local evidence for projects with eligible commands.
- Every 30 seconds, long commands report elapsed time and the per-attempt limit on standard error. Cancellation or timeout stops the command's process group on macOS and Linux. A process that opens its own session can escape that group. Windows can stop only the direct process. Run trusted code only.

## Resolve a blocked finish

Run `finish` with the task IDs for the request. Before executing checks for planned work, Chimera tests the task contracts, ownership, required observations, declared coverage, known documentation obligations and new risks. It checks prerequisites first even if the command lists them last. A missing or stale manual observation now stops the automated run. Use the existing [observation and review procedure](../.agents/skills/chimera/references/cli.md#evidence-and-reviews).

A skipped task supplies no new test evidence. Correct the listed issues and run the same command again. If a check passes after a failed, mixed or invalid result on the same recorded inputs, examine the warning in the output and the review evidence. The warning cannot establish the cause. Check time limits, contention and tool versions. A new review can be required if the reviewed evidence changes.

## Maintain the project record

- Use `doctor` during migration and before release. It can report missing scripts, proposals linked to delivered work and component gaps even when an unrelated record is malformed. A warning about an ignored launcher means that the underlying tool version should be measured with `environment.commands`.
- For recorded work, if the last file matching a component path goes away, correct or remove that mapping. A reason alone cannot restore coverage. To retire an affected record during a plan, amend the plan. Unrelated old gaps remain advisory. Projects with component records can get advice for new code without a matching path. Explicit `coverage.component_paths` remains mandatory.
- If an instruction changes the current result, amend the request. Preserve unchanged obligations. For an approved future requirement, keep its wording, authority, source, date and trigger in a linked decision. Check that the current task still has its original scope. See [knowledge maintenance](../.agents/skills/chimera/references/knowledge.md#maintain).
- For a critical requirement, the plan must identify how an automated check detects a known defect. The engine resolves superseded sources before applying this rule. The Verifier must still judge whether the test is meaningful.
