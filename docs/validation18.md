# Chimera 1.8 validation

The baseline was the 1.7.1 checkout at `fbee3c3`. The candidate keeps the existing workflow, approval policy, record formats and project kinds. The changes reduce repeated instructions and make pending work visible.

## Checks on the engine

| Check | 1.7.1 | 1.8.0 |
|---|---:|---:|
| Unit and command tests passed | 192 | 207 |
| Adversarial tests passed | 48 | 48 |

The [15 new tests](../tests/test_v180.py) cover starting a single task, scheduling without approval, shared rules and context limits, complete worker briefs, request verdicts, documentation evidence, routing instructions and interrupted work. Several earlier tests now expect the updated wording for drafts, scheduling and prepared briefs. The previous tests for manual evidence, independent reviewers, frozen criteria, changed scope, regression checks, worktrees, rolling collection and protected branches still run.

The first status change offered result review after individual tasks passed separately. A regression test reproduced the error. The current status command consults the same revision logic as review. It reports a missing combined finish, marks stale evidence and distinguishes a corrected result from the previously rejected revision. Status is advisory. Run the combined finish again after result approval.

## Paired model exercises

We used fresh project directories and fresh Sol 6.2 and Astra 6.3 sessions at medium effort. The same task request went to both versions. We inspected records, saved decisions, code, tests and actual command results. The first 22 sessions include intermediate 1.8 drafts. Eight additional Sol sessions tested the role changes below. Each of the two models ran the first three exercises on both versions. Sol ran the last two on both versions. Six additional product planning sessions tested revisions to the instructions. The sessions tested changes as they were made. We reran the automated suites and text measurements on the final instructions.

| Exercise | What happened |
|---|---|
| Repair a job selector | All four implementations passed 10,885 additional input cases each. They preserved inputs and the signature. Each fixed the stale component description, justified leaving the feature unchanged, left the unrelated writer and its record alone, and failed a regression check when the old code was restored. The extra inputs used string codes. |
| Two public functions in one file | Both versions ordered two tasks on the same file, covered the request including privacy, provided separate and combined checks, and stopped for independent plan review. Models did not implement the functions. We replayed both baseline and both retained candidate plans in disposable copies with a reference implementation, scripted approvals and a separate witness. All four reached `REQUEST VERIFIED`. While awaiting the result decision, 1.7.1 reported no open tasks and 1.8 identified the required review. |
| Misleading passing tests | Both models on both versions rejected a result that selected the last tied maximum and changed the input order. The original project sample passed. Each result decision was saved. |
| Process change with an outstanding pilot | Sol updated the procedure and its existing process record on both versions. The normal handoff, exception path and unchanged booking scope passed the checks. Both stopped at `UNVERIFIED` with the real pilot and owner sign-off pending. |
| Inaccurate public documentation | The function included negative adjustments. Its description said to ignore them. A keyword test passed. Sol rejected the result on both versions after checking the actual behavior and the description. |

The initial review fixtures had a scripted plan decision. Scripted decisions exercise the engine in disposable projects. They provide no evidence of reviewer independence. The defect and inaccurate documentation exercises used actual independent result sessions.

### Why the documentation instruction stayed

We ran the checks written during product planning against one correct example and six separate faults. Each column below counts how many of the two models' check sets rejected each fault.

| Fault | 1.7.1 | First 1.8 draft | Retained 1.8 guidance |
|---|---:|---:|---:|
| Accept a zero value at a strict boundary | 2 | 2 | 2 |
| Disclose a private contact field | 2 | 2 | 2 |
| Change input order in place | 2 | 2 | 2 |
| Omit a public description | 2 | 2 | 2 |
| Substitute unrelated prose | 2 | 0 | 2 |
| Leave only a field name in the description | 1 | 0 | 2 |

The first draft let unrelated text pass. A stronger draft caused both models to require whole sentences and reject valid alternative wording. Another plan used the same record as a frozen acceptance source and an intended documentation target. We kept short guidance on stable sources, complete content and equivalent wording. We also ask reviewers to compare actual behavior with the text. All three columns accepted the correct control with the terms used by the checks. The final Sol plan still searched for specific phrases. Equivalent wording can still fail, and the presence of keywords cannot prove correctness.

## Three-role comparison

We compared two local 1.8.0 builds. The earlier archive had five roles. The current build keeps the Lead, Engineer and Verifier. The former Scout and Maintainer brief options and the optional question argument are removed. A task ID is mandatory. The separate GitHub maintainer permission remains. Saved tasks, records and approvals keep their existing formats.

Four matched pairs used fresh Sol 6.2 sessions at medium effort. Each project used the same user request and starting content in both builds. Leads worked without nested agents in both cases. This compares the resulting work and the issued briefs. It cannot measure the value of a specialist on a much larger job.

| Exercise | Result on both builds |
|---|---|
| Lead investigation and repair | Traced a dashboard alias and a batch export to one shared selector. Both repairs passed 12,440 inputs each through the selector and both callers. Restoring the original file failed the regression check. The component description changed, the feature had a specific reason to remain unchanged, and the callers, archive and writer stayed untouched. |
| Lead process documentation | Updated both the procedure and its existing process record. Checks passed. Only real pilot evidence and owner sign-off remained outstanding. Both results stayed unverified. |
| Independent result review | Sol rejected a misleading public description despite passing project tests. Both decisions referenced the actual tested revision. |
| Engineer documentation | An isolated Engineer received a visitor guide task with a governing rule and after-hours exception. Both removed internal contact details and documented pickup and both return paths. Collection integrated one owned file per project. Both requests verified. |

The five-task command sample fell from 4,434 to 4,199 tokens (5.3%). The entire difference came from shorter Engineer briefs. The coordination guide fell from 1,608 to 1,373 tokens. Startup stayed at 1,649. These figures do not represent total session usage.

We also found a failed brief could create the marker required for manual evidence even when its mandatory context exceeded the budget. The new path stops before writing the marker. It uses the recorded revision for the displayed tag and avoids a second file scan for a started task.

| Median local command duration | Earlier 1.8 | Three roles |
|---|---:|---:|
| Engineer brief, small project | 121.9 ms | 121.9 ms |
| Verifier brief, small project | 123.6 ms | 120.0 ms |
| Engineer brief, 1,000 extra files | 122.2 ms | 122.6 ms |
| Verifier brief, 1,000 extra files | 195.6 ms | 155.4 ms |

We timed a fresh Python process per command on a started document task. The larger fixture added 1,000 files of 1 KiB each. Each row used two warm-up pairs followed by 12 measured pairs in alternating order after the suite stopped. Small changes can be noise. The larger Verifier improvement comes from reusing one scan. This command applies to manual observations. Independent plan and result reviews have separate commands.

## Reading and command output

| Selected text, in tokens | 1.7.1 | 1.8.0 |
|---|---:|---:|
| Fresh software project startup | 1,670 | 1,649 |
| Entire routing guide | 1,100 | 1,242 |
| Entire planning guide | 1,048 | 1,129 |
| Entire command reference | 4,241 | 4,016 |
| Entire coordination guide | 2,996 | 1,373 |
| Five-task plan | 1,273 | 1,094 |
| Batch start | 334 | 124 |
| Five Engineer briefs | 2,670 | 2,380 |
| First combined finish, awaiting review | 503 | 298 |
| Final combined finish | 508 | 303 |
| **Five command groups only** | **5,288** | **4,199** |

The command sample saved 1,089 tokens (20.6%). The plan printed one copy of the shared rule instead of five. Each isolated Engineer still received the full rule. All five task evidence files were present. The sampled commands emitted 20 explicit relay prompts in 1.7.1 and zero in 1.8. These are instructions printed by the tool. They do not measure chat messages. The Lead still owes the user a plan, material updates and the final verdict.

Reading startup plus both entire routing and planning guides costs 202 more tokens in 1.8. The evidence table moved from the command reference into routing. The plan guide now covers source stability and request lines. A short job that reads both guides in full can cost more.

To reproduce, install the normal Python dependencies and `tiktoken` in a test environment. From each source checkout run the same [measurement script](../evals/workflow_cost.py) by its absolute path. It counts text with `o200k_base`, using a fresh software project and a separate five-task document project. The five briefs are generated, with no live worker dispatch.

These trials do not measure end-to-end tokens, elapsed time, cost, user interruptions or performance on large parallel projects. They cannot establish equal reliability for all tasks. Scope changes, manual observations, routing, worktree isolation and parallel collection also have automated coverage. The most useful remaining live test is a larger unfamiliar project with several active workers and a mid-task change.
