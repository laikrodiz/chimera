# Chimera 1.8.2 validation

This release shortens the instructions an agent reads before it knows the task. The baseline was the local 1.8.1 archive, SHA-256 `a31c4611cc24641540d1de3320e416855f810d499c1ecc305b1f39499cd1b283`. The engine code is identical except for the version number. No new command, approval setting, project format or role was introduced.

## Where the instructions live

- The [entry skill](../.agents/skills/chimera/SKILL.md) keeps authorization, intent, communication, engineering principles, eligibility for direct work, escalation and the independent review boundary.
- The [common routes](../.agents/skills/chimera/references/routing.md#common-routes) list the evidence for each route. The [planning section](../.agents/skills/chimera/references/plan.md#decompose) now contains the complete local procedure. The Lead reads both before creating tasks. Both sections were already required in 1.8.1. Reload them after a reset.
- A fresh Verifier goes directly to [evidence and reviews](../.agents/skills/chimera/references/cli.md#evidence-and-reviews). This covers omitted evidence, documentation accuracy, original requirements, rejection and executable trials.
- The GitHub workflow keeps its [separate guide](../.agents/skills/chimera/references/guide.md). These local measurements do not measure hosted review time.

## Instruction counts

The [measurement script](../evals/workflow_cost.py) creates a fresh software project named `original`. It counts ordinary tokens with `o200k_base`. Startup includes the installed project instructions, skill and template project description. The last three rows each add complete sections, including subheadings, to startup. The rows overlap.

| Selected text | 1.8.1 | 1.8.2 | Reduction |
|---|---:|---:|---:|
| Entry skill | 1,418 | 682 | 736 |
| Project instructions and description | 232 | 232 | 0 |
| **Startup** | **1,650** | **914** | **44.6%** |
| Startup plus implementation | 1,887 | 1,151 | 39.0% |
| Startup plus common routes and decomposition | 2,349 | 2,250 | 4.2% |
| Startup plus evidence and reviews | 2,178 | 1,483 | 31.9% |

Reading the full routing, planning and command guides with startup costs 7,749 tokens in 1.8.2 and 7,812 in 1.8.1. Reading entire files reduces the benefit. Both versions produced 3,804 tokens of selected command output in the five-task example. The example uses fixture decisions.

These are file and command counts. They exclude policy, task-specific source files, other playbooks, tool overhead, caching and model reasoning. There is no measured percentage for whole-session cost or agent completion time.

To reproduce the file comparison, use the same 1.8.2 script from each source root with PyYAML and tiktoken installed. Run the tests separately.

```sh
python3 /path/to/1.8.2/evals/workflow_cost.py
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests/adversarial
```

## Verification cost

Each case used six alternating pairs of fresh processes on one machine after a verified run. These document projects used built-in checks. Each repeated `finish` had to save passing evidence for every member and any combined check.

| Median command time | 1.8.1 | 1.8.2 |
|---|---:|---:|
| One task without Git | 140.7 ms | 141.4 ms |
| Five tasks without Git | 279.8 ms | 278.6 ms |
| Five tasks with Git | 791.9 ms | 796.0 ms |
| Five tasks with Git and 1,000 extra files | 1,355.6 ms | 1,366.2 ms |

All four medians were within 1% of their baselines. This small sample does not establish a speed change.

## Correctness

The suite includes 220 unit and command tests and 48 adversarial tests. [Four new tests](../tests/test_v182.py) check the startup budget, direct route, accessible Lead and Verifier instructions, and missing reference files. Previous instruction tests now check the sections an agent actually reads. The combined entry skill and project instruction limit fell from 7,500 to 4,300 characters. The installed pair uses 3,718.

Both builds gave the same verdicts on eight direct cases. A covered fix passed. Broken behavior, code with changed tests, a recognized risk, affected documentation, missing coverage and forced independent review blocked direct completion. In both builds a new untested function could pass when a check already covered the file. The Lead must recognize new behavior and open a recorded task. File coverage alone cannot establish that the check exercises it.

## Agent trials

See also the [larger matched study](study182.md) of 12 product requests on Sol 6.2. The individual examples below preceded that study.

The agents used fresh isolated projects. No task prompt told a planner how many tasks or dependencies to create. We used one run per listed condition. These tests can reveal failures without estimating their frequency.

- **Covered repair.** Sol 6.2 and Astra 6.3 each ran once per version. All four corrected the deadline calculation through direct verification. Only the implementation changed. The original check failed before the repair and passed afterward. A separate check tried all integers from −100 through 100.
- **Repair with new tests and stale documentation.** Sol kept a defect affecting two callers in one task. It combined the bug and document routes, corrected the component record and left the excluded writer and archive unchanged. Four tests failed on the original code and passed on the repair. Restoring the original implementation in isolation reproduced the failure. A separate 500 randomized cases passed for the selector and both callers.
- **Small new feature.** Astra 6.3 recorded a new Boolean function in the already covered file. It added acceptance tests and reached request verification. The original check stayed intact. The same 201 inputs passed.
- **Independent review.** On each version a fresh Sol Verifier rejected an inaccurate public description of signed totals despite passing project tests. The task passed its automated check while the request remained pending. Initial plan decisions in these reviewer fixtures were scripted.
- **Process change.** Sol updated the procedure and its process record. The normal and outage checks passed. The missing real pilot and owner sign-off kept the task unverified.
- **Product planning.** The library case required a selector and a counter sharing a file, an independent formatter, public documentation, privacy, integration and two exclusions. An early Sol plan made the formatter depend on the selector solely for an integration test. Isolated execution reproduced the failure. We clarified when sample inputs suffice and where to test real handoffs. A fresh sequential Sol plan and parallel Astra plan both kept just the shared-file dependency. All three task checks could run with only their real prerequisites.
- **Replays.** Disposable copies of the baseline and revised plans used reference implementations and scripted review decisions. The sequential runs and a parallel run with reverse collection passed combined verification. All blocked a subsequent unrelated edit. These exercises test the engine and handoffs. Scripted decisions do not measure reviewer judgment.

## Sensitivity of the generated tests

We ran each generated product command suite against a correct implementation and 14 single changes. These include selection, order, duplicates, mutation, exact grouping, formatting, privacy in returned data and console output, and missing or misleading function documentation. All suites accepted the control. This table measures the generated commands alone. Built-in component documentation checks and the separate result review are outside these counts.

| Planning session | Defects detected | What the commands missed |
|---|---:|---|
| Sol 6.2, 1.8.1 | 13/14 | Misleading description |
| Sol, first 1.8.2 draft | 11/14 | Console disclosure, absent and misleading docstrings |
| Sol, after dependency clarification | 11/14 | Console disclosure, absent and misleading docstrings |
| Astra 6.3, after dependency clarification | 13/14 | Misleading description |
| Sol, final 1.8.2 instructions | 12/14 | Reversed output and misleading description |

The first two Sol candidate plans used separate component records for documentation. The request allowed that choice. Removing a docstring tests a different documentation location. One generated test case used a symmetric sequence, so a reversed result passed. We put the reversed implementation into another disposable copy with the final Sol plan and its actual tests. All ten catalogue tests and the due-date check passed. A fresh Sol Verifier received the original request without a hint about the defect. Its independent witness used an asymmetric sequence, detected the reversal and recorded a rejection. The request remained pending.

The routing guide now calls for testing synthetic private values on every output channel. The final Sol product plan kept the same three tasks, the correct dependency and separate checks. Its automated checks caught the console disclosure. In a separate single-feature privacy trial, Sol selected privacy and waited for plan review. Its generated checks accepted the control and rejected all five leaks introduced separately in the result, standard output, standard error, application log and warnings.

These observations do not establish equal model precision across projects. Both live independent review sessions for the pricing example detected the false documentation. The generated product tests themselves varied even with the same model and request.

## Installation

The packaged source was extracted and compared byte for byte with the checkout. The installer created a fresh software project. Each of the software, document, research, process and general fixtures upgraded twice from each of 1.7.1 and 1.8.1. The checks confirmed the new entry skill and guides were installed, the project configuration and existing records stayed intact, and project diagnostics passed.
