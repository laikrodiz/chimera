# Chimera 1.9.0 validation

## Release checks

The candidate passed 244 unit and command tests, including 24 new cases in [test_v190.py](../tests/test_v190.py), and all 48 adversarial tests. The previous positive regression fixture now signals the exact failure. The original unmarked assertion has its own negative test. Other tests cover wrong, repeated or unconditional signals, a long output that would hide a signal from a truncated log, unstable attempts, command aliases, per-file coverage, deleted files, modified originals, independent review and expired live observations.

A fresh project and two successive upgrades from the official 1.8.2 ZIP passed for software, document, research, process and general projects. The upgrade retained project settings, existing instructions, records and a project-specific reference file. Finish open plans with the original engine. See [migration instructions](upgrade19.md).

In a replay of 24 prior two-task plans from the [paired study](study182.md), the new engine reproduced each submitted request, route set, task signature, integration check, governing document snapshot, check signature and review requirement. Each attempt to start without review was blocked. This tests deterministic plan handling, without asking models to generate new plans.

## Distinguishing behavior from package integrity

A disposable project counted repeated entries and shipped its code in a ZIP. With the incorrect behavior still present, a check that only compared the archive and source satisfied 1.8.2 after a source-only restoration. Version 1.9 reported unverified. A true behavior test failed on the faulty build. The corrected build passed with a separate behavior check that rebuilt a temporary archive and an integrity check for the packaged file.

In a separate read-only inspection, none of 35 saved failure tails from four prior application tasks contained the new criterion signal. The historical commands used the earlier contract. This is a migration check. We did not modify the application or rerun those historical releases.

## Reviewer trials

Four fresh Sol 6.2 sessions at medium effort reviewed routine plans on isolated candidate projects. Two accepted valid plans. One rejected a test that required whitespace removal against the user’s instructions. One rejected a test that looked for the old source spelling and could pass an equivalent defect. These were model judgments on the working candidate before final signal hardening. They do not establish parity on unfamiliar or high-risk work.

Two fresh Astra 6.3 sessions reviewed results under the approved plans. One accepted the correct balance calculation after testing 10,816 pairs. The other caught a tab-only label disappearing despite a passing project test. We checked the recorded revisions, witnesses and final verdicts. The accepted project verified and the rejected project stayed pending. The model tier is host guidance. Chimera does not select or authenticate a model.

## Instruction cost

The [instruction measurement](../evals/workflow_cost.py) uses the same selected sections as 1.8.2 in a fresh software project. Startup remained at 914 tokens and a small change at 1,151. Planning increased from 2,250 to 2,318. The common review reading fell from 1,483 to 1,440. The five-task fixture printed 3,812 tokens compared with 3,804. These counts exclude model reasoning, other tools and optional material such as the new regression guide. No end-to-end token savings are claimed.

## Repeated verification cost

The [timing fixture](../evals/regression_cost.py) created a disposable software project and corrected one or eight independent data files. The check doubled every input using Python or a local HTML page in a fresh Chrome profile. A separate log confirmed each file was restored once. We alternated version order for five pairs per condition. Each median covers one complete `finish` command, including setup of its isolated copies. It excludes planning, product development, manual trials and independent review.

| Check | Changed files | 1.8.2 median | 1.9.0 median | Check runs before → after |
|---|---:|---:|---:|---:|
| Python | 1 | 0.267 s | 0.275 s | 3 → 3 |
| Chrome | 1 | 1.740 s | 1.737 s | 3 → 3 |
| Python | 8 | 1.010 s | 0.643 s | 17 → 10 |
| Chrome | 8 | 9.054 s | 5.269 s | 17 → 10 |

The eight-file checks took 36% less time with Python and 42% less time with Chrome. One-file Python increased by 8 ms. One-file Chrome changed by 3 ms. These are local observations from a small fixture. They do not predict total project speed. The [raw measurements](regression19.csv) include all 40 runs.

To repeat, use the directory containing the extracted 1.8.2 `tools/` and `engine/` as the baseline. From the 1.9 source directory run

```sh
python3 evals/regression_cost.py --baseline /path/to/old/chimera --runs 5
python3 evals/regression_cost.py --baseline /path/to/old/chimera --runs 5 --chrome /path/to/chrome
```
