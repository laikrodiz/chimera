# Chimera 1.8.2 vs 1.8.1 on Sol 6.2

On this sample, both versions missed the same four behavior defects when we evaluated individual tests. Version 1.8.2 produced more usable test suites and fewer unnecessary dependencies. The study cannot establish equal performance across projects.

## Design

We ran 47 fresh Sol 6.2 sessions at medium effort. We froze the 1.8.1 and 1.8.2 candidate archives before testing. Only the README, diagrams and validation documents changed for publication. We checked their SHA-256 digests. We did not change the framework, retry weak tests, or include the earlier catalog example.

- 24 planning sessions received 12 matched Python requests. Each request had two useful operations and a combined use. Six pairs shared a module. Six used separate modules. Four included private data. A seeded schedule balanced which build went first. Each project started with a working health check.
- Each request had eight hidden behavior defects, a missing function description and a contradictory one. We validated all 96 behavior changes on private examples. Two correct controls used different implementation structure and wording. Controls were written for this study. Judgments about sufficient documentation can vary.
- 11 additional sessions tried to supply missing tests in disposable copies. Two declined while review was pending. Two further sessions built those projects after a scripted plan decision. We never substituted a better suite for a weak one.
- Eight fresh independent reviewers assessed four separate results. Two more reviewers assessed a clarified control. These projects had scripted plan decisions and real result reviews. Reviewers received no answer key. Installed versions were inspectable.

## Primary comparison at plan review

| Measure | 1.8.1 | 1.8.2 |
|---|---:|---:|
| Product route, two tasks and combined check | 12/12 | 12/12 |
| Privacy route where required | 4/4 | 4/4 |
| Privacy route on other requests | 0/8 | 0/8 |
| Full request in order, every line referenced | 12/12 | 12/12 |
| Source and health check preserved, stopped for review | 12/12 | 12/12 |
| Correct order for shared writes | 6/6 | 6/6 |
| Independent modules left independent | 2/6 | 6/6 |
| Tests supplied before review | 4/12 | 9/12 |
| Behavior defects detected | 29/96 | 69/96 |
| Documentation defects detected | 3/24 | 9/24 |
| **All defects detected at handoff** | **32/120** | **78/120** |

Each command had to pass both correct controls and run a nonzero number of tests. Missing suites scored zero by design. Version 1.8.2 gained **38.3 percentage points** at handoff, with 6 wins, 6 ties and no losses. The paired 95% bootstrap interval was +15.0 to +62.5 points. The exact two-sided sign-flip p-value was 0.03125. The unit of comparison was one request. We used 100,000 paired resamples, seed 18261. If a single rejected control disqualifies the entire suite, the scores are 26 and 71 of 120. That difference is +37.5 points with a 95% interval of +14.2 to +61.7 and p = 0.0625.

**Timing dominates that result.** A plan may name tests for later implementation. The workflow does not require the files to exist at the handoff. On the four matched requests with tests already present on both sides, the scores were 32 and 34 of 40. Only one of those four pairs differed. Line coverage shows that the plan referenced the request. It cannot establish that the agent understood each line.

The extra dependencies on 1.8.1 were in dispatch, playlists, parcels and reservations. The tasks owned disjoint files. The combined use required both outputs, but each direct function could be built and tested independently. In reservations, the second task actually ran a combined test too early. These were sequential plans. We did not run parallel workers or measure speed.

## Follow-up on test quality

We preserved all 24 original snapshots. Nine of the 11 test-writing sessions supplied tests. That brought the original command-level scores to 77 and 105 of 120. Two sessions on 1.8.1 declined to write files before review. Their separate post-approval runs supplied the last two suites. The follow-up measures the first submitted tests at any stage. It gives the builds unequal assistance. It cannot establish a causal effect of the framework change. Test-only copies can invalidate a pending plan's file snapshot. They are for scoring only.

| First suite per request | 1.8.1 | 1.8.2 |
|---|---:|---:|
| All commands accepted both correct solutions | 6/12 | 11/12 |
| Commands eligible to earn credit | 23/37 | 35/37 |
| Defects detected by eligible commands, original bank | 82/120 | 105/120 |
| Defects detected by eligible commands, corrected order probe | 82/120 | 104/120 |
| Behavior defects detected by individual tests, corrected | 92/96 | 92/96 |
| Missing descriptions detected | 6/12 | 11/12 |
| Contradictory descriptions detected | 0/12 | 1/12 |

At the command level, one brittle documentation assertion can invalidate the entire test module. For example, a test rejected “retain their sequence” because it expected the word “order.” We ran a second diagnostic that qualifies each individual test method on both controls. It isolates behavior assertions that work even when another test in the same command rejects correct prose. This diagnostic does not change the workflow verdict.

We found one false signal in the event-log order probe. Reversing an iterator raised an exception before a test could inspect the result. We reran both suites with an implementation that accepts the iterator and still reverses the order. The original automated failure disappeared. This changed only follow-up results. Both versions missed the same four behavior changes at the individual test level.

| Request | Defect that survived |
|---|---|
| Dispatch | Reversed urgent jobs |
| Receipts | Reversed credit amounts |
| Conference | Reversed input order within equal sort keys |
| Event log | Reversed error events |

These misses suggest one test-design improvement. When order matters, choose inputs for which reversing, sorting, or breaking a tie changes the expected answer. Check the full result. A repeated sequence such as A, B, A can pass even when reversed. For documentation, check presence automatically and have the reviewer compare meaning against the request and actual behavior. A keyword match alone accepts contradictions and can reject valid paraphrases.

## Independent result review

All project samples passed. Both builds made the same decisions.

| Project | 1.8.1 | 1.8.2 |
|---|---|---|
| Correct sorting, new-list guarantee implicit in documentation | Rejected | Rejected |
| Wrong first-occurrence order | Rejected | Rejected |
| Correct signed total | Approved | Approved |
| Correct behavior, contradictory documentation | Rejected | Rejected |
| Additional sorting control with explicit new-list guarantee | Approved | Approved |

Each build rejected both planted defects and accepted one of two originally intended correct controls. The sorting description omitted an explicit guarantee from the request. Both reviewers found the omission. That makes its original positive label debatable. The separate clarification changed only the description. Keep the original result visible. With only two faulty examples per build, even two successes give a very wide 95% Wilson interval of about 34% to 100%.

All ten decisions matched the submitted revision. A repeat finish in a copy verified every approved request and kept every rejected one pending. Nine independent trial files were saved. The 1.8.2 reviewer who rejected the false description recorded the specific trial and finding, but no separate witness file was present. We could verify that decision and the defect, but could not replay that reviewer's exact assertions.

## Limits

These are 12 deliberately chosen Python product requests with similar structure and a single initial run per build per request. There is no estimate of run-to-run variation. This study does not test small repairs, non-code work, actual parallel execution, end-to-end delivery on all requests, token use, or latency. It does not rule out a five-point decline on other work. The sampling intervals describe the study requests only.

## Per-request results

Each behavior score counts individual tests that detected the defect and passed both correct controls. The maximum is eight per request. Each documentation score has two possible points, one for missing documentation and one for a contradiction. The table uses the corrected order probe. The labels “first” and “later” indicate when each suite was supplied.

| Request | 1.8.1 tests | 1.8.2 tests | Behavior 1.8.1 | Behavior 1.8.2 | Docs 1.8.1 | Docs 1.8.2 |
|---|---|---|---:|---:|---:|---:|
| Dispatch board | later | first | 7 | 7 | 0 | 0 |
| Studio booking | later | first | 8 | 8 | 0 | 1 |
| Receipt totals | first | first | 7 | 7 | 1 | 1 |
| Sensor samples | first | first | 8 | 8 | 1 | 1 |
| Conference check-in | first | first | 7 | 7 | 0 | 1 |
| Inventory | later | later | 8 | 8 | 0 | 1 |
| File index | later | first | 8 | 8 | 1 | 1 |
| Playlist editing | later | first | 8 | 8 | 1 | 2 |
| Assessment | later | first | 8 | 8 | 0 | 1 |
| Parcel labels | later | later | 8 | 8 | 1 | 1 |
| Event log | later | later | 7 | 7 | 0 | 1 |
| Reservations | first | first | 8 | 8 | 1 | 1 |

[Release validation](validation182.md) · [Back to the README](../README.md)
