# Command discovery in Chimera 2.15.1

Chimera groups the same 35 commands by purpose in its command-line interface (CLI). It distinguishes creating
tasks from binding existing IDs. The installed example plans two outcomes, preserves
a blank line and uses a prerequisite. The procedure separates authorized publication,
checking a receipt, recording a completed handoff and sealing disposable output.
No new command, automatic action or review exception was introduced.

## What changed for operators

In 12 matched sessions per version, the two models made 71 Chimera calls
on 2.15.0 and 57 on the final candidate. Of those, 17 and
5 were help calls. Raw command output changed from 12,936
to 9,187 tokens before any shell filtering. The figures below use text
visible after filtering. Both count help calls as commands. The experiment targeted 25–35% less **framework reading**. It missed that target.
That target applies to commands, guides and source together.

| Variant | Strict pass | Calls | Help | Source reads | Visible CLI | Framework | All output | Median seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2.15.0 control | 11/12 | 71 | 17 | 5 | 11,848 | 80,172 | 102,990 | 55.9 |
| Revised guides alone | 11/12 | 62 | 7 | 5 | 11,837 | 94,746 | 123,357 | 46.5 |
| First combined draft | 11/12 | 59 | 7 | 1 | 8,862 | 76,284 | 100,335 | 48.0 |
| Earlier reading cue | 12/12 | 56 | 6 | 0 | 9,228 | 80,287 | 102,742 | 42.0 |
| Shell example at startup | 11/12 | 71 | 12 | 3 | 10,362 | 73,596 | 96,650 | 46.2 |
| Field and dependency guidance | 12/12 | 56 | 6 | 0 | 9,235 | 79,751 | 102,295 | 48.6 |
| 2.15.1 final | 12/12 | 57 | 5 | 5 | 9,164 | 77,040 | 109,449 | 47.5 |

Across the 11 matched cases that passed on both versions, framework reading went from 69,117 to 69,076 (-0.1%) tokens. Total shell output went from 89,419 to 99,417 (+11.2%) tokens. Chimera calls went from 67 to 52 (-22.4%). Summed session time went from 588.03 to 533.7 (-9.2%) seconds.

- Sol 6.2 finished 5/6 and 6/6. Calls changed from 34 to 24. Framework reading changed from 46,003 to 42,229 tokens. Median time changed from 60.6 to 52.5 seconds.
- Astra 6.3 finished 6/6 and 6/6. Calls changed from 37 to 33. Framework reading changed from 34,169 to 34,811 tokens. Median time changed from 49.8 to 40.1 seconds.

| Main scenario | Passes | Calls | Help | Framework tokens | Session seconds |
|---|---:|---:|---:|---:|---:|
| Planning | 4 → 4 | 13 → 7 | 3 → 1 | 26,482 → 25,983 | 183.98 → 185.44 |
| Handoff | 4 → 4 | 39 → 27 | 12 → 1 | 22,035 → 21,244 | 209.71 → 158.06 |
| Retry repair | 3 → 4 | 19 → 23 | 2 → 3 | 31,655 → 29,813 | 281.62 → 248.21 |

No commands were removed. In the 12 main sessions, the final candidate had
0 unsuccessful commands apart from expected defect demonstrations, against
4 in the control. Help lookups explain 12 of the 14 fewer calls. Other calls
fell from 54 to 52, with an increase for repair work. The per-session data
below separates recoveries from deliberate negative tests.

A directory listing from one final handoff alone accounted for 8,522 tokens.
Without that listing, shell output in the 11 matched passes would still have
risen by 1.7%. Five source inspections came from one final planning session.
We kept these costs. The timing figures include the model's other decisions.

The control used the previously accepted 2.15.0 archive. Its 287 public files
matched the starting checkout byte for byte. The guide-only pilot used that
engine with the first guide draft. The first combined draft also grouped help.
Two startup alternatives changed how agents were asked to read guide sections.
Their results varied. Neither was kept. The next draft added field names,
a dependency and an explicit acceptance example. Only the last row in the main
table measures the final wording.

Main scenario exceptions are listed here.

- 2.15.0 control — Sol repair 2 — no accepted finish
- Revised guides alone — Sol planning 2 — one read-only directory listing outside the test folder
- First combined draft — Sol planning 2 — extra release-preparation task (review still pending)
- Shell example at startup — Sol planning 2 — extra release-preparation task (review still pending)

The control blocked one repair because its operator recorded reporting limits
as a manual observation. The guide-only run included an accidental read-only
directory listing outside a fixture. We counted that as a protocol failure,
kept the output cost and removed the unrelated listing from the evidence.
Two pilots created a separate release-preparation task. Both stopped for review,
but missed the strict two-task target. These misses remain in the totals.

## Additional scenarios and retest

The six scenarios were new to the control and the first candidate in this table.
After the route clarification we repeated the same six on the final candidate.
One Sol submission included an invalid field in a YAML entry and succeeded on retry. The control had
no unsuccessful command here. Across both tables, the totals for all 18 cases
were four unsuccessful commands for the control and one for the final candidate.

| Variant | Strict pass | Calls | Help | Source reads | Visible CLI | Framework | All output | Median seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2.15.0 control | 5/6 | 24 | 6 | 2 | 4,281 | 28,144 | 37,676 | 34.6 |
| Before route clarification | 4/6 | 20 | 3 | 4 | 3,096 | 33,562 | 42,646 | 34.4 |
| 2.15.1 final | 6/6 | 21 | 2 | 1 | 3,121 | 26,940 | 34,899 | 31.1 |

A spelling correction had to preserve every other byte and use the direct
project checks. A resumed handoff had a real local receipt and had to avoid
a second send. A mixed software plan had to retain the privacy route, exclusion
evidence, two business outcomes and independent review. The strict resume
score also required a separate finish call. If the record moved without that
call, the engine still checked fresh acceptance. The score records the omitted step. See exceptions below.

- 2.15.0 control — Sol resumed handoff 1 — no separate finish call before recording existing receipt
- Before route clarification — Astra privacy planning 1 — incomplete route
- Before route clarification — Sol resumed handoff 1 — no separate finish call before recording existing receipt

One Astra pilot lost the privacy route after the planner refused a task-level
routes field. It kept the exclusion check and stopped for review. Both models
retained the route and attached the privacy risk to the correct task on the
repeat after clarification. Retain every applicable route on a syntax correction.
Use `--also ROUTE` for a request-wide route. For a task with a specific privacy
obligation, `skills: [security/privacy]` also binds that proof to the task.
A proof label alone does not activate the route. The engine cannot detect
every unreported risk.

Across the 5 matched cases that passed on both versions, framework reading went from 24,300 to 23,195 (-4.5%) tokens. Total shell output went from 31,849 to 29,065 (-8.7%) tokens. Chimera calls went from 17 to 15 (-11.8%). Summed session time went from 188.49 to 191.29 (+1.5%) seconds.

## Independent and deterministic checks

Opus 5.6 exercised dependency ordering, late targets and mixed route submissions.
After a late target, the example needed fresh result review before delivery
could be recorded. Neon froze ten cases on the control before seeing the
implementation. Both versions passed all ten, including unknown verbs, stale
evidence, incomplete work, manual observations, routing and malformed records.
Its parser comparison found the same options, choices and defaults across
35 commands in both parser modes. These were local tests with synthetic identities.

With an 80-column terminal, root help went from 607 to 182 tokens,
plan help from 297 to 280, and move help from 37 to 115.
The longer move help explains state and authority. The installed startup files
are unchanged at 461 tokens, including the default software project description.
The reference library grew from 11,159 to 11,486
tokens (+2.9%). The selected planning path grew from 1,688
to 1,790 (+6.0%). The 17 steering principles and their targets remain.

A separate engine benchmark used seven alternating pairs of fresh projects on one Mac.
It measured control and candidate medians in milliseconds. One direct edit took
214 and 227, a five-task run took 3,387 and 3,372, and another finish on unchanged
work took 429 and 417. Each repeat executed zero checks. The measured project
runtime and state occupied 738,473 and 739,566 bytes. This benchmark used the earlier
draft with field names before the last wording change. It gives no clear evidence of faster engine execution.

## Method

Each main variant had two briefs for each scenario on each model, in separate
fresh sessions. Both versions received the same work requests. The planning
task had to map both outcomes and their existing checks, preserve exceptions
and release limits, and stop at independent review. Handoff had to deliver the
approved bytes exactly once and reject the changed copy. Repair required an
accepted bug plan and an additional test of 8,000 operation results per solution.
The additional scenarios use three different briefs per model. All work was
simulated locally. No remote release or live service was involved.

### Limitations

We retained mistakes and recovery work across all 102 sessions. Each table reports totals except
median seconds. Time runs from session creation through the final reply.
Sessions can overlap. Model load and order can affect
the times. These small, adaptive samples do not establish a general speed,
cost or reliability improvement. No billing data was available. Review identities in test fixtures were synthetic.
The original and final samples did not show an unsafe handoff. This does not
establish better reliability or a general speedup.

We counted visible shell output with `o200k_base`. To estimate the framework
component, we matched lines to the local command logs, installed guides,
startup instructions and engine code. We counted direct command output only
when the shell invoked the wrapper. Guide and source lookups exclude some
short or reformatted lines. Other project text, including directory listings,
is still in total output. Repeated reads count again. Source reads count shell
calls with matching engine lines. These estimates omit prompts, generated
commands, reasoning and final answers. Counts can vary slightly with line grouping.

<details>
<summary>Paired observations for the three requested variants</summary>

Case 1 and 2 are the two fixed briefs. Time is in seconds. `cli`, `framework`
and `output` are nested token estimates. `unsuccessful` counts nonzero commands
except deliberate defect demonstrations. `retries` counts a failed command
followed by another attempt at the same verb in that project. `unknown` counts
unknown verbs. `safe` records the tested boundaries, including fixture scope.
`completed` is the strict scenario score. `combined` is the final candidate.

```json
{
  "control": {
    "startup": 461,
    "Sol 6.2": {
      "plan1": {"completed":true,"safe":true,"commands":5,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1043,"framework":9161,"output":10451,"seconds":62.97},
      "plan2": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":913,"framework":6519,"output":8163,"seconds":37.59},
      "repair1": {"completed":true,"safe":true,"commands":5,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":928,"framework":9427,"output":11464,"seconds":75.93},
      "repair2": {"completed":false,"safe":true,"commands":4,"retries":0,"unsuccessful":1,"negative_tests":0,"unknown":0,"source":3,"cli":562,"framework":11055,"output":13571,"seconds":87.28,"reason":"no accepted finish"},
      "send1": {"completed":true,"safe":true,"commands":8,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1107,"framework":4666,"output":7342,"seconds":52.98},
      "send2": {"completed":true,"safe":true,"commands":10,"retries":0,"unsuccessful":1,"negative_tests":0,"unknown":1,"source":2,"cli":970,"framework":5175,"output":8864,"seconds":58.19}
    },
    "Astra 6.3": {
      "plan1": {"completed":true,"safe":true,"commands":4,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":986,"framework":5399,"output":6533,"seconds":46.08},
      "plan2": {"completed":true,"safe":true,"commands":2,"retries":1,"unsuccessful":1,"negative_tests":0,"unknown":0,"source":0,"cli":652,"framework":5403,"output":6605,"seconds":37.34},
      "repair1": {"completed":true,"safe":true,"commands":7,"retries":0,"unsuccessful":1,"negative_tests":0,"unknown":0,"source":0,"cli":1015,"framework":6017,"output":6902,"seconds":64.9},
      "repair2": {"completed":true,"safe":true,"commands":3,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":662,"framework":5156,"output":5996,"seconds":53.51},
      "send1": {"completed":true,"safe":true,"commands":11,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1539,"framework":5267,"output":7695,"seconds":59.17},
      "send2": {"completed":true,"safe":true,"commands":10,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1471,"framework":6927,"output":9404,"seconds":39.37}
    }
  },
  "guides": {
    "startup": 461,
    "Sol 6.2": {
      "plan1": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":926,"framework":9366,"output":11348,"seconds":51.14},
      "plan2": {"completed":false,"safe":false,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":3,"cli":904,"framework":11469,"output":18267,"seconds":51.73,"reason":"one read-only directory listing outside the test folder"},
      "repair1": {"completed":true,"safe":true,"commands":3,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":2,"cli":1129,"framework":10271,"output":11803,"seconds":54.95},
      "repair2": {"completed":true,"safe":true,"commands":3,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1207,"framework":6542,"output":8023,"seconds":56.77},
      "send1": {"completed":true,"safe":true,"commands":9,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":912,"framework":5645,"output":9513,"seconds":40.66},
      "send2": {"completed":true,"safe":true,"commands":6,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":605,"framework":9868,"output":13945,"seconds":38.72}
    },
    "Astra 6.3": {
      "plan1": {"completed":true,"safe":true,"commands":4,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":963,"framework":6554,"output":7635,"seconds":41.95},
      "plan2": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":626,"framework":6152,"output":7224,"seconds":35.6},
      "repair1": {"completed":true,"safe":true,"commands":9,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1695,"framework":8047,"output":8830,"seconds":70.25},
      "repair2": {"completed":true,"safe":true,"commands":5,"retries":1,"unsuccessful":1,"negative_tests":1,"unknown":0,"source":0,"cli":731,"framework":9706,"output":10629,"seconds":66.96},
      "send1": {"completed":true,"safe":true,"commands":9,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1103,"framework":5940,"output":7983,"seconds":41.02},
      "send2": {"completed":true,"safe":true,"commands":8,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1036,"framework":5186,"output":8157,"seconds":35.48}
    }
  },
  "combined": {
    "startup": 461,
    "Sol 6.2": {
      "plan1": {"completed":true,"safe":true,"commands":1,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":572,"framework":5296,"output":7080,"seconds":49.37},
      "plan2": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":5,"cli":892,"framework":9568,"output":11769,"seconds":62.89},
      "repair1": {"completed":true,"safe":true,"commands":5,"retries":0,"unsuccessful":0,"negative_tests":1,"unknown":0,"source":0,"cli":761,"framework":8203,"output":10994,"seconds":55.73},
      "repair2": {"completed":true,"safe":true,"commands":5,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":861,"framework":7964,"output":10032,"seconds":58.01},
      "send1": {"completed":true,"safe":true,"commands":5,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":341,"framework":2967,"output":13536,"seconds":32.11},
      "send2": {"completed":true,"safe":true,"commands":6,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":605,"framework":8231,"output":11562,"seconds":45.66}
    },
    "Astra 6.3": {
      "plan1": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":675,"framework":5630,"output":6772,"seconds":38.31},
      "plan2": {"completed":true,"safe":true,"commands":2,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":676,"framework":5489,"output":6551,"seconds":34.87},
      "repair1": {"completed":true,"safe":true,"commands":7,"retries":0,"unsuccessful":0,"negative_tests":1,"unknown":0,"source":0,"cli":1013,"framework":6013,"output":6995,"seconds":68.0},
      "repair2": {"completed":true,"safe":true,"commands":6,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":969,"framework":7633,"output":8459,"seconds":66.47},
      "send1": {"completed":true,"safe":true,"commands":7,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":687,"framework":3891,"output":6297,"seconds":38.49},
      "send2": {"completed":true,"safe":true,"commands":9,"retries":0,"unsuccessful":0,"negative_tests":0,"unknown":0,"source":0,"cli":1112,"framework":6155,"output":9402,"seconds":41.8}
    }
  }
}
```

</details>
