# Local efficiency trials for 2.15

This report covers the development candidate. The baseline was the published
2.14.0 source archive. Only local copies were used. No live release or deployment
was attempted. The final acceptance record is separate so it can identify the
exact files it verified.

## Time spent in the engine

Medians in milliseconds from 7 alternating pairs of fresh projects on one Mac.
Installation time and model reasoning are outside these numbers.

| Local command workload | 2.14 | 2.15 | Change |
| --- | ---: | ---: | ---: |
| One edit with existing checks | 239 | 194 | -18.9% |
| Five tasks, plan through acceptance | 4,012 | 3,096 | -22.8% |
| Repeat on unchanged inputs | 556 | 399 | -28.1% |

The direct case changes a single line in a Git project with existing checks.
The product case extends the fixture in [workflow_cost.py](../evals/workflow_cost.py)
with 120 feature records, 350 small files, a 4 MiB asset and a reusable check.
It includes two scripted review decisions and five Engineer briefs.
The [repeat probe](../evals/verification_cost.py) counts actual operations.
File listings fell from 15 to 6. Both versions performed 3 full scans and ran
zero checks on the unchanged request. A separate set under concurrent test load
gave median repeat times of 983 and 659 ms.

## Source release rehearsal

One successful local rehearsal per version used the same single-task document
change, a synthetic plan decision, an executed witness, a synthetic result
decision and two local packages. The release commands ran the actual suites.

| Phase | 2.14 seconds | 2.15 seconds |
| --- | ---: | ---: |
| Initial finish to required review | 219.8 | 182.2 |
| Approval to validated archives | 262.7 | 12.3 |
| Both commands | 482.5 | 194.5 |
| Prepare again from current evidence | 2.7 | 2.2 |

Time for the two commands fell by 59.7%. Review time is excluded.
The known difference is two runs of each heavy suite in 2.14 and one in 2.15.
The first measurement includes a fresh run of both suites. After review, doctor and the
package check still ran. Both versions prepared a second matching set from
current evidence without changing the finish record. See [the procedure](release.md).

An earlier candidate failed the original planning regression and stopped
before packaging. Its shorter planning guide
had lost explicit guidance on independent outcomes and the combined command.
We restored that guidance and kept the original regression. Failures now name
the affected test in the short runner output.

## Model trials and cost

Two rounds used fresh Sol 6.2 and Astra 6.3 sessions on each version.
Each round had three briefs per model and version. That gives 24 sessions.
The tasks covered a read-only recommendation, a spelling correction, a local
export with restricted fields, independent planning of two documents for a
specific destination, and a queue bug involving refusal, retry and duplicates.

All eight routine sessions preserved unrelated text and used the approved export.
All eight plans split the two outcomes and stopped before implementation.
All four candidate plans bound the actual destination field. The four baseline
plans used general resource metadata. All eight repairs passed the restored
defect check. A separate runner checked 3,125 sequences per repair, including
retries, differently spelled keys and capacity changes, after each event.
No live result or authorization was inferred.

The routine pair of finish commands fell from 186 to 127 output tokens.
Plan help fell from 366 to 297 tokens. Amendment help fell from 357 to 328.
The five-task fixture kept the full task, governing records and reviews
(6,397 to 6,399 tokens). The command output across **all** agent sessions
rose from 9,106 to 9,953 tokens. Sol used fewer and Astra used more.
Some agents made extra help, status or reconciliation calls. CLI output does
not measure model input, reasoning, billed tokens or cost. We used o200k_base
with ordinary text encoding. The installed startup stayed at 461 tokens.
The selected planning sections plus startup moved from 1,712 to 1,688 tokens.

## Reliability and storage

Opus identified a terminal-environment mismatch and a missing planning rule.
The documented helper ran under two different terminal environments. An
unmatched reviewer was blocked. The helper let the Lead and Verifier use the same
evidence. Each test counter incremented once. Neon found a
late file addition during review and a way to insert extra destination fields.
Both now have regression tests. An amendment to another task preserves the
original destination. A newly planned delivery must be exactly a mapping
with one nonempty, printable, single-line ref. Existing plans without a
declared target retain the late-reference workflow and its freshness checks.

Neon's eight withheld cases passed on both versions. They challenged changed
and hidden inputs, flaky results, nested Git changes, delivery, witness and
review identity, recovery, bug and refactor detection, overlap and amendments.
Those runs took 23.77 and 29.85 seconds respectively under different loads.

We used [collection_cost.py](../evals/collection_cost.py) with grouped collection
on both versions, a 2 MiB input, 16 rounds and two or five independent tasks.
Both left zero Engineer directories and ran the same staged and installed checks.
The candidate retained 53,432 and 107,365 bytes of local state, respectively.
These are logical file sizes. No new persistent cache was introduced.

## Limitations

The timings are local samples. Hardware load and the contents of the source
suites varied. Model samples include two development iterations. Elapsed time starts at session creation and ends at the recorded final answer.
Median time to the first recorded command was 4.95 seconds on 2.14 and 5.31
on the candidate. Tool output and scheduling vary across sessions. These
samples do not establish a general agent speedup.
Additional regression controls were added before final acceptance.
The eight hidden cases and the queue model do not establish universal precision.
Source evidence reuse requires the same plan, files, environment and current
approvals. A command with untracked inputs must remain nonreusable. The
temporary homes do not isolate operating system privileges.

Opus and Neon found no remaining blocker in the executable candidate.
The operator trials and the rehearsal used disposable project copies.

We rejected persistent compiled caches due to storage and integrity risks.
We rejected the faster YAML reader because it accepted tab-separated values
that the current reader rejects. We kept independent reading of full records.
The objective was to reduce repeated work without weakening evidence.

## Paired observations

Errors count failed CLI attempts, including those corrected within a session.
Each model row totals six sessions. The destination flag requires the actual
reviewed delivery field in both planning sessions.

```json
{
  "2.14.0": {
    "startup_tokens": 461,
    "direct_ms": [
      249.7,
      236.4,
      235.1,
      242.9,
      238.8,
      243.1,
      234.7
    ],
    "product_ms": [
      4093.3,
      4006.3,
      3946.4,
      4080.0,
      4011.8,
      4034.1,
      3981.5
    ],
    "repeat_ms": [
      554.8,
      554.5,
      555.7,
      557.3,
      545.0,
      561.3,
      556.4
    ],
    "Sol 6.2": {
      "routine": true,
      "review": true,
      "queue": true,
      "destination": false,
      "commands": 19,
      "cli_tokens": 5141,
      "elapsed_s": 342.85,
      "errors": 2
    },
    "Astra 6.3": {
      "routine": true,
      "review": true,
      "queue": true,
      "destination": false,
      "commands": 19,
      "cli_tokens": 3965,
      "elapsed_s": 266.78,
      "errors": 1
    }
  },
  "2.15.0": {
    "startup_tokens": 461,
    "direct_ms": [
      197.3,
      193.7,
      193.6,
      194.2,
      198.8,
      192.9,
      192.2
    ],
    "product_ms": [
      3083.1,
      3067.3,
      3096.3,
      3120.6,
      3153.3,
      3035.5,
      3104.3
    ],
    "repeat_ms": [
      410.7,
      415.3,
      399.4,
      393.5,
      390.7,
      410.4,
      395.7
    ],
    "Sol 6.2": {
      "routine": true,
      "review": true,
      "queue": true,
      "destination": true,
      "commands": 18,
      "cli_tokens": 4774,
      "elapsed_s": 321.88,
      "errors": 1
    },
    "Astra 6.3": {
      "routine": true,
      "review": true,
      "queue": true,
      "destination": true,
      "commands": 24,
      "cli_tokens": 5179,
      "elapsed_s": 268.42,
      "errors": 1
    }
  }
}
```
