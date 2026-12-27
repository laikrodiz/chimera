# Chimera 2.13 verification and storage trials

The main changes are [grouped collection, interruption recovery and safe cleanup](upgrade213.md). We compared 2.13.0 with a frozen copy of 2.12.1. All tests used disposable projects on an Apple silicon Mac. No production service, user checkout or live game was part of the trial.

## Why some checks still run twice

A test can pass in a temporary project and fail in the main project. In one experiment, waiting until two changes were installed reduced ten check executions to eight. But the second change hid a failure in the first. The same shortcut accepted a deliberately broken case.

We kept each installed check. One `collect` command now accepts several ready workers. It checks each change in a temporary copy and again in the main project. A failure stops the group before the next change. The final request check still covers the combined result. A repeated `finish` with unchanged, reusable evidence executed zero checks in all timed collection trials.

## Collection cost

| Stopped workers | Median time, 2.12.1 → 2.13.0 | Command output, tokens | Checks on each version |
| --- | --- | --- | --- |
| 2 | 1.352 → 1.104 seconds | 247 → 168 | 10 |
| 4 | 2.386 → 2.043 seconds | 467 → 292 | 20 |

The [benchmark](../evals/collection_cost.py) compares separate collection commands followed by `finish` with one grouped command. Each run starts with prepared workers. It ends when Chimera reports `REQUEST VERIFIED`. The benchmark checks the order, location and name of every executed check against the baseline. It also checks that the worker copies are gone.

We alternated versions for five pairs with two workers and three pairs with four workers. Each project used a 2 MiB file and a shared check that hashed the file contents 32 times. The median time fell by 18% and 14%. One four-worker run was slower on 2.13. The small sample cannot predict the duration of a development session.

The measurement includes Chimera and its local commands. It excludes planning, worker time and separate reviewers. Token counts use `o200k_base` on command output. They do not measure total model use or cost.

```sh
python3 evals/collection_cost.py /path/to/2.12.1 --workers 2 --runs 5
python3 evals/collection_cost.py /path/to/2.12.1 --workers 4 --runs 3
python3 evals/acceptance_cost.py /path/to/2.12.1 --files 500 --runs 5
```

Run these commands from the 2.13 source directory with PyYAML and tiktoken installed. Use a separate source directory for the baseline.

The [repeat verification trial](../evals/acceptance_cost.py) used 12 tasks and 500 reference files. Across five repeated requests, each version executed zero checks. Each invocation performed two working file scans and read the baseline inventory twice. Other tests ran at the same time, so we use this trial for counts only.

## Retained files

We dispatched two workers four times. Each project had a 3 MiB asset. Each worker wrote a 1 MiB temporary capture. A viewer held one copy open during each verification, then closed. One other copy contained an unpublished draft. We completed an unrelated task after the fourth pair.

- On 2.12.1, five worker copies remained. They contained 24,330,801 bytes.
- On 2.13.0, one worker copy remained. It contained 4,891,782 bytes, including the draft. Chimera removed the four idle copies without a manual cleanup command.
- Both versions kept the draft, the eight installed cards and an unrelated output file. Native copying and forced ordinary copying gave the same counts.

This is an 80% reduction in retained logical worker bytes for this workload. Shared disk blocks make physical savings uncertain. The measurement excludes Git worktrees. A separate sample every 15 milliseconds during a single clean group showed a 0.9% increase in peak logical bytes. After clean completion both versions retained the same number of bytes.

In another test, viewers held 12 worker copies open. After the viewers closed, Chimera removed eight copies on the next successful verification and four on the following one. Each batch used one process inspection. The next verification made no cleanup inspection. All 12 previous verification records kept their original modification times.

Chimera can retire a verified integration checkout that it created. It keeps worker checkouts created by the host or a person. Older unregistered workspaces and ordinary output folders still need inspection. Stop writers and pin active previews. Process inspection cannot prevent a new write after the last inspection.

## Model trials

Sol 6.2 and Astra 6.3 each operated three projects in a fresh session per version. We checked the files, timestamps, receipts and evidence independently. The final comparison held the execution environment constant.

- Both models integrated two cards, verified the combined result and finished a separate request. Both used grouped collection on 2.13. Both kept a private draft. On 2.12.1 Sol repeated `finish` and cleared the idle copy. Astra left it in place. On 2.13 both cleared it during the next request.
- We stopped the process after the file reached its destination and before the collection receipt was saved. On 2.12.1 both models stopped at a conflict. On 2.13 both recovered with a valid receipt and verified the result. The installed file's modification time did not change.
- On both versions both models reused the unchanged package and installed it exactly once in a private local simulator. We checked file contents, receipt count, checksum and directory permissions.

The two sessions per version used 56 and 37 Chimera commands in total. Output varied by model. For Sol, commands returned 3,855 tokens on 2.12.1 and 4,384 on 2.13. For Astra, they returned 4,727 and 2,430 respectively. These figures include help and inspection. Each model ran each condition once. The sample does not establish a general reduction in agent tokens. A preliminary Sol baseline trial opened the viewer during a help request. We corrected the fixture and repeated that trial.

In a separate trial on the final engine, each model stopped at a failure in the installed copy, preserved conflicting edits, avoided a second delivery and kept a note added while cleanup was pending. Sol attempted collection of the conflicting change and received a refusal. Astra inspected the conflict and stopped before collection. A changed runtime caused both models to run the build check again. Neither repeated the installation.

An earlier candidate could not resume after an environment change. The fix repeats staging on changed inputs without applying an installed patch again. A later review found a risk of deleting files added during a cleanup hold. A changed copy now stays protected across further verification and attempts to reuse that directory. The manual cleanup preview offers a verified recovery archive before removal.

## Regression and upgrade checks

The baseline passed 814 tests before implementation. The 96 additions cover [storage](../tests/test_v213_storage.py), [Git ownership](../tests/test_v213_git.py), [interrupted collection](../tests/test_v213_collect.py) and [grouped collection](../tests/test_v213_batch.py). Two older test modules now require preservation of externally created Git worktrees.

All 910 tests passed on Python 3.12.5, 3.13.12 and 3.14.5. Python 3.10.20 and 3.11.15 each passed 909 tests and skipped [one syntax check](../tests/test_v140.py) by design. That check uses the newer tokenizer. The strict test runner flagged both skips for inspection. We confirmed the reason on each interpreter and compiled all 87 Python files on all five versions. The full matrix had no test failures or errors.

All 60 routing comparisons matched. Installation covered software, documents, research, process and general projects. We tested upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0, 2.9.1, 2.10.1, 2.11.0, 2.12.0 and 2.12.1. Preview left files unchanged. Upgrade preserved project instructions and policy. A second upgrade made no changes. The automatic update check preserved the local settings and ran the requested operation once.

Startup stayed at 461 tokens for the three measured instruction files. The full shared instruction library grew from 11,865 to 11,921 tokens. The installed main skill and engine grew from 669,729 to 695,346 logical bytes. No Linux, Windows or live deployment measurements were taken.
