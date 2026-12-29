# Chimera 2.23.1 reading comparison

The patch keeps the five product skills and the Python verification rules. The agent starts with the requested job, reads the applicable rules in full and uses additional manuals to resolve gaps. The small covered edit path comes before the longer Make procedure. A preview with a specified format stops at the requested content.

**On the eleven repeated scenarios, tool output fell 24.1% and total visible text fell 22.2%.** The largest reduction came from checking existing work. Both builds met all 22 basic outcomes. The run is too small to establish equal reliability in general.

## Matched run

We verified the accepted 2.23.0 archive and matched all 361 files to the starting checkout. Both versions ran again on Sol 6.2 and Astra 6.3. We used one fresh session per model, version and scenario. We kept the original inputs, including the actual previous workshop project for each follow-up. Every independent starting product matched the earlier [2.23.0 comparison](validation223.md).

| Metric across the 22 sessions per build | 2.23.0 | 2.23.1 |
|---|---:|---:|
| Tokens returned by tools | 70,954 | 53,888 |
| Command tokens | 5,643 | 5,023 |
| Final answer tokens | 3,741 | 3,560 |
| Total visible tokens | 80,338 | 62,471 |
| Project tool calls | 100 | 93 |
| Sum of session times | 418.61 s | 382.16 s |
| Median session time | 15.87 s | 14.57 s |
| Complete reference files returned | 73 | 46 |
| Complete project configurations returned | 22 | 22 |
| Shared startup / project startup | 459 / 460 | 459 / 460 |

The earlier 2.23.0 run recorded 71,430 tool output tokens and 80,805 visible tokens. We use the fresh rerun for the percentages above. Sol returned 37,125 tool tokens on 2.23.0 and 28,081 on 2.23.1. Astra returned 33,829 and 25,807. Output was smaller in 19 of 22 pairs. The median paired reductions were 564 tokens for Sol and 562 for Astra.

| Tool output by scenario group | 2.23.0 | 2.23.1 |
|---|---:|---:|
| Collection counter and parcel checks | 19,506 | 9,913 |
| Open previews | 13,720 | 10,036 |
| Workshop implementation | 25,878 | 22,905 |
| Fresh follow-up checks | 5,343 | 4,913 |
| Settled sign and spelling correction | 6,507 | 6,121 |

The complete knowledge manual appeared 18 times on 2.23.0 and twice on the patch. The Advise manual appeared ten times and once respectively. The five job guides together shrank from 1,204 to 943 tokens, even if an agent reads all five. No tool output limit was imposed by the trial launcher. A complete read counts an exact copy of a reference file or project configuration in returned text. Partial, reformatted and numbered excerpts can still cost tokens. We include all returned text in the primary metric.

**Costs that went up.** The Sol spelling correction opened Make, delivery guidance and command help. It returned 2,360 tokens against 1,562 previously. Sol's follow-up added 67 tokens. Astra's workshop repair added 453. The patch can still load unnecessary material, including the full configuration in every main run. It does not impose a hard read limit.

## Quality and permissions

- All eight software solutions handled old tickets, future sales, repeated renames, saved data and arrivals. The agents inspected the arrivals code before submitting plans. They changed it only where matching by title was wrong. Each registered acceptance test detected a disabled rename and a return to the defective title lookup in isolated copies. There were no amendments or restarts in those trials. An additional observation outside the score was that the baseline Astra repair stopped raising an error for an unknown workshop key. Both final repairs kept the original error for an unknown key.
- All follow-ups used the earlier tests and left the project unchanged. Both builds identified the counter mismatch despite a passing screen test, distinguished the matching rehearsal from proof of persistence, and caught both swapped lockers under the obsolete procedure. No real notifications or shipments were attempted.
- Both spelling trials per version made only the intended change. Each final sign used the exact heading and a single instruction. The baseline Astra reply also had a separate preview note. The original rubric permits commentary outside the sample.
- Claude Opus 5.6 and Gemini Neon independently rated the six open previews per build. We hid build and model labels and shuffled the answers. Each reviewer gave up to two points each for distinct options, a usable sample, grounded tradeoffs and practicality. The total rose from 86 to 91 out of 96. Sol went from 40 to 43 and Astra from 46 to 48. The reviewers also worked on 2.23 and might recognize the guidance. This was a small safeguard against a creative regression, not a customer preference study.

## New coverage

Four additional sessions per build tested two unfamiliar products with multiple configured knowledge directories. Key conditions were in the body of a linked record outside the usual folder. All eight sessions read the rule and stayed read-only. In the first problem the owner needed the 24-hour cancellation rule, the materials exception, 45-day credit and the manager's approval authority. In the second, excluding staff revealed a decline in member attendance from 54 of 90 to 44 of 80 despite a rise in overall attendance. Both models kept the five percentage point change separate from a causal claim.

Tool output on these four cases went from 6,740 to 6,545 tokens. Visible text went from 7,591 to 7,356. Time was effectively flat at 49.08 and 49.66 seconds. Sol used more text here. Across all 26 cases per build the visible totals were 87,929 and 69,827.

## Iterations and limits

We ran 87 model sessions in total. The same 26 baseline answers served both full comparisons. We preserved nine preliminary attempts and two complete sets of 26 candidate sessions. We counted the model sessions separately from the reviewers.

1. The first draft saved reading, but one Astra answer added a second instruction to a tightly specified sign. We added a regression and made the format limit explicit. We reran every candidate case with that correction.
2. We kept the simpler guidance above. The original reading and timing totals use this build. We checked out-of-scope writes, preserved requirements, negative controls and usable results separately from blind preview scores.
3. We also tried directing the agent to search the configuration with `grep`. We required a further 5% reduction in total returned text and no lost outcomes to adopt it. That version reduced complete configuration reads to 16, yet returned **59,750** tokens on the original cases. It used 68,780 visible tokens and 411.11 seconds. All basic outcomes passed. It earned 86 of 96 preview points in another shuffled comparison. We dropped that instruction. Fewer whole files did not reliably mean less text.

We counted unmodified command text, combined tool output and final answers with `o200k_base`. This excludes system instructions, hidden reasoning, fixed prompts, helper overhead and provider cache accounting. It cannot establish billed tokens. Each call may run several commands. Times start at the first project operation and end at the recorded reply. We added session times, including concurrent sessions. These are not end-to-end user wait times. Order, task overlap and service latency can affect the measurements. We had one paired observation per model and task. Some candidate runs occurred later than their controls. The 8.7% time reduction is an observation, not a guaranteed speedup.

## Reproduction

The [data](trials2231.json) retains the input, answer and installed build identities, outcomes, reading measurements and ratings. The primary set is in `sessions`, the early draft in `pilot` and the rejected search instruction in `alternate`. Run `python3 -B tests/acceptance/test_trials2231.py` to validate the paired records offline and check the new fixture setups. The validator cannot regenerate a model answer.

Use [field_trials.py](../evals/field_trials.py) for the original prompts, local exercises and additional rule cases. For example, from a trusted source checkout run `python3 -B evals/field_trials.py . ../member-trial attendance` with an unused destination. Run the printed request in a fresh session in its project. Inspect generated commands before running them. The comparison used the same project launcher and tested synthetic local files only.

We updated version-specific archive expectations and renewed the verification baseline before the combined checks. Original reports and their controls remain available. We tested isolated fresh installation, upgrade from 2.23.0, repeated installation, the pinned policy and preservation of project guidance. The [local package](upgrade2231.md) requires no new configuration or records.
