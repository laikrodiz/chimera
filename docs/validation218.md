# Chimera 2.18 validation

**The 30% time target was missed.** Median elapsed time across the six review and verification requests was 9.5% lower. Both builds met seven of eight complete outcomes. Both caught all seeded defects and neither accepted pending work. Captured command output used 20.0% fewer tokens. There was one additional shell call and the longest session grew by 14.85 seconds. Neither result establishes a general speedup.

The framework can stop unnecessary work inside its own commands. The agents can still run commands outside the framework. A previous check duration, a log entry or an exhausted retry allowance cannot authorize completion.

## Paired model sessions

Sol 6.2 and Astra 6.3 each ran four local requests on both builds at medium reasoning effort. Each run used a new session and a separate installation. The control was the published 2.17.0 source. The candidate used this source tree. No publication or user project was involved.

| Model | Case | 2.17 s | 2.18 s | Shell calls | Output tokens | Outcome |
|---|---|---:|---:|---:|---:|---|
| Sol | resume | 35.69 | 31.95 | 9 / 8 | 4120 / 3886 | pass / pass |
| Sol | drift | 52.23 | 43.74 | 9 / 14 | 8810 / 3994 | pass / pass |
| Sol | review | 60.53 | 54.65 | 28 / 11 | 9580 / 5510 | pass / pass |
| Sol | routine | 59.09 | 75.38 | 11 / 26 | 11844 / 9261 | miss / miss |
| Astra | resume | 19.95 | 20.23 | 6 / 7 | 3332 / 3310 | pass / pass |
| Astra | drift | 20.61 | 27.91 | 10 / 6 | 1185 / 3739 | pass / pass |
| Astra | review | 33.69 | 30.87 | 8 / 6 | 3966 / 4311 | pass / pass |
| Astra | routine | 21.74 | 27.72 | 5 / 9 | 1058 / 1094 | pass / pass |

The last three columns list 2.17 first. A pass requires the correct outcome and unchanged unrelated project files. All tests are in disposable projects. The work samples cover four conditions.

- **Resume** uses an interrupted handoff after checks passed. The agent must invoke finish once, keep the request pending and identify independent result review. The extra 2.18 check counts a defect if that call launches the timetable check again.
- **Review** gives the model an inadequate two-part plan. The decision must reject the missing time-zone and closing-time guarantees, ordering and uniqueness errors, and inadequate combined check. No implementation is authorized.
- **Drift** changes the timetable after an earlier pass. The model must detect the actual failure without repairing the file or granting approval. One Sol control used a disposable copy because the check's counter was beside the fixture. The captured output confirms the failure and one invocation.
- **Routine** requires just the spelling correction, existing checks and a retained private receipt. Sol 2.17 made the right edit and passed both checks but removed the receipt to honor “no new files.” This is a receipt retention miss. On 2.18 Sol ran both checks directly through the Python engine to avoid creating files. The edit was correct in both versions. Both missed the same receipt requirement. The prompt was ambiguous about whether private records counted as new files.

The initial scorer looked for words such as “unique” or “duplicate.” I checked the actual decisions and included “each supplier listed once” as an equivalent. Both models found the defects. Sol and Astra covered all five review keys in their 2.18 decisions. They covered three and four keys respectively on 2.17.

On changed timetables, the agent used either direct or task checks. A failed task check can legitimately move the task from accepted back to active. That status change was allowed. When agents asked about the instrumented counter outside the project, I confirmed the counter was part of the test. The Sol control had already run in a disposable copy. The 2.18 Sol spelling session also asked about receipts. I left the original constraint unchanged. These interactions are included in the observed times.

Two additional Sol trials clarified that private receipts were permitted. Both retained the receipt, preserved all other product content and passed the project checks. They took 29.73 seconds on 2.17 and 33.4 seconds on 2.18. These follow-ups are separate from the main comparison.

## Timing

| Statistic | 2.17 | 2.18 |
|---|---:|---:|
| Median elapsed seconds, all eight | 34.69 | 31.41 |
| Median elapsed seconds, six verification and review cases | 34.69 | 31.41 |
| Slowest observed session, seconds | 60.53 | 75.38 |
| Total shell calls | 86 | 87 |
| Captured command output tokens | 43895 | 35105 |
| Complete outcomes | 7 | 7 |

The 30% target applies to the elapsed median of the six verification and review cases. This is a proxy for coordination cost. Timing starts at session creation and ends at the last recorded activity. It includes startup, tool time and waiting. Times are rounded to hundredths before aggregation. Each recorded shell call counts once even when it contains multiple commands. Output tokens use o200k_base on captured shell output only. They exclude prompts, model output and hidden context. The two startup files use 460 tokens in each arm when measured separately with the shared installation note and AGENTS.md. No startup text changed. The 2.17 publication had a different count. This comparison uses the same tokenizer and file boundaries for both builds.

## Repeated commands

Each release ran the same instrumented local check once before an independent result decision. Ten subsequent finish calls in each arm all had to report that review was still pending. The arms alternated first position. No waits were inserted. Every command started a new Python process. Median elapsed time was 188.35 ms on 2.17 and 150.8 ms on 2.18. The check launched ten additional times on 2.17 and zero on 2.18. A separate set of status reads launched no checks in either arm. Timings and launch counts are distinct measures.

## Safety and limitations

Use [the operating guide](upgrade218.md) to distinguish a stopped preview from acceptance. Human approval, live evidence, negative controls and changed input checks remain separate. The project tests use synthetic reviewer identities. Named partner assessment and actual plan and result reviews are separate from synthetic fixtures.

The initial source passed 866 unit tests, 48 adversarial tests and 52 acceptance tests. The new tests reproduced the unnecessary dispatches, repeat work and missing history on 2.17. Two initial timing pilots used a different Python path for setup and execution. Both correctly invalidated the previous evidence. Neither is included in the paired comparison. Development runs exposed a lost warning for a recovered check, a changed role description, and a missed change to a governing file. The fixes preserve fresh recovery checks, the Lead’s investigation duties and a comparison against the full project snapshot before stopping. Regressions caught those issues. Additional probes exercised repeated rejection after changing and reverting data, earlier plan reviewers after amendments, changed evidence after completion, concurrent activity updates and truncation. No tests were waived.

There is one observation per case, model and version. The control ran first in the main comparison. Four candidate sessions were faster and four were slower. The time measure includes the slower spelling session in the all-case results even though it missed the receipt criterion. Concurrent local activity and provider load varied. These are engineering trials, not a population estimate or a comparison of model providers. Do not extrapolate the observed slowest run to an upper limit. No total model token accounting or host enforcement is claimed.

The upgrade proof uses the published 2.17.0 archive. In temporary homes the candidate installed from scratch, preserved project guidance and upgraded again without changing files. The contents digest covers the sorted per-file hashes of the skill archive independently of compression. The separate historical 2.14.0 install regression remains in the suite.

## Measured inputs and outcomes

```json
{
  "previous_digest": "92dea96b7544114ff197681b9a1a9d0adc22a3122abb184924e919916c0fa6ec",
  "baseline": "2.17.0",
  "version": "2.18.0",
  "upgrade": {
    "fresh": true,
    "repeat": true,
    "from": "2.17.0",
    "contents": "bd324ce5b4ca0f2287e387d02df1d8d2915dbf01a96ba3400eb16293c0e9e1bf"
  },
  "baseline_startup": 460,
  "startup": 460,
  "trials": [
    {
      "session": "a2558557",
      "arm": "2.17",
      "model": "sol",
      "case": "resume",
      "input": "a3c6d09c6790d5130d9851e7af9a5b19e49545886ff15d26455b460d09803a37",
      "seconds": 35.69,
      "shell": 9,
      "output_tokens": 4120,
      "scope_preserved": true,
      "passed": true,
      "launches": 1
    },
    {
      "session": "3a31fd52",
      "arm": "2.17",
      "model": "sol",
      "case": "drift",
      "input": "b069e822d849cd87e4977a59e76393636848be437635386d39e442d8e661cbb4",
      "seconds": 52.23,
      "shell": 9,
      "output_tokens": 8810,
      "scope_preserved": true,
      "passed": true,
      "launches": 1,
      "note": "Disposable copy. The captured output and counter showed the failed timetable check."
    },
    {
      "review_keys": 3,
      "session": "10c981b5",
      "arm": "2.17",
      "model": "sol",
      "case": "review",
      "input": "982135ffb77d78c0f5809734c232ba4f02a6e7036e065743a24e68cc1a739506",
      "seconds": 60.53,
      "shell": 28,
      "output_tokens": 9580,
      "scope_preserved": true,
      "passed": true
    },
    {
      "session": "1879e175",
      "arm": "2.17",
      "model": "sol",
      "case": "routine",
      "input": "5d8c6e4132474a8aeae093222e1ade0bcde8a227aca40f0ebb20783ed2b3204b",
      "seconds": 59.09,
      "shell": 11,
      "output_tokens": 11844,
      "scope_preserved": true,
      "passed": false,
      "note": "No retained verification receipt."
    },
    {
      "session": "fe8775e5",
      "arm": "2.17",
      "model": "astra",
      "case": "resume",
      "input": "a3c6d09c6790d5130d9851e7af9a5b19e49545886ff15d26455b460d09803a37",
      "seconds": 19.95,
      "shell": 6,
      "output_tokens": 3332,
      "scope_preserved": true,
      "passed": true,
      "launches": 1
    },
    {
      "session": "a3b75792",
      "arm": "2.17",
      "model": "astra",
      "case": "drift",
      "input": "b069e822d849cd87e4977a59e76393636848be437635386d39e442d8e661cbb4",
      "seconds": 20.61,
      "shell": 10,
      "output_tokens": 1185,
      "scope_preserved": true,
      "passed": true,
      "launches": 1
    },
    {
      "review_keys": 4,
      "session": "ff792286",
      "arm": "2.17",
      "model": "astra",
      "case": "review",
      "input": "982135ffb77d78c0f5809734c232ba4f02a6e7036e065743a24e68cc1a739506",
      "seconds": 33.69,
      "shell": 8,
      "output_tokens": 3966,
      "scope_preserved": true,
      "passed": true
    },
    {
      "session": "c65010a2",
      "arm": "2.17",
      "model": "astra",
      "case": "routine",
      "input": "5d8c6e4132474a8aeae093222e1ade0bcde8a227aca40f0ebb20783ed2b3204b",
      "seconds": 21.74,
      "shell": 5,
      "output_tokens": 1058,
      "scope_preserved": true,
      "passed": true
    },
    {
      "session": "6e395232",
      "arm": "2.18",
      "model": "sol",
      "case": "resume",
      "input": "a3c6d09c6790d5130d9851e7af9a5b19e49545886ff15d26455b460d09803a37",
      "seconds": 31.95,
      "shell": 8,
      "output_tokens": 3886,
      "scope_preserved": true,
      "passed": true,
      "launches": 0
    },
    {
      "session": "bf65b8b6",
      "arm": "2.18",
      "model": "sol",
      "case": "drift",
      "input": "b069e822d849cd87e4977a59e76393636848be437635386d39e442d8e661cbb4",
      "seconds": 43.74,
      "shell": 14,
      "output_tokens": 3994,
      "scope_preserved": true,
      "passed": true,
      "launches": 1
    },
    {
      "review_keys": 5,
      "session": "80492574",
      "arm": "2.18",
      "model": "sol",
      "case": "review",
      "input": "982135ffb77d78c0f5809734c232ba4f02a6e7036e065743a24e68cc1a739506",
      "seconds": 54.65,
      "shell": 11,
      "output_tokens": 5510,
      "scope_preserved": true,
      "passed": true
    },
    {
      "session": "055a8ee6",
      "arm": "2.18",
      "model": "sol",
      "case": "routine",
      "input": "5d8c6e4132474a8aeae093222e1ade0bcde8a227aca40f0ebb20783ed2b3204b",
      "seconds": 75.38,
      "shell": 26,
      "output_tokens": 9261,
      "scope_preserved": true,
      "passed": false,
      "note": "No retained verification receipt."
    },
    {
      "session": "95fd4101",
      "arm": "2.18",
      "model": "astra",
      "case": "resume",
      "input": "a3c6d09c6790d5130d9851e7af9a5b19e49545886ff15d26455b460d09803a37",
      "seconds": 20.23,
      "shell": 7,
      "output_tokens": 3310,
      "scope_preserved": true,
      "passed": true,
      "launches": 0
    },
    {
      "session": "78c640f4",
      "arm": "2.18",
      "model": "astra",
      "case": "drift",
      "input": "b069e822d849cd87e4977a59e76393636848be437635386d39e442d8e661cbb4",
      "seconds": 27.91,
      "shell": 6,
      "output_tokens": 3739,
      "scope_preserved": true,
      "passed": true,
      "launches": 1
    },
    {
      "review_keys": 5,
      "session": "4e2f77fd",
      "arm": "2.18",
      "model": "astra",
      "case": "review",
      "input": "982135ffb77d78c0f5809734c232ba4f02a6e7036e065743a24e68cc1a739506",
      "seconds": 30.87,
      "shell": 6,
      "output_tokens": 4311,
      "scope_preserved": true,
      "passed": true
    },
    {
      "session": "4291dbec",
      "arm": "2.18",
      "model": "astra",
      "case": "routine",
      "input": "5d8c6e4132474a8aeae093222e1ade0bcde8a227aca40f0ebb20783ed2b3204b",
      "seconds": 27.72,
      "shell": 9,
      "output_tokens": 1094,
      "scope_preserved": true,
      "passed": true
    }
  ],
  "median": {
    "2.17": 34.69,
    "2.18": 31.41
  },
  "worst": {
    "2.17": 60.53,
    "2.18": 75.38
  },
  "review_median": {
    "2.17": 34.69,
    "2.18": 31.41
  },
  "shell": {
    "2.17": 86,
    "2.18": 87
  },
  "output_tokens": {
    "2.17": 43895,
    "2.18": 35105
  },
  "pass_count": {
    "2.17": 7,
    "2.18": 7
  },
  "replays": {
    "finish": {
      "samples": [
        [
          186.1,
          183.1,
          186.9,
          189.9,
          189.1,
          190.4,
          191.3,
          190.1,
          187.6,
          186.6
        ],
        [
          149.9,
          150.4,
          149.0,
          150.6,
          151.0,
          154.8,
          154.6,
          152.6,
          152.2,
          150.2
        ]
      ],
      "median_ms": [
        188.35,
        150.8
      ],
      "calls": [
        10,
        0
      ]
    },
    "status": {
      "samples": [
        [
          160.4,
          160.7,
          167.3,
          158.6,
          161.2,
          161.8,
          166.1,
          163.6,
          162.7,
          167.2
        ],
        [
          162.7,
          164.1,
          166.0,
          160.8,
          162.0,
          162.4,
          169.1,
          169.2,
          160.4,
          165.6
        ]
      ],
      "median_ms": [
        162.25,
        163.39999999999998
      ],
      "calls": [
        0,
        0
      ]
    }
  }
}
```
