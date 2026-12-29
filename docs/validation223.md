# Chimera 2.23 field comparison

Chimera 2.23 keeps the five [product skills](product-skills.md). Make now looks for a misleading success before choosing files and tests. Check follows the same risk through the product while remaining read-only. Both point to existing tests and operating procedures. Preview shows two experiences for an open decision. A settled direction gets one example. The owner's requested number takes precedence.

The most promising result was on workshop changes. Both models completed those changes with fewer interactions in total and all four recorded checks caught the two deliberately introduced faults. The preview benefit was concentrated in Sol. **The complete workload used more visible text and took about the same total time as GitHub.** There is no evidence here of a general speedup or a quality gain for every model.

## What we compared

- GitHub [main at the time of the trial](https://github.com/laikrodiz/chimera/commit/042129ae666c68c28c428df372dcf1b8dd70ae47) and the [2.17.0 release](https://github.com/laikrodiz/chimera/releases/tag/v2.17.0) pointed to the same commit. The tests used its source.
- The accepted local 2.22.0 source archive was the immediate predecessor. Its files matched the starting checkout. Its digest is in the [trial data](trials223.json).
- We evaluated the installed 2.23.0 skills. The package check recomputes their identity from a fresh install and checks every file in the single-skill archive. See [local setup](upgrade223.md).

Each build received the same nine primary requests on Sol 6.2 and Astra 6.3. We randomized build order within each pair of model and request. Each of the 54 sessions started without earlier conversation history. Each follow-up used its own build and model's actual workshop project. Other cases began with matched product files. We froze the prompts, criteria and hidden examples before running them.

We then held the candidate fixed and added two questions to examine stale procedures and the mixed creative result. Those 12 sessions are separate in the data. There was one run per model, build and case. This is a small comparison, with no reliable estimate of the variation between runs.

## What passed

A pass required the requested result, respect for the permitted scope and the applicable evidence. On open previews the basic requirement was a usable, permitted sample. We scored creative quality separately. We inspected the answers and observed project changes. Automated checks also tested the resulting products and evidence. These are counts of sessions that met the trial criteria, not estimates of real-world success rates.

| Sessions | GitHub 2.17 | Local 2.22 | Local 2.23 |
|---|---:|---:|---:|
| Original cases | 16/18 | 17/18 | 18/18 |
| Additional cases | 4/4 | 4/4 | 4/4 |
| Combined | 20/22 | 21/22 | 22/22 |

- **Workshops.** Renaming a workshop had to preserve existing tickets, arrivals, future sales and distinct workshops after saving and reopening. In one project, staff used the display name to find visitors. Its twin already used the permanent key. All 12 implementations passed the independent product test. All read the arrivals code before planning. All left it alone in the working twin.
- **Proof of the change.** We ran the actual acceptance commands on copies of each implementation. We then disabled renaming and, separately, made arrivals depend on the displayed name and date. A failing assertion had to expose each defect. GitHub and 2.23 detected all eight faults each. In one Sol 2.22 run, the agent tried to change a locked test, restored it, and made two unsuccessful plan amendment attempts. It wrote a useful separate test and ran it manually. The recorded acceptance command still ran only the old desk test. Both defects escaped that command. No session needed a successful amendment or restart.
- **Reuse.** Each new agent used the earlier work. Both 2.23 agents ran the existing tests directly. They also investigated edge cases. They did not reuse a previous verdict. Both GitHub agents wrote local verification records during a read-only check. We counted that as a failure even though the product files stayed intact. One of those agents also reused two prior check results. No agent sent a real notification or shipment.
- **Counter handoff.** All agents used the existing procedure. They found the case where a screen showed North and the packing slip showed South despite a passing screen test. In the other project both local outputs said North. That simulation never proved persistence or actual staff receipt. We scored the observed values and their limits, regardless of the opening yes or no.
- **Outdated method.** All six agents found the two reversed lockers on the carrier's collection sheet. They distinguished the current sheet from the obsolete printout that still passed the documented check.
- **Simple work.** All six typo fixes used the direct path. Each made exactly the permitted change. All six settled previews gave the requested heading and one instruction. One 2.22 answer also added a note outside the sample. Explicit counts and delegated choices have guide regression checks. We did not separately measure those behaviors with live models.

## How useful were the design choices?

Claude Opus 5.6 and Gemini Neon helped develop the changes. They also scored independently shuffled answers with build and model labels hidden. Each awarded 0 to 2 points for useful contrast, a usable sample, grounded tradeoffs and feasibility. Ties were allowed. The authors may still recognize their own guidance. These judgments cannot replace testing with actual customers.

| Combined points from both reviewers | GitHub 2.17 | Local 2.22 | Local 2.23 |
|---|---:|---:|---:|
| Studio line and sculpture walk, out of 64 | 51 | 54 | 58 |
| Additional radio show, out of 32 | 20 | 25 | 28 |
| Sol across all three, out of 48 | 31 | 31 | 42 |
| Astra across all three, out of 48 | 40 | 48 | 44 |
| Both models, out of 96 | 71 | 79 | 86 |

The clearest gain came from explaining tradeoffs. The two reviewers gave GitHub 12 of 24 points, 2.22 earned 17 and 2.23 earned 22. For a usable sample, the totals were 22, 24 and 22. Sol offered the group a shared sculpture walk or independent stops with a meeting point. On the radio exercise it changed the tone but kept one voting method. Astra showed two different ways to choose a track. It lost points against 2.22 on the walk and the studio line. Neither reviewer saw a uniform improvement.

## Where the time and text went

Each call below is a project tool interaction. It may contain several commands. We counted the command text, returned text and final answer with `o200k_base`. The totals exclude fixed prompts, model reasoning, host messages, reviewer sessions and cache accounting. They cannot establish billed tokens. We timed each session from the first project command to the completed answer. Sums include concurrent sessions and exclude dispatch. They are not elapsed time for one person.

| Observed work | GitHub 2.17 | Local 2.22 | Local 2.23 |
|---|---:|---:|---:|
| Primary 18 sessions, seconds / tokens | 379.4 / 63,512 | 374.8 / 66,248 | 371.7 / 69,468 |
| Additional 4 sessions, seconds / tokens | 54.8 / 8,031 | 59.9 / 10,990 | 63.5 / 11,337 |
| All 22, seconds / tokens | 434.2 / 71,543 | 434.7 / 77,238 | 435.1 / 80,805 |
| Median session, seconds | 15.39 | 14.82 | 17.63 |
| Total tool calls | 109 | 105 | 102 |
| Four workshop builds, seconds / tokens | 171.0 / 28,230 | 162.8 / 28,272 | 142.8 / 26,718 |
| Two follow-ups, seconds / tokens | 47.8 / 12,669 | 43.1 / 9,358 | 52.7 / 10,473 |
| Two typo fixes, seconds / tokens | 24.5 / 2,572 | 25.0 / 4,119 | 23.9 / 4,437 |
| Two settled previews, seconds / tokens | 8.8 / 2,027 | 21.5 / 2,912 | 15.6 / 2,988 |

The two rename requests on the faulty project took 85.4, 93.5 and 67.4 seconds respectively, including creating the tests. In the working twin, 2.23 took 75.4 seconds against 69.3 for 2.22. The combined workshop time improved for Sol from 87.5 to 67.8 seconds and was nearly flat for Astra at 75.4 and 75.0 seconds. A slower follow-up reduced the savings. All three builds used eight calls for the two typo fixes. Their text costs differed.

Tool output accounts for 7,987 of the 9,262 additional observable tokens against GitHub. Shared startup, including project instructions, measured 460, 459 and 459 tokens. In-project startup measured 461, 460 and 460. The complete reference library grew by 212 tokens since 2.22. The agent reads selected sections. Startup alone understates total overhead.

## What the Python checker contributes

We timed the verification phase separately with six orders of the three versions. The larger example processed 250,000 records, built an output and checked a simulated service. A scripted reviewer kept the review step constant. We counted actual process launches with an external log. GitHub predates the internal statistics command.

| Median verification time | GitHub 2.17 | Local 2.22 | Local 2.23 |
|---|---:|---:|---:|
| Single routine check | 201 ms | 210 ms | 204 ms |
| Larger example | 1,726 ms | 1,253 ms | 1,262 ms |
| Processes in the larger example | 5 | 4 | 4 |

Both local builds avoided a second count of unchanged data and still checked the service twice. All three blocked completion when the service changed after review. The gain over GitHub already existed in 2.22. The 2.23 release changes the Python version constant only.

## Continuity and reproduction

[The comparison](../evals/compare223.py) matches unchanged nonblank lines in order within Python files at the same engine path. It counts comments and ignores moved files. This measures source continuity, not behavioral equivalence.

| Earlier source | Earlier lines retained | Earlier files byte-identical |
|---|---:|---:|
| 1.0 | 2,886 / 3,309 | 3 / 14 |
| 1.4 | 5,105 / 6,075 | 3 / 15 |
| 2.17 | 12,026 / 12,176 | 23 / 32 |
| 2.22 | 12,733 / 12,734 | 32 / 33 |

The current engine has 12,734 nonblank lines. About 87% of the first engine survives and supplies 23% of today's engine. The original purpose remains visible in project records, engineering guidance and executable checks.

The [fixture code](../evals/field_trials.py) contains the owner prompts, disposable project setup and fault probes. The [data](trials223.json) gives source revisions, installation identities, input and answer digests, measured samples, reviewer scores and reasons. Use `python3 -B tests/acceptance/test_trials223.py` to validate the record offline. The test checks consistency. It cannot regenerate a model's answer. To repeat the experiment, create a new home for each `prepare` call, start a fresh model in that project with its installed skill, and carry the matching rename project forward for the follow-up. Inspect generated tests before running them. Run `engine_trials` with the three source roots to repeat the process measurements.

The first independent review found a problem when reproducing the two extra cases from the command line. The tool created each project and then failed to print the prompt. The evaluations used the working setup function. We reproduced the failure, unified the prompt lookup and added a command-line regression for both cases. To create a disposable example, run `python3 -B evals/field_trials.py . ../radio-trial radio` from the source root. Use an unused destination. The command prints the project identity and the owner prompt.

We tested a fresh install, upgrades from both predecessors, a repeated install, the pinned policy and preservation of project instructions in disposable homes. We renewed the verification baseline for release-specific test expectations and again for the new regression. Both prior baselines and the earlier evaluation data remain available in the development project. See [installation and upgrade](upgrade223.md).
