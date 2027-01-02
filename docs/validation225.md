# Chimera 2.25 validation

We tested three failure modes. A late failure could start a needless combined check. A new observation on a guide could repeat an unrelated computation. A comparison that showed no gain could receive approval.

## Prove each fault before changing the engine

We froze [19 ordering cases](../tests/acceptance/test_order225.py), [4 observation cases](../tests/acceptance/test_notes225.py) and [16 comparison cases](../tests/acceptance/test_claims225.py). We ran these external scripts against the published 2.24.0 source archive on Linux. The [trial data](trials225.json) records the source, test archive and individual file digests.

The old version passed 17 and failed 22. There were no setup errors or skips. Eight failures concerned ordering or inaccurate reporting. One concerned an extra launch. Nine granted completion for invalid gains. Another approved a review that described the gain as unproven. Three concerned interfaces that the old version did not support. The last three measure missing features.

The candidate must pass the same 39 cases. Additional tests challenge lost or replaced evidence, a failed prerequisite, concurrent failures, overlapping check roles, interrupted verification, late defect restoration, contradictory log entries, a stale comparison after review and a changing task input. Four older status tests now establish a real prior acceptance before testing a reader. Their original positive and negative assertions remain. The interrupted recovery test now fails the combined check before interrupting the next attempt.

## Independent challenge

The first candidate passed the frozen cases. An independent reviewer then reproduced a false approval. A built-in check could read an active task record before the combined run changed it to accepted. We reproduced the error with exact and wildcard file selectors. The failure also affected required project and document integration checks. The corrected engine checks these inputs before any command starts. The [status tests](../tests/test_v2120.py) include a launch marker and check that no request receipt exists.

We retained the earlier candidate sessions under `earlier_candidate` and repeated the candidate sessions on the corrected installation. Three exploratory sessions on an intermediate guard stopped being comparable when the shared checks also required a fix. We excluded them from both sets of results.

## Matched agent sessions

Each model ran eight cases once on each installed version. Sol 6.2 and Astra 6.3 used medium effort. The [fixture and scoring code](../tests/acceptance/test_trials225.py) starts each case with an active plan or an existing handoff. Setup and synthetic earlier reviews are outside the timed sessions. The sessions include the agents' reads, work, verification, responses and any clarification. Both versions ran locally. No production service was involved.

| For 16 sessions per version | 2.24.0 | 2.25.0 |
|---|---:|---:|
| Correct acceptance or blocking decision | 16 | 16 |
| Registered check processes that actually started | 29 | 26 |
| Of those, calls outside the engine | 4 | 0 |
| Independent result review sessions | 4 | 4 |
| Combined runs in the two late-failure cases | 2 | 0 |
| Fresh checks after approval, open and closed service | 4 | 4 |
| Sum of elapsed seconds across sessions | 427.70 | 402.46 |
| Visible tokens | 86,800 | 95,834 |
| Command events | 100 | 102 |

Launch counters in the scripts measure work that the engine may not see. An old-version agent ran all four checks directly for a read-only request. A different old-version run reported a deferred check that had already executed. Each new-version build ran three task checks, then one combined check. In the late-failure case the combined workload compresses and reads back eight one-megabyte blocks. This measures launch avoidance, not a production duration. When an agent asked about the no-edit instruction, it received confirmation that the requested operation may write its ordinary workflow logs.

Both versions' independent reviewers rejected a tie and a faster result at a lighter load. Those review fixtures deliberately use a weak legacy check. They test reviewer judgment. The separate frozen suite tests the engine's stricter numerical contract. Without a declared `improve` condition, the engine cannot infer a required gain from text alone.

## Reuse and freshness

The first guide trials changed the command environment between setup and the agent session. Both versions repeated the table check. We retained those trials. In four additional sessions we held the environment constant. With only a new guide and observation, the old version launched both table checks and the candidate launched neither. Both versions still required a new result review. The extra sessions are in `guide_controls` and excluded from the table.

We also evaluated the proposed shortcut of skipping fresh checks on unchanged files. We ran every mandatory check. Of four post-approval checks per version, two confirmed the same result and two caught a provider failure with unchanged project files. Skipping the checks would have falsely approved both failures. The shortcut remains disabled.

The recorded token estimate uses o200k_base on the visible command inputs, command outputs and assistant messages. It excludes hidden context, reasoning, caching and provider overhead. Times run from session creation through the last recorded event. Their sum counts overlapping sessions separately. The sample is too small to claim a general speed, cost or model-quality improvement. See [upgrade notes](upgrade225.md) for what changes in an existing project.
