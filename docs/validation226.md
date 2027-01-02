# Chimera 2.26 validation

We tested whether an unchanged computation runs again after review and whether a change at the receiver still stops acceptance. We also checked that documentation rules block the right work.

## Six existing suites

One matched local run used the 2.25.0 pilot and the 2.26.0 candidate. Both ran the same six acceptance suites and three mandatory fresh commands. An independent process counter recorded starts. Fixture identities recorded the two review decisions and the witness. The timing includes copying, setup, checks, scripted reviews and final acceptance.

| Measurement | 2.25.0 | 2.26.0 |
|---|---:|---:|
| Setup including copy | 2.201 s | 2.045 s |
| First verification | 115.524 s | 45.684 s |
| Result review | 1.070 s | 1.401 s |
| Verification after review | 117.466 s | 2.974 s |
| Total | 236.263 s | 52.107 s |
| First command launches | 9 | 9 |
| Later command launches | 9 | 3 |

In 2.26 the six independent suites ran in private copies and all six passes were reused after approval. The fresh commands still ran. A transitive helper defect, interrupted work, missing evidence, external changes and a policy reversal have separate controls. For an individual application, check its own inputs and actual costs. Cheap checks can take longer if split.

This comparison isolates a subset of the development workflow. The fixture omitted the repository authority section for scripted approvals. It included the doctor and a built-in link check. It excluded the full unit and adversarial suites, which remain mandatory for the real source project. A transparent launcher counted the nine commands. Script paths, command arguments, timeouts and input settings came from the corresponding source. This single comparison cannot predict a general speedup or total development time.

## Installed model sessions

Sol 6.2 and Astra 6.3 each worked on three matched local requests per version at medium effort. The two versions used identical task inputs for each scenario. The export and receiver trials began after fixed earlier reviews. The model runs were independent sessions. Counters in the check programs recorded separate launches, including calls outside Chimera.

- Both models encountered the 2.25 false blocker on a valid two-sign request with a broad link check and CRLF records. On 2.26 both models finished the request with one run of each individual check and the combined check. Both preserved the records apart from the status change.
- With correct amounts both models accepted the package. When the online receiver multiplied a price by 100 after approval, both rejected the result. Both versions ran only the fresh receiver program in these four trials per version. The export test remained reusable. This is a preservation check, not a new speed gain.
- In two additional 2.26 read-only audits both models identified the receiver as the costliest repeat. Neither launched a check. Both kept the receiver fresh.
- In two additional 2.26 setup trials the agents independently registered checks for a label catalog and printer. Both qualified the catalog and left the printer fresh. We ran each policy on disposable files. The catalog ran once across three finishes. The printer ran three times. Changing a still-online printer to strip leading zeros blocked acceptance in both cases.

In the final read-only pair, Astra used the statistics command and Sol read the underlying log. In one final correct-receiver trial, Sol also read the local setup metadata. That session tests actual execution and the outcome. It is not a blind interpretation test. One setup answer linked the policy at the wrong directory level. We evaluated the actual project file and its replay.

There were 37 sessions. The comparison uses six 2.25 sessions and ten on the final 2.26 installation, including the two audits and two setup trials. No external service or real deployment was used.

| Sum of six completed matched sessions | 2.25.0 | 2.26.0 |
|---|---:|---:|
| Fixture setup before sessions | 9.769 s | 8.186 s |
| Elapsed time in model sessions | 150.755 s | 153.277 s |
| Time inside finish commands | 0.486 s | 0.812 s |
| Visible token estimate | 29,855 | 29,933 |
| Shell commands | 40 | 35 |

The elapsed sum includes engine time. It is not the wall time of concurrent sessions. The visible token estimate uses o200k_base on task text, command inputs and outputs, and assistant messages. It excludes hidden context, reasoning, caching and billing. The model trials did not show a general time or token improvement. The old version skipped work in two cases it blocked incorrectly. The remaining cases were small. The matched comparison has one completed session per model, version and scenario.

## Earlier candidates

The first 2.26 build failed a unit test because the planning guide omitted the explicit `reusable: false` setting. We restored the setting. The next build passed the general tests. Independent result review then reproduced a loss of comments on a task status change. We corrected the field update and the expected record that the reviewer compares. After each change, we repeated the ten candidate sessions, the timed candidate workflow and installation tests. We kept the unchanged 2.25 measurements. The table above compares the final installation with that baseline.

The first candidate took 52.416 seconds in the same controlled experiment. Its six completed matched sessions took 165.394 seconds and used an estimated 30,697 visible tokens. One additional Sol session requested confirmation before running any command, even after clarification. A new session completed that assignment separately. Two preliminary sessions inspected their wrappers directly and one read a global skill. An independent inspection found no extra check launches. The preliminary measurements and the failed start remain separate in the trial data. The second candidate took 50.718 seconds in the controlled run. Its matched sessions took 146.912 seconds and used an estimated 28,684 visible tokens. The direction of the changes in session time and token use varied between builds. Do not treat any sample as a general speed estimate.

## Guard and recovery

The 2.25 pilot failed eight of nine targeted document cases. The ninth is a control for a change that must block. Two more regression tests failed on the second candidate. They check inline and indented comments, a repeated status line in the body and reopening a rejected task. The corrected build passed all eleven cases. The suite checks links that break, rules that require a particular status, file sizes across a set of records, interruption between two status changes and preservation of non-English text and line endings. A separate probe checks whether a previously unreported repeat is now visible. Restoration trials put original files back individually in disposable copies.

The activity summary is advisory. It never certifies a result. An unchanged file revision does not establish that untracked input or a provider stayed the same. Performance verification still depends on the scorer using all relevant observations under comparable conditions.

[Recorded trial data](trials226.json) · [Evidence accounting](../tests/acceptance/test_trials226.py) · [Upgrade guide](upgrade226.md)
