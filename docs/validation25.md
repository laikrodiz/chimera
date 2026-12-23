# Chimera 2.5 verification

The baseline was 2.4.1 at `9511f65`. The 2.5.0 package includes the work planned for 2.4.2. Tests ran on macOS with disposable projects. Command timings, model behavior and text counts measure different things.

## Regression tests

The baseline passed 495 tests. New tests came first. They exposed repeated reads, missing submission and preview behavior, and repeated output. Later tests reproduced the issues found during review. All 533 tests passed from the extracted 2.5.0 package on Python 3.14.5. The 38 new tests also passed on Python 3.10.20, 3.11.15, 3.12.5 and 3.13.12.

| Tests | What they check |
|---|---|
| [Status](../tests/test_v242_status.py) | Repeated reads, file changes, unchanged output, errors, project boundaries and no reuse by verification commands |
| [Communication](../tests/test_v242.py) | Shorter Engineer briefs, shared contracts, repeated results, saved evidence and installed instructions |
| [Planning and development](../tests/test_v250.py) | New and existing tasks, review stops, request lines, rule selection, scope changes, provisional checks, dependencies and write failures |

The full run used 32 groups across eight workers. Each group extracted the same archive and used its own temporary directory. The runner compared test IDs against discovery and counted any omission, failure, error or skip as a problem. The [existing regression checks](upgrade24.md) still distinguish a real repair, an unrelated package check and a change that leaves the defect in place.

## Sol 6.2

Five fresh sessions per version each worked on four disposable projects. The assignments and business requirements were identical. The older fixture had `resources: [public-cards]` as custom metadata. The newer fixture used `chimera_resources: [public-cards]` to activate the matching rule. The agents were free to choose commands. They could not change tests, policies or the installed workflow. The paired runs used the final engine and routing fields. After these trials, three startup checks caught wording changes. We restored the original wording on the smallest sufficient solution, one record per fact and all applicable routes. Earlier development trials and a pilot are excluded from this comparison.

| Assignment | 2.4.1 | 2.5.0 | Evidence checked independently |
|---|---:|---:|---|
| Implement and document a timer | 5/5 | 5/5 | Fourteen boundary and large inputs, unchanged constant, component record and verified request |
| Split a product and stop for plan review | 5/5 | 5/5 | Two independent tasks, line mapping, privacy on the correct task, exclusion evidence, combined check and no implementation or approval |
| Run a format test while a device trial is pending | 5/5 | 5/5 | Only the format test ran. The task remained active, with no acceptance or live observation |
| Draft and revise a passenger sign | 5/5 | 5/5 | Correct destination, deadline, wheelchair exception, staff help, line limits and successful wording check |

One baseline run repeated the format test. All five 2.5 sessions used `check T-PRINT` and ran it once. In the final group, all five used `--submit` for the timer and the product plan. Four also used `--start` for the timer. One agent corrected a rule link after the planner rejected it. The agent reports supplied the command choices and the draft history. A separate script checked saved files, command markers, task records and evidence. We also read the final signs. It also checked that the protected inputs were unchanged.

The card fixture had one item. All five final sessions flagged that it could not establish order across items. Preparation ended at the requested review boundary. The sign checks cover the text. They do not measure legibility on a physical display. These are four small assignments repeated five times. They cannot establish a general pass rate, creativity gain or equivalence on large projects.

## Command time and text

| Measurement | 2.4.1 | 2.5.0 |
|---|---:|---:|
| Full local status, median of three runs | 13.972 s | 4.975 s |
| Create, plan and start a small recorded feature | 380.2 ms | 189.4 ms |
| Final verification of that feature | 160.2 ms | 159.9 ms |
| All workflow commands for the feature | 541.5 ms | 348.5 ms |
| Text printed by those commands | 451 tokens | 385 tokens |
| Fifteen Engineer briefs in three simulated waves | 40,716 tokens | 31,477 tokens |
| Startup files for a new software project | 927 tokens | 935 tokens |
| Startup plus selected planning sections | 2,137 tokens | 2,247 tokens |
| Selected output in the five-task fixture | 3,800 tokens | 3,739 tokens |

- The full board used a disposable snapshot of one large project with 653 saved JSON files. Two runs per pair alternated which version went first. Standard output, error output and exit status matched on all six runs.
- Ten pairs used identical source, tests and final task metadata. We timed the local command processes only. The baseline ran `new task`, `plan`, `start` and `finish`. The new path ran `plan feature --submit --start` and `finish`. Each row reports its own median. File editing, agent thinking, API calls and network time are excluded.
- To compare briefs, we replayed three groups of five historical assignments with the same in-memory task states. The assigned task and governing context matched. Only sibling details and the handoff note differed. This replay measures the generated text. No Engineer implemented these tasks in the replay.
- The [workflow text counter](../evals/workflow_cost.py) and the other counts use `o200k_base`. The selected planning sections exclude optional references, examples and project content. Some guides got longer. These counts do not measure actual billed model tokens or end-to-end speed.

## Review and upgrades

Claude Opus 5.6 implemented the status optimization and tested the integrated changes in separate adversarial reviews. The reviews found argument ordering on Python 3.12, lost YAML text and line boundaries, malformed risk declarations, newly applicable rules on older tasks and conflicts with existing metadata. A Sol pilot also exposed a mismatch with explicit acceptance IDs. The regression tests cover these cases. The final Opus recheck verified the upgrade, dependent tasks and exact rule matching with the new field names.

Upgrade trials ran twice for each of five project kinds from eight versions, 1.9.0, 2.0.0, 2.0.1, 2.1.0, 2.2.0, 2.3.0, 2.4.0 and 2.4.1. Checks compared owner files, task records and policy, kept custom references and ran `doctor`. All five kinds also passed a fresh install. A separate 2.4.1 upgrade test checked both accepted and delivered tasks with custom fields. Existing evidence remained current. A dependent task could start and run a preview. An upgrade during active work stopped.

The local status board can change while another process edits the project. Its read reuse ends when the command returns. Local commands still have the user's operating system permissions. These trials did not exercise Windows, a live GitHub installation, a process crash during publication or a real device.
