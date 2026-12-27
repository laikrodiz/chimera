# Chimera 2.11 verification trials

The main measure is the number of project check processes that actually started. A second consumer of a result can still have a separate acceptance criterion, coverage rule or waiver. The trials also checked what prevents reuse. See [policy and upgrade instructions](upgrade211.md).

## Comparison with 2.10.1

The same scripts and policy ran in disposable projects on macOS with Python 3.14. Both versions received the same deterministic check declarations. Version 2.10.1 ignores the new keys. Each software request still needed its own plan decision, an executed witness, a separate result decision and a final combined finish.

| Project check launches | 2.10.1 | 2.11.0 |
|---|---:|---:|
| Two tasks, four checks, including confirmations after review | 8 | 4 |
| Same tasks with an early combined preview | 11 | 4 |
| Two isolated Engineers, staging, collection and final integration | 16 | 10 |
| Two-file repair including clean and restored controls | 8 | 4 |
| Two tasks and a project-wide requirement in one GitHub gate simulation | 3 | 1 |

These are separate scenarios. Counts exclude the independent witness, environment queries, and the Chimera commands themselves. The gate trial ran locally in both full and checks-only mode. Each new gate executed its own check. The Engineer trial retained four staging checks and four installed checks. After the second collection, the first task saw changed inputs and the integration check ran for the first time.

For the repair, there were two successful executions on the repaired version, one in the working tree and one in isolation. Each of the two restored defects had to fail separately. A pass in the working tree alone could never satisfy these controls.

In the environment trial, the same version command ran eight times instead of nine from the first finish through delivery. The final confirmation needed one current reading. Status ran none. Measurements on either side of code execution, independent review and delivery remain separate.

## Time and instruction size

Five runs per version alternated the order of the two-task early-preview trial. The checks were small Python assertions. No delay was added. The median time from preview through final confirmation was 1.533 seconds on 2.10.1 and 1.366 seconds on 2.11.0. The final confirmation took 0.296 and 0.210 seconds respectively. The trial included scripted review actions. It did not measure model inference, network transfer or a real deployment.

The [instruction measurement](../evals/workflow_cost.py) uses the o200k_base tokenizer. Installed startup stayed at 461 tokens. The selected planning text went from 1,643 to 1,639 tokens. Review instructions stayed at 672 tokens. The references contain additional guidance on reusable commands and delivery. These measurements do not establish a saving in total model tokens.

## Independent model trials

Sol 6.2 and Astra 6.3 wrote and executed separate command-line trials. Test identities and approvals were simulated to check the engine's behavior. No live project was changed.

**Sol 6.2.** Two previews and two combined finishes used 20 project check launches on the baseline and seven on the corrected candidate. A command also used under a second name ran once instead of six times. The external service control ran twice in both versions. Missing linked documentation stopped completion before any finish checks. The trial also rejected changed contracts, changed tests, missing approvals and a failed service check.

Sol found that a preliminary build missed a directory permission change. The corrected engine blocked delivery after a private directory changed from mode 0700 to 0755. In a separate build trial a modified output mode forced a rebuild. Altered package contents blocked delivery. The recovery instruction now lists all task IDs.

**Astra 6.3.** A verified command ran once across preview, review and repeated confirmations. Three concurrent previews shared a single successful execution. A damaged receipt and a changed version probe forced new executions. Astra also replaced a tool while preserving its file size and timestamp, then removed execute permission from another tool in an ignored directory. Both cases escaped detection in the first candidate. The corrected engine blocked both deliveries. A changed environment variable or executable also stopped delivery directly after acceptance.

## Regression and compatibility

All 700 baseline tests passed before implementation. All 725 tests passed on the 2.11 release tree with no skips. The [25 additional regressions](../tests/test_v2110.py) cover reuse, invalidation, approvals, delivery, documentation, build products, restoration and GitHub checks. Existing tests are unchanged.

All 60 routing comparisons matched. Installation and upgrade checks covered five project types and upgrades from 2.6.0, 2.8.0, 2.8.1, 2.9.0, 2.9.1 and 2.10.1. The checks used temporary home directories.

## Limits

Chimera cannot infer every input of arbitrary code. An incorrect declaration can hide an undeclared external dependency. In 2.11.0, omitting the field kept uncertain checks fresh. In [2.11.1](validation2111.md), use `reusable: false`. Local evidence assumes a trusted project and users. Concurrent sharing was exercised on macOS. No live GitHub gate, remote deployment, cross-machine cache or production performance claim is part of these trials.
