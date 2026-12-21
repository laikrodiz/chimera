# Chimera 2.2 validation

This build keeps the 2.0 planning, review and delivery model. The [maintenance guide](upgrade22.md) explains the new commands. The [regression suite](../tests/test_v220.py) exercises the changes in temporary projects.

The 369 automated tests include 40 maintenance regressions and 48 adversarial tests. A replay of 24 older product plans preserved request lines, task and check signatures, integration and review gates.

## Reproduce the checks

```sh
python3 tools/chimera.py doctor
python3 -m unittest discover -s tests -t tests
python3 -m unittest discover -s tests/adversarial
```

The test helpers suppress automatic workstation lookups. Update tests use disposable profiles, a simulated release, and isolated installation paths. Existing delivery fixtures use synthetic verdicts. Additional evaluations used fresh Sol 6.2 sessions with the local skill.

## Delivery and migration

- A two-task request reached a combined verdict. Moving the first task to delivered preserved approval for its sibling. Changing a delivery reference or an implementation file still blocked delivery.
- A forced validation failure restored replaced files and removed newly added files. A separate process stopped before validation. Recovery restored its previous files without overwriting subsequent user edits.
- The upgrade trials cover all five project kinds, from published 1.9.0 and 2.0.0 packages and from local 2.0.1 and 2.1 development snapshots. They repeat the upgrade and compare project settings, custom references, instructions and historical records.
- A published-release lookup selected 2.0.0 despite higher archived tags. Its downloaded ZIP matched the release metadata and passed extraction. The automatic upgrade to a newer version used a local simulation. These tests ran before publication.
- A read-only archive of a large project on 1.9.0 supplied 393 records for a disposable migration. All 900 files outside the installation folders retained their contents. The diagnostic found 42 missing check paths, 18 open proposals still using missing checks and 17 obsolete component patterns. An archive trial retained the records and exposed unresolved references. These require project decisions. The migration made no decisions about which obligations to retire.

## Sol 6.2 exercises

- A fresh Lead resumed a delivery after the first task had moved. The second delivery and the handoff verdict succeeded using the original fixture approvals.
- A separate Lead followed replacement feature and policy records. It planned two independently checked outcomes. Only the storage task required rigorous access checks. Separate plan and result Verifiers approved the request. An independent software witness exercised signed data, voids, input preservation and name matching. A new Lead recovered the combined request and completed the final check. The original tests were unchanged.
- In an older installation with custom guidance, a read-only maintenance evaluation found the owner's change and stopped at preview. It found a missing mandatory check, a stale component and an unlinked Engineer draft. The draft and owner instructions stayed in place.

Two additional Sol sessions used the extracted candidate. One upgraded a clean 2.0 project, retained an unlinked Engineer draft and verified an identical second upgrade. The other rejected a stale completion after a seven-day promise had been edited to five. The placeholder check alone could accept both, so the Lead checked the wording against the source. The final handoff also names changed outputs since verification.

## Cost and limits

<picture>
  <source media="(max-width: 600px)" srcset="reading22-mobile.svg">
  <img src="reading22.svg" alt="Versions 2.0 and 2.2 have the same measured instruction sizes. Startup takes 927 tokens. Totals with startup are 1,164 for direct work, 2,411 for planning and 1,453 for review.">
</picture>

The [instruction estimator](../evals/workflow_cost.py) measured 927 startup tokens, 1,164 for direct work, 2,411 for planning and 1,453 for review. Each total includes startup. These are the same selected reading costs as 2.0. They exclude command output, network time, model reasoning and additional on-demand maintenance instructions.

These targeted exercises cannot establish a general success rate. Automatic version checks are tied to the command line. The agent application still controls session creation. An explicit link or an authorized project decision is needed to replace requirements with different meanings. The engine cannot infer every stale statement, custom command input or component mapping.
