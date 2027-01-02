# Chimera 2.26.1 validation

This patch addresses incorrect decisions in local task acceptance, upgrade previews and measurement history. The tests compare the old and new decisions, the files on disk and the commands that actually ran. They do not measure development speed.

## Four cases that exposed defects in 2.26.0

- **An ordinary task with misleading prose.** A multiline quotation contained a line that looked like the task status. The previous checker edited the quotation, left the task active and issued a receipt. The candidate changed the real status and preserved all other bytes in this fixture, including the quotation, the text after the record and Windows line endings. Separate automated regression tests cover comments and Unicode.
- **A self-invalidating rule.** A built-in check required the text for an active task. The previous checker passed it and then changed the status, invalidating the proof. The candidate stopped before launching a command. It kept the task active and issued no receipt.
- **A missed improvement.** The scoring program reported success at 820 bytes before and after. The previous checker correctly rejected the task, but its command history recorded a pass. The candidate recorded one failing measurement and no receipt. The numbers are synthetic. They test the meaning of "lower" even when the scoring program claims the target was met.
- **An approved file awaiting handoff.** A project created by the published 2.24.0 checker had a valid result review. The previous installer allowed the preview and an actual upgrade lost eligibility. The candidate refused the preview. The old project, receipt and eligibility survived. The upgrade tests separately exercise actual replacement and the old automatic updater.

The [machine-readable record](trials2261.json) keeps the baseline conflicts, installed package identifiers, results, launch counts and limits. [Upgrade instructions](upgrade2261.md) describe recovery.

## Model trials

Each session received a fresh disposable project with the same prepared task for its case. The agents used the installed checker for acceptance or the candidate installer for the preview. The delivery case kept its earlier project checker. Task preparation and approvals in that case were synthetic. No destination was contacted.

Sol 6.2 and Astra 6.3 each completed all four cases. For each model the valid task and the missed measurement launched one product command each. The blocked rule and upgrade preview launched none. Each completed case had the expected receipt, status, project files and reported outcome. A counter outside the project counted launches independently of the activity record. File comparisons allowed only the expected status change in the valid case and excluded private workflow records. The test read those records separately.

All eight sessions on the final build ran the assigned operation. Each model saw each case once. This small sample tests the four decisions. It cannot establish an autonomous completion rate.

### Earlier results

An independent reviewer rejected the first candidate. With read access to a private start record temporarily denied, the previous preview and upgrade both succeeded. When read access returned, delivery eligibility was gone. The corrected installer stopped both operations in the same experiment. The project still used 2.26.0 and the handoff remained eligible after access returned. A permanent test denies access to each of five records in turn. It tests the start record, plan, finish report, result review and request receipt.

Ten sessions were assigned to that earlier candidate. Two Sol sessions declined the delegated local authorization and ran no checks, including after clarification. Two fresh sessions completed those cases after the working directory and runner instructions were made clearer. Those eight completed trials and two declines belong to the superseded build. Eight fresh sessions completed those same cases on the next candidate.

The reviewer rejected that second candidate too. An inaccessible observations folder looked empty. An inaccessible sibling task folder made its plan look missing. We also reproduced a lost approval when the folder containing the product was inaccessible. The final installer checks related directories and gaps in the saved file inventory. It refused both preview and upgrade in the permission tests. Restoring access left the old version and usable approval intact. A control that actually deleted the product still allowed maintenance. The final model trials used another eight fresh sessions. The permission cases were separate tests with the installer.

These checks cover the saved records and known project inputs. They cannot detect every dependency a command reads outside the inventory. Keep other writers stopped during an upgrade. File access can change between the check and replacement.

Five earlier development sessions used a different build. One needed an authorization clarification before it ran. They are excluded from the final results. The 2.26.0 comparison used scripted controls. The stored checks verify consistency and file identities. They cannot authenticate the original conversations.

## Upgrade and recovery

Three disposable project copies contained the installed framework, configuration, knowledge records and selected private history. Two projects used 2.10.0 and one used 2.24.0. All three passed preview, upgrade and a second application with no further file changes. The test compared protected file contents before and after. It also changed and reversed the status in memory for all 679 task records. Every original byte was recovered. Both 2.10.0 policies had one project-wide command without a reuse decision. Resolve these before the first new plan. The installer did not change them.

These copies excluded application code and live services. They test preservation of records and settings. They cannot prove that each application will pass its own tests or that its approvals are still current. No working project or shared installation was upgraded.

## Regression coverage and limits

The regression suite covers interrupted writes, resuming after a lost write, legacy and partial acceptance, shared commands with independent goals, parallel scheduling, repeat limits, active work, mixed histories and rollback after interrupted installation. Separate probes reintroduce the old implementation to confirm that the tests detect the failures.

A task can still run an external command that depends on hidden inputs, including the task's own status. Project authors must keep those inputs stable. Multiple check names can refer to one command while making distinct claims. A missed goal still blocks the task. Repeated explicit refreshes can request new measurements. The patch grants no permission to deliver, change a project's testing policy or rerun external actions. It adds no review mode or agent role.
