# Chimera 2.3 validation

The [2.3 guide](upgrade23.md) describes the workflow. The [regression suite](../tests/test_v230.py) exercises the engine in temporary projects. Decisions in these automated tests are synthetic. The Sol evaluations used separate model sessions for independent reviews.

## Reproduce the checks

Run these commands from the source directory with the package requirements installed.

```sh
python3 tools/chimera.py doctor
python3 -m unittest discover -s tests -t tests
python3 -m unittest discover -s tests/adversarial
```

Run [workflow_cost.py](../evals/workflow_cost.py) with PyYAML and tiktoken available to count selected instructions. The installed framework does not need tiktoken.

## Scope of the evaluation

Sol 6.2 received 24 distinct requests on both the 2.2.0 package and a 2.3 candidate. For each version, eight fresh Lead sessions each completed three separate projects. Each project had its own Git history, local skill and policy. Each pair used the same request, constraints and initial files. The Lead saw no reference implementation, hidden checks or fault list. Leads could see their local version. Each review used a separate Sol session from the Lead. The harness reran the final combined command after approval.

The six small edits included two documentation corrections. The other 18 requests used small Python modules. Four covered simple behavior, four covered delayed events, three covered recovery, three covered critical rules and four extended existing code. Timing and recovery were represented by deterministic inputs. The exercise did not simulate production networks, databases or concurrent writers.

To assess the generated tests, we ran the configured acceptance commands in temporary copies. Each command had to pass on the submitted implementation and on a correct reference before receiving credit for a failure on a faulty reference. We also checked that each faulty reference violated the original requirement. We corrected two reference implementations to support null and unhashable inputs before scoring either version. This changed no agent work or request.

The first sample and subsequent trials are reported separately. A short evaluation cannot establish general model accuracy or total execution cost.

## Findings

| First matched run | 2.2.0 | 2.3 candidate |
|---|---:|---:|
| Requests with correct results and passing checks | 24/24 | 24/24 |
| Small edits completed directly | 6/6 | 6/6 |
| Faulty reference implementations detected by the generated tests | 30/30 | 29/30 |
| Requests that used independent review | 3 | 4 |
| Critical requests with independent approval and defect detection | 3/3 | 3/3 |
| Product files changed across all projects | 24 | 24 |
| Product lines, including unchanged helpers | 161 | 163 |
| Test lines, including existing tests | 477 | 451 |
| New production classes or imports | 0 | 0 |

Line counts exclude blank lines and full-line comments. The 2.3 Lead used sequence evidence on all 12 history-dependent tasks and none of the other 12. The 2.2 tests also exercised sequences without a named requirement. Both versions kept existing helpers. No task added a state-machine library.

One 2.3 test missed a transfer that advanced on a future chunk. Later inputs masked the wrong step. We changed the state guidance to test the first observable difference. On a fresh repeat of that three-request group, 2.3 detected six of six injected faults and 2.2 detected five. Both missed the same fault once across the first run and its repeat. The final paired check caught that fault on both versions. These data do not establish an accuracy gain.

A draft editing rule went to independent security review on the first 2.3 run. A separate repeat produced the same difference. A last paired run reversed it. One Lead saw an access decision and the other saw a rule about the stored fields. Neither version used a sequence check for this case. A project can declare security requirements when the distinction matters.

Two 2.3 critical tasks needed replacement plans when their sensitivity scripts fell outside the protected test paths. The original task records remained as canceled history. We clarified placement before plan approval. Fresh planning runs placed all three critical checks under protected paths. These three follow-up runs stopped at review by design.

Three previously unused requests tested a sensor alarm, a status label and workshop voting. All three passed on 2.3 and their tests detected all five faults. Reviewers rejected two incomplete voting plans. The final independent trial checked 55,987 short histories of up to six choices for three students and two workshops. A separate trial ensured that reading stopped at the winning choice.

The final engine rechecked 68 evaluation workspaces. It confirmed 12 direct results, 51 completed requests and five deliberate stops at independent plan review. Those five were follow-up routing trials. Every primary and held-out request completed.

## Cost

| Selected instructions, including startup | 2.2.0 | 2.3 |
|---|---:|---:|
| Startup | 927 | 927 |
| Direct edit | 1,164 | 1,164 |
| Planning | 2,411 | 2,396 |
| Review | 1,453 | 1,453 |

<picture>
  <source media="(max-width: 600px)" srcset="reading23-mobile.svg">
  <img src="reading23.svg" alt="Startup uses 927 tokens. Totals including startup are 1,164 for direct edits, 2,396 for planning and 1,453 for review. Planning uses 15 fewer tokens than in 2.2.">
</picture>

Only relevant work loads the detailed state guidance. The instruction counts use the same tokenizer and section boundaries on both versions. They exclude conversation history, source files, tool output and model-generated tokens.

| Offline command time, median milliseconds | Pairs | 2.2.0 | 2.3 |
|---|---:|---:|---:|
| Direct software finish | 30 | 287.6 | 288.1 |
| One software plan, start, edit and finish | 24 | 460.7 | 464.9 |
| Status | 20 | 148.3 | 149.7 |

Each pair ran against fresh copies. We alternated version order and discarded two warmup pairs per operation. The direct edit used Git and a fixed passing check. The planned feature used one Python command. These are local command timings on one machine during validation. All three medians were within 1% of the baseline. This does not measure total agent latency or token usage. A review or plan correction can cost much more than the command itself.

## Engine and package checks

- The first regression run on unchanged 2.2 reported 17 failures, including subcases. The final suite passed 354 regular tests, including 33 new regressions, and 48 adversarial tests.
- The transition test checks all 49 ordered pairs of task states. A separate local experiment combined eight possible reports for each of two tasks, four result decisions and four receipt conditions. The completion check accepted only the one valid combination of 1,024.
- The initial full run exceeded the source repository's 180-second unit-test limit. The limit for this repository is now 600 seconds. The final regular suite took 311 seconds on the test machine. This change does not affect generated project policies.
- The package passed five fresh installs and 25 upgrade combinations from 1.9.0, 2.0.0, 2.0.1, 2.1.0 and 2.2.0. Each upgrade ran twice. Project settings, owner files, task records and a local reference survived. A temporary home directory confirmed that a second shared skill installation changed no files.
- All 24 archived product plans replayed with matching request lines, task and check signatures, documents, combined checks and review selection. The package checks rejected an unrelated test and a broken deliverable. They accepted the repair.
- GitHub gate checks used temporary repositories and a simulated platform. No live branch rules, user installations or production projects changed.
