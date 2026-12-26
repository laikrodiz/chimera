# How we tested Chimera 2.8

The local checker prepared independent assignments and tested incoming changes faster in controlled trials. The four complete project runs gave mixed results. The time you save will depend on the checks you can run together and how much review and rework the project needs.

## What we checked

- The complete suite passed 602 tests with no skips. The [coordination tests](../tests/test_v280.py) cover blocked assignments, changed inputs, overlapping file ownership, interruptions, repeated checks and commands that must run alone.
- All 60 routing comparisons matched [the 2.6.0 baseline](https://github.com/laikrodiz/chimera/commit/e59e537a4e23dce0f0c5bdb98554efa282eb89e2). This compares the rules the checker suggests. The Lead still has to recognize which rules apply.
- Fresh installations passed for software, documents, processes, research and general projects. We tested upgrades from 2.6 and the 2.7 candidate. Previews left files unchanged, upgrades preserved project settings, and a second upgrade made no further changes.

## What the agent reads

We counted text with the same [measurement script](../evals/workflow_cost.py) and the `o200k_base` tokenizer on both versions.

| Instruction text | 2.6.0 | 2.8.0 |
|---|---:|---:|
| New project startup | 935 | 461 |
| Planning, including startup | 2,247 | 1,493 |
| Review, including startup | 1,325 | 672 |
| Full project skill library | 29,272 | 11,057 |

The full library includes reference guides and templates. An agent reads only the sections it needs. These figures do not measure total session tokens, model reasoning or billing. An upgraded project keeps its own startup files, so its counts can differ.

The [review changes](upgrade27.md) were also tested before the coordination work. In 36 matched pairs of blind result reviews, the 2.7 candidate and its compact control each rejected 24 defective results and accepted 12 correct ones. Median paired review time rose 1.1%, missing the 15% reduction target. Reviewers saved an executable failure in 16 of 24 candidate rejections and 19 of 24 control rejections. All rejections identified the defect.

## Local operations

We used the 2.7 candidate as the control to isolate the changes to [preparation and collection](upgrade28.md). The two builds used identical approved plans and the same machine. Each row gives the median of five runs per build, alternating the order. Times include command startup and file copying.

| Operation | 2.7 candidate | 2.8.0 |
|---|---:|---:|
| Prepare two Engineers | 0.783 s | 0.250 s |
| Prepare five Engineers | 1.434 s | 0.414 s |
| Collect one change with four independent commands | 5.098 s | 2.693 s |

We compared the assignments and complete briefs. Preparation took one command in 2.8 for either team size. The host still had to launch the agents.

Collection ran eight tests in four commands before copying and again afterward. The commands were marked safe to run together. Both versions blocked a defective submission before copying. A check already running in a parallel group may finish after another check fails.

## Complete project trials

Each team received the same test project with code and a staff procedure. The assignment required two concurrent Engineers. Separate agents reviewed the plan and the result. We timed each run from launch to the saved verification record, including startup, waiting, handoffs and corrections.

| Model | 2.7 candidate | 2.8.0 |
|---|---:|---:|
| Sol 6.2 | 456.4 s | 468.2 s |
| Astra 6.3 | 305.4 s | 292.8 s |

Both 2.8 teams used `wave --prepare`. All four teams reached `REQUEST VERIFIED`. In the Sol 2.8 run, the first result reviewer caught a missing instruction in the staff procedure after the automated checks passed. The Lead corrected it and a fresh reviewer approved the result.

Each delivery passed the same 512 additional cases. We then changed three code behaviors and one business rule in separate copies of each delivery. All 16 changes blocked reuse of the earlier result, including all eight changes on 2.8.

These trials used one project per model and version. They cannot establish a typical delivery time, a general error rate or how often an agent will choose to delegate on its own.
