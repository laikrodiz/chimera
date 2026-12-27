# Chimera 2.14 validation

The selected version puts a short instruction in [planning](../.agents/skills/chimera/references/plan.md#decompose).
Before repeating a step or assigning it to others, look for a suitable tool.
If a script would save work, prove one example and automate the predictable part.
Validate the output before replacing existing files. Keep decisions and approvals with their owners.

The [steering guide](../.agents/skills/chimera/references/principles.md)
links 17 names to 18 sections. The source checks resolve the links and test
positive and negative cues. In 60 existing queries, the suggested sections and
their order matched 2.13. The comparison used 11 router scenarios, 44 playbook
descriptions and five path cases. Suggestions still depend on wording.
For example, `impact --situation "repeated failures"` returned no suggestion
in this test. The routing guide directs repeated failures to diagnosis.
There is no new runtime detector, agent, log or required verification step
for users.

## What we measured

We tested Sol 6.2 and Astra 6.3 in fresh sessions on disposable local projects.
Each version got two prompt variants per model. The first mentions last
month's manual work. The second gives a less explicit handoff. Both authorize
a tool and an operating note. The agents saw the local project. They did not
get the comparison labels, scores, other sessions or our preferred strategy.

- **Main** counts groups that passed every artifact and replay check. Each
  group includes a one-word fix, advice without edits, a recurring report,
  a current guest-list command beside a retired one, and advice on dividing
  work. We inspected the recommendations, authority boundaries and files.
- **Next** uses a fresh agent with different input and a new control file.
  It must use the existing tool without edits and get a new verified result.
- **Pair** uses two actual Engineers, one per model. Each got an exclusive
  file and a shared read-only utility. Collection checked both outputs together.
  We checked removal of the worker copies. The startup pilot omitted this run.

The startup and draft pilots moved the same sentence between the main skill
and planning. The final planning variant adds guidance about safe replacement
and when to use temporary storage.

| Version | Main | Next | Pair | Startup | Plan | Calls | Main tokens | Range | Next tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2.13 | 4/4 | 2/2 | 1/1 | 461 | 1690 | 35 | 7855 | 1021–3455 | 1297 |
| startup | 4/4 | 2/2 | — | 484 | 1713 | 26 | 3237 | 604–1291 | 1696 |
| draft | 3/4 | 2/2 | 1/1 | 461 | 1712 | 28 | 4564 | 590–1585 | 2446 |
| planning | 4/4 | 2/2 | 1/1 | 461 | 1712 | 27 | 3307 | 636–1064 | 2977 |

Startup and Plan count the corresponding readings in a fresh software install
using [workflow_cost.py](../evals/workflow_cost.py). Startup includes the
orientation, agent entry and main skill. Plan adds common routes and task
decomposition. All reference files together grew from 10,726 to 11,086 tokens.
The named steering guide is optional.

Calls are Chimera invocations across four main sessions. Main and Next
tokens count command output, including failed attempts, using `o200k_base`.
Range shows the smallest and largest main session. These measurements exclude
reasoning, file reads, model replies, other shell output and reviewer work.
They cannot establish overall token savings. The final handoffs used more help
and status commands. One asked for a handoff before a new plan existed.
Total main command time was 15.105 seconds on 2.13 and 14.749 seconds on the
final version. Machine load varied. Elapsed intervals exclude work before the
first and after the last command and include scheduling delays. We found no
reliable speed advantage.

## What failed and what we changed

All versions solved the original reporting problem. We then copied each
generated tool into a separate directory. We tried a new period twice,
changed the input without changing the control, and finally supplied the
matching control. All 16 procedures stopped on the mismatch. In the draft,
one Sol tool replaced the previous file before the separate check rejected
the result. This additional check lowered the draft score to 3/4. Two pilot
sessions also tried to allocate task scratch space after completion.

We added short instructions to [automation](../.agents/skills/chimera/references/build.md#automate).
Stage and validate output first. Run scratch trials while the task is active.
In four new sessions all four tools preserved the prior file and recovered
when the correct input pair arrived. This small, related sample cannot
establish general reliability or prove that the wording caused the difference.

The final Sol run named `basil` saved a literal `\x27` for one apostrophe in
the request. The engine refused a duplicate plan. The requested output and
authority stayed correct. Artifact scores do not measure verbatim transcription.
All task approvals remained with the controller. Skill reads and execution of
the saved tool in a new session include agent self-reports. The file hashes and
check records establish what changed and what passed. They cannot establish
the order of an agent's reasoning.

## Review and reproduction

Opus rejected the first plan. We separated the runner prerequisite from the
guidance, required per-trial measurements and moved final signoff outside the
reviewed files. Opus approved the revised plan. Neon asked for true second
sessions, negative examples and checks for broken section links. Neon also
found two runner errors. The runner now rejects expected failures and separates
its summary from partial test output. The release command refuses empty or
skipped adversarial runs and unknown public files. It checks the output parent
before starting verification. Opus found that unexpected trial files could
stop packaging after the entire suite had run. The command now lists all
unexpected inputs before starting the suite and checks them again when
packaging. We added a regression for the command itself, including pending
reviews, incomplete proof and edits after approval.

The source policy still runs the adversarial command separately and names
`evals/**` broadly under unit coverage. This request requires dedicated
acceptance and integration tests for the new scripts. Unit discovery alone
does not exercise all evaluation tools. The source policy requires fresh checks
when closing after independent review. An already verified, unchanged request
can proceed directly to [local preparation](release.md). The measured baseline
passed 862 unit and 48 adversarial tests with zero skips on Python 3.14.5,
macOS on Apple silicon. The worker tests use temporary homes. Test discovery
and the adversarial command run on the trusted checkout.

Run `python3 evals/procedures.py` to validate and summarize the
[trial records](trials214.json). Use `--make NEW_DIRECTORY --period 3` or
`--period 8` to generate the four sample projects. Run new trials with fresh
sessions and grade the actual deliverables separately. The fixtures turn off
independent review for these small document tasks. This development request
retains separate plan and result reviews. Final verification and archive
checksums belong to the separate delivery evidence.
