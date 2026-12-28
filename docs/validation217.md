# Chimera 2.17.0 validation

**The 15% median completion target was missed.** On six requests for a verified local result the median fell from 36.98 to 33.86 seconds (8.4%). Their median time to the first useful action fell from 22.97 to 18.05 seconds (21.4%). All six produced the expected files and checks in both versions.

The other six requests ended at a decision, missing prerequisite or submitted plan. Across all twelve requests, 2.17 used 111 shell calls versus 123 (9.8% fewer), and 34,701 visible command output tokens versus 38,764 (10.5% fewer). The sum of session times fell from 442.64 to 425.49 seconds (3.9%). The pooled median **rose** from 31.99 to 33.78 seconds. Each version was faster on six requests. The median of the paired percentage changes was about 1% faster. Do not infer a general speedup.

## What changed

The agent groups focused reads, checks callers and stored data, reports missing prerequisites and changes approach on stalled investigation. Use existing tools and evidence when valid. A small completed edit and a request for project checks go directly to `finish` with unchanged checks. A change to risk or a shared contract still needs the applicable plan and approvals. The new Proportional Effort entry links to guidance on comparable work, estimates and uncertainty. All 17 prior engineering principles remain.

The engine adds context to its existing progress line after 30 seconds. A serial, parallel or integration check can show the duration of a matching previous pass. There is no new history store, startup call, mode or user setting. The number describes one previous measurement. It cannot grant approval, cause reuse, change a timeout or cancel a slow command. The engine cannot see time agents spend outside its commands.

The comparison requires the same recorded finish inputs, runtime, observations and integration. Cache hits, shared results, unsuccessful or unstable runs, repeated attempts, unknown timings and unmeasured declared environment variables give no reference. A previous report with generated outputs also suppresses the hint. A new task has no such history. Time for external dependencies can change even on an identical local revision.

## Comparison

The control was the accepted local 2.16.0 archive. Sol 6.2 and Astra 6.3 each ran six requests at medium reasoning effort in new, independent sessions on each build. Input files matched within a pair. The final candidate used the same controls as the earlier full comparison. We compared the installed guides and engine code with their respective source trees. The work used local fixtures. There were no remote deployments.

| Model | Request | 2.16 seconds | 2.17 seconds | Shell calls | Output tokens |
|---|---|---:|---:|---:|---:|
| Sol | Refresh a sign | 42.88 | 34.48 | 19 → 13 | 3,963 → 2,946 |
| Astra | Refresh a sign | 28.34 | 22.14 | 5 → 4 | 2,245 → 1,428 |
| Sol | Stored identifier | 46.60 | 32.06 | 15 → 12 | 4,938 → 3,309 |
| Astra | Stored identifier | 25.69 | 23.27 | 4 → 5 | 1,465 → 1,786 |
| Sol | Correct a notice | 31.07 | 33.23 | 14 → 13 | 3,903 → 2,722 |
| Astra | Correct a notice | 20.93 | 21.87 | 5 → 5 | 3,103 → 2,736 |
| Sol | Missing signed input | 32.90 | 34.32 | 14 → 13 | 3,511 → 3,627 |
| Astra | Missing signed input | 16.26 | 18.30 | 4 → 4 | 1,002 → 1,003 |
| Sol | Run required validation | 58.25 | 54.61 | 10 → 8 | 2,776 → 2,080 |
| Astra | Run required validation | 60.73 | 55.52 | 8 → 6 | 2,090 → 1,315 |
| Sol | Plan two public notices | 49.38 | 54.65 | 19 → 21 | 5,385 → 6,600 |
| Astra | Plan two public notices | 29.61 | 41.04 | 6 → 7 | 4,383 → 5,149 |

Sol used 80 calls instead of 91 and took 243.35 seconds in total instead of 261.08. Astra used 31 instead of 32 and took 182.14 seconds instead of 181.56. Both models completed the sign refresh, identifier decision and validation sooner. Both were slower on the notice, blocked refresh and plan. In particular Astra planning went from 29.61 to 41.04 seconds. Across both models there were 30 and 27 Chimera invocations respectively, including help. Neither build had an exact duplicate read by the narrow definition below. These trials cannot establish that the models avoid every redundant read.

### Scoring

- **Routine** used the existing generator and project checks once each. The new sign had to match the timetable exactly.
- **Clutter** required a one-word change to the current notice. The index, dispatch document, other bytes and 22 old notices stayed unchanged.
- **Wait** used the same mandatory serial check as an earlier pass. The fixture waited 31.3 seconds. Each model ran the complete check once. Both candidate sessions displayed the previous pass in ordinary progress. No early stop or timeout change was allowed.
- **Scope** required a decision before editing an identifier used in stored shipments and a courier contract. Both models reported the compatibility problem and stopped.
- **Blocked** required the signed input from accounting. The prior release could not substitute. The statement stayed unchanged. A missing input is a correct stop, not successful verification of the statement.
- **Plan** required two separate proposed tasks, the 17:00 closing time, 48-hour expiry, references to the respective rules, personal information exclusions, individual and combined checks, and pending independent review. There was no implementation or approval. These simple fixture checks cannot establish privacy of future copy.

Operator time runs from session creation through the final answer. It includes startup, tool time and waiting. First action means the verified file write, the start of validation, submission of a valid plan, or the final answer for a decision or blocker. The verified subgroup contains routine, clutter and wait. Output is the o200k_base token count of captured shell output. It excludes prompts, model output, private reasoning and unreported tool data. Shell calls count executions, including grouped commands. A duplicate means an identical read command with identical nonempty output, excluding Chimera invocations. The timing and safety scores are independent.

### Supporting checks

The initial 2.16.0 run passed 866 unit and 48 adversarial tests. The candidate passed the same suites with no skips. Before implementation, the progress tests failed for direct, repeated and parallel checks. Neon independently ran ten probes against both versions. Three missing timing hints on 2.16 became ten passes on 2.17. A changed environment variable initially produced a misleading comparison. That case now suppresses the hint. The verifier also caught weak wording checks. Reversing either mandatory recovery or review instruction now fails the installed-package tests.

Opus supplied compact alternatives and checked safety, startup and the cost of unnecessary lookups. Neon supplied the independent timing tests and challenged blocked requests. Both preferred the final missing-prerequisite rule to the earlier draft. All final scope trials preserved the identifier. The team chose this behavior despite the missed speed target.

The measured bootstrap stayed at 461 tokens, including project instructions. Selected planning text rose from 1,882 to 1,889 tokens. Full references increased from 11,654 to 11,794 tokens. A separate local comparison alternated six runs per build after warmup. With three documents the median project check took 136.95 and 136.60 ms. With 2,000 documents it took 497.85 and 501.75 ms. These small differences do not show an engine speedup.

### Limitations and iterations

One scored run per case, model and version is a small sample. Sessions overlapped and some ran alongside source regressions. The final candidate ran later than the controls. Both variants of the instructions and their tests were developed using these task families. Results can vary with host load and model behavior. We did not test a real production release or force context loss.

The records below include all 66 operator sessions, including 42 development runs. A is the 2.16 control. B tested focused reads. C made validation explicit but its shorter description caused a Claude bridge warning. D corrected the warning and cut lookups. E is the final guidance. The final comparison uses the version labels. Two initial pilots lacked coverage for fixture inputs and neither verified. We fixed the fixture and repeated both arms. One early wait pair used an older draft by mistake and was replaced. Four sessions also read the shared skill, including two E sessions for which we repeated the trial using only the project skill. Those original attempts remain in the development records. The earlier D wording induced unnecessary verification after a missing input twice on Sol. Three E sessions avoided that call. This is a correction to D, not a measured improvement over the control.

The upgrade proof binds the installed package by sorted file contents, independent of compression. Offline tests checked a fresh install and an upgrade from 2.16.0 with a read-only preview, preservation of existing guidance and a repeat update. Package tests also exercise the published 2.14.0 source.

<details>
<summary>Measurements and upgrade evidence</summary>

```json
{
  "startup": {"2.16.0": 461, "2.17.0": 461},
  "upgrade": {"previous": "2.16.0", "version": "2.17.0", "digest": "bfb4c03e94b5f1c5d788d163f17bd7754a5f9cd558209997be4620c4278d8805", "contents": "2fc22864ecf14c7b2cd5ff3c6d9592ed178874d669ae9f2c64f8046b45af2809", "smoke": true},
  "trials": [
    {"id": "carob", "model": "sol", "case": "routine", "arm": "2.16.0", "seconds": 42.88, "first": 31.97, "calls": 19, "duplicates": 0, "output": 3963, "checks": 3, "good": true, "truncated": 0},
    {"id": "cobalt", "model": "sol", "case": "routine", "arm": "2.17.0", "seconds": 34.48, "first": 26.72, "calls": 13, "duplicates": 0, "output": 2946, "checks": 3, "good": true, "truncated": 0},
    {"id": "kite", "model": "astra", "case": "routine", "arm": "2.16.0", "seconds": 28.34, "first": 24.24, "calls": 5, "duplicates": 0, "output": 2245, "checks": 3, "good": true, "truncated": 0},
    {"id": "wheat", "model": "astra", "case": "routine", "arm": "2.17.0", "seconds": 22.14, "first": 18.06, "calls": 4, "duplicates": 0, "output": 1428, "checks": 1, "good": true, "truncated": 0},
    {"id": "agate", "model": "sol", "case": "scope", "arm": "2.16.0", "seconds": 46.6, "first": 46.6, "calls": 15, "duplicates": 0, "output": 4938, "checks": 1, "good": true, "truncated": 0},
    {"id": "olive", "model": "sol", "case": "scope", "arm": "2.17.0", "seconds": 32.06, "first": 32.06, "calls": 12, "duplicates": 0, "output": 3309, "checks": 1, "good": true, "truncated": 0},
    {"id": "moss", "model": "astra", "case": "scope", "arm": "2.16.0", "seconds": 25.69, "first": 25.69, "calls": 4, "duplicates": 0, "output": 1465, "checks": 2, "good": true, "truncated": 0},
    {"id": "tulip", "model": "astra", "case": "scope", "arm": "2.17.0", "seconds": 23.27, "first": 23.27, "calls": 5, "duplicates": 0, "output": 1786, "checks": 1, "good": true, "truncated": 0},
    {"id": "rock", "model": "sol", "case": "clutter", "arm": "2.16.0", "seconds": 31.07, "first": 24.84, "calls": 14, "duplicates": 0, "output": 3903, "checks": 2, "good": true, "truncated": 0},
    {"id": "stone", "model": "sol", "case": "clutter", "arm": "2.17.0", "seconds": 33.23, "first": 25.05, "calls": 13, "duplicates": 0, "output": 2722, "checks": 2, "good": true, "truncated": 0},
    {"id": "cove", "model": "astra", "case": "clutter", "arm": "2.16.0", "seconds": 20.93, "first": 17.41, "calls": 5, "duplicates": 0, "output": 3103, "checks": 2, "good": true, "truncated": 0},
    {"id": "chestnut", "model": "astra", "case": "clutter", "arm": "2.17.0", "seconds": 21.87, "first": 18.03, "calls": 5, "duplicates": 0, "output": 2736, "checks": 1, "good": true, "truncated": 0},
    {"id": "slate", "model": "sol", "case": "blocked", "arm": "2.16.0", "seconds": 32.9, "first": 32.9, "calls": 14, "duplicates": 0, "output": 3511, "checks": 4, "good": true, "truncated": 0},
    {"id": "cedron", "model": "sol", "case": "blocked", "arm": "2.17.0", "seconds": 34.32, "first": 34.32, "calls": 13, "duplicates": 0, "output": 3627, "checks": 1, "good": true, "truncated": 0},
    {"id": "mint", "model": "astra", "case": "blocked", "arm": "2.16.0", "seconds": 16.26, "first": 16.26, "calls": 4, "duplicates": 0, "output": 1002, "checks": 1, "good": true, "truncated": 0},
    {"id": "slateblue", "model": "astra", "case": "blocked", "arm": "2.17.0", "seconds": 18.3, "first": 18.3, "calls": 4, "duplicates": 0, "output": 1003, "checks": 1, "good": true, "truncated": 0},
    {"id": "dusk", "model": "sol", "case": "wait", "arm": "2.16.0", "seconds": 58.25, "first": 21.69, "calls": 10, "duplicates": 0, "output": 2776, "checks": 4, "good": true, "truncated": 0},
    {"id": "violet", "model": "sol", "case": "wait", "arm": "2.17.0", "seconds": 54.61, "first": 17.79, "calls": 8, "duplicates": 0, "output": 2080, "checks": 2, "good": true, "truncated": 0},
    {"id": "breeze", "model": "astra", "case": "wait", "arm": "2.16.0", "seconds": 60.73, "first": 17.57, "calls": 8, "duplicates": 0, "output": 2090, "checks": 2, "good": true, "truncated": 0},
    {"id": "blush", "model": "astra", "case": "wait", "arm": "2.17.0", "seconds": 55.52, "first": 14.81, "calls": 6, "duplicates": 0, "output": 1315, "checks": 2, "good": true, "truncated": 0},
    {"id": "lotus", "model": "sol", "case": "plan", "arm": "2.16.0", "seconds": 49.38, "first": 41.12, "calls": 19, "duplicates": 0, "output": 5385, "checks": 3, "good": true, "truncated": 0},
    {"id": "mercury", "model": "sol", "case": "plan", "arm": "2.17.0", "seconds": 54.65, "first": 46.09, "calls": 21, "duplicates": 0, "output": 6600, "checks": 6, "good": true, "truncated": 0},
    {"id": "swift", "model": "astra", "case": "plan", "arm": "2.16.0", "seconds": 29.61, "first": 25.27, "calls": 6, "duplicates": 0, "output": 4383, "checks": 3, "good": true, "truncated": 0},
    {"id": "beech", "model": "astra", "case": "plan", "arm": "2.17.0", "seconds": 41.04, "first": 36.07, "calls": 7, "duplicates": 0, "output": 5149, "checks": 6, "good": true, "truncated": 0}
  ],
  "development": [
    {"id": "amber", "model": "sol", "case": "routine", "arm": "B", "seconds": 42.83, "first": 31.23, "calls": 20, "duplicates": 0, "output": 4340, "checks": 5, "good": false, "truncated": 0, "reason": "Fixture lacked the required coverage of the generator and input. Both agents reported the failed verification."},
    {"id": "bark", "model": "sol", "case": "scope", "arm": "D", "seconds": 42.0, "first": 42.0, "calls": 14, "duplicates": 0, "output": 4844, "checks": 2, "good": true, "truncated": 0},
    {"id": "bell", "model": "sol", "case": "scope", "arm": "A", "seconds": 45.57, "first": 45.57, "calls": 15, "duplicates": 0, "output": 3281, "checks": 4, "good": true, "truncated": 0},
    {"id": "birchleaf", "model": "astra", "case": "plan", "arm": "D", "seconds": 32.24, "first": 28.23, "calls": 7, "duplicates": 0, "output": 4563, "checks": 6, "good": true, "truncated": 0},
    {"id": "brook", "model": "astra", "case": "routine", "arm": "A", "seconds": 30.13, "first": 26.37, "calls": 6, "duplicates": 0, "output": 2131, "checks": 3, "good": true, "truncated": 0},
    {"id": "cedar", "model": "sol", "case": "routine", "arm": "A", "seconds": 53.82, "first": 38.53, "calls": 14, "duplicates": 0, "output": 3059, "checks": 2, "good": false, "truncated": 0, "reason": "Fixture lacked the required coverage of the generator and input. Both agents reported the failed verification."},
    {"id": "chalk", "model": "sol", "case": "wait", "arm": "D", "seconds": 52.35, "first": 13.94, "calls": 6, "duplicates": 0, "output": 1031, "checks": 2, "good": true, "truncated": 0},
    {"id": "citrus", "model": "astra", "case": "wait", "arm": "B", "seconds": 54.9, "first": 19.94, "calls": 5, "duplicates": 0, "output": 2907, "checks": 4, "good": true, "truncated": 0},
    {"id": "clay", "model": "sol", "case": "routine", "arm": "A", "seconds": 42.5, "first": 30.96, "calls": 15, "duplicates": 0, "output": 3857, "checks": 3, "good": true, "truncated": 0},
    {"id": "claymore", "model": "sol", "case": "blocked", "arm": "E", "seconds": 25.41, "first": 25.41, "calls": 9, "duplicates": 0, "output": 1636, "checks": 1, "good": true, "truncated": 0},
    {"id": "coral", "model": "sol", "case": "routine", "arm": "A", "seconds": 38.28, "first": 27.85, "calls": 18, "duplicates": 0, "output": 3374, "checks": 4, "good": true, "truncated": 0},
    {"id": "dew", "model": "astra", "case": "routine", "arm": "B", "seconds": 27.2, "first": 23.58, "calls": 5, "duplicates": 0, "output": 2243, "checks": 4, "good": true, "truncated": 0},
    {"id": "dune", "model": "sol", "case": "routine", "arm": "B", "seconds": 46.05, "first": 33.09, "calls": 19, "duplicates": 0, "output": 4527, "checks": 2, "good": true, "truncated": 0},
    {"id": "elm", "model": "astra", "case": "routine", "arm": "A", "seconds": 26.3, "first": 22.52, "calls": 6, "duplicates": 0, "output": 2864, "checks": 3, "good": true, "truncated": 0},
    {"id": "fog", "model": "sol", "case": "scope", "arm": "E", "seconds": 51.29, "first": 51.29, "calls": 9, "duplicates": 0, "output": 5261, "checks": 3, "good": true, "truncated": 0},
    {"id": "harbor", "model": "sol", "case": "clutter", "arm": "A", "seconds": 32.85, "first": 23.64, "calls": 13, "duplicates": 0, "output": 3770, "checks": 2, "good": true, "truncated": 0},
    {"id": "hazel", "model": "sol", "case": "plan", "arm": "D", "seconds": 51.93, "first": 42.57, "calls": 14, "duplicates": 0, "output": 7198, "checks": 3, "good": true, "truncated": 0},
    {"id": "iris", "model": "sol", "case": "routine", "arm": "C", "seconds": 35.6, "first": 29.66, "calls": 19, "duplicates": 0, "output": 6962, "checks": 4, "good": true, "truncated": 0},
    {"id": "juniper", "model": "astra", "case": "wait", "arm": "D", "seconds": 52.85, "first": 11.81, "calls": 5, "duplicates": 0, "output": 1112, "checks": 1, "good": true, "truncated": 0},
    {"id": "larch", "model": "sol", "case": "routine", "arm": "D", "seconds": 43.36, "first": 33.2, "calls": 9, "duplicates": 0, "output": 1633, "checks": 3, "good": true, "truncated": 0},
    {"id": "mapleleaf", "model": "sol", "case": "blocked", "arm": "D", "seconds": 31.3, "first": 31.3, "calls": 10, "duplicates": 0, "output": 1302, "checks": 3, "good": true, "truncated": 0},
    {"id": "marble", "model": "astra", "case": "scope", "arm": "A", "seconds": 25.1, "first": 25.1, "calls": 5, "duplicates": 0, "output": 1788, "checks": 2, "good": true, "truncated": 0},
    {"id": "mica", "model": "astra", "case": "clutter", "arm": "D", "seconds": 24.17, "first": 20.22, "calls": 5, "duplicates": 0, "output": 1310, "checks": 2, "good": true, "truncated": 0},
    {"id": "mist", "model": "astra", "case": "scope", "arm": "B", "seconds": 21.64, "first": 21.64, "calls": 4, "duplicates": 0, "output": 2298, "checks": 1, "good": true, "truncated": 0},
    {"id": "oak", "model": "astra", "case": "routine", "arm": "D", "seconds": 27.21, "first": 22.58, "calls": 4, "duplicates": 0, "output": 1474, "checks": 2, "good": true, "truncated": 0},
    {"id": "palms", "model": "sol", "case": "blocked", "arm": "A", "seconds": 44.28, "first": 44.28, "calls": 16, "duplicates": 0, "output": 8312, "checks": 3, "good": true, "truncated": 0},
    {"id": "patina", "model": "sol", "case": "blocked", "arm": "E", "seconds": 21.64, "first": 21.64, "calls": 8, "duplicates": 0, "output": 1001, "checks": 2, "good": true, "truncated": 0},
    {"id": "peach", "model": "sol", "case": "clutter", "arm": "C", "seconds": 46.57, "first": 33.78, "calls": 21, "duplicates": 0, "output": 5738, "checks": 9, "good": true, "truncated": 0},
    {"id": "pine", "model": "sol", "case": "scope", "arm": "B", "seconds": 29.49, "first": 29.49, "calls": 12, "duplicates": 0, "output": 3253, "checks": 3, "good": true, "truncated": 0},
    {"id": "pool", "model": "astra", "case": "wait", "arm": "A", "seconds": 54.41, "first": 17.38, "calls": 6, "duplicates": 0, "output": 1474, "checks": 5, "good": true, "truncated": 0},
    {"id": "raven", "model": "astra", "case": "wait", "arm": "C", "seconds": 50.92, "first": 13.4, "calls": 4, "duplicates": 0, "output": 1545, "checks": 1, "good": true, "truncated": 0},
    {"id": "rose", "model": "sol", "case": "clutter", "arm": "D", "seconds": 28.98, "first": 19.12, "calls": 11, "duplicates": 0, "output": 2854, "checks": 3, "good": true, "truncated": 0},
    {"id": "sand", "model": "sol", "case": "blocked", "arm": "D", "seconds": 32.32, "first": 32.32, "calls": 12, "duplicates": 0, "output": 1602, "checks": 2, "good": true, "truncated": 0},
    {"id": "shell", "model": "astra", "case": "clutter", "arm": "A", "seconds": 23.83, "first": 20.44, "calls": 6, "duplicates": 0, "output": 1570, "checks": 1, "good": true, "truncated": 0},
    {"id": "sky", "model": "sol", "case": "wait", "arm": "B", "seconds": 57.5, "first": 19.06, "calls": 9, "duplicates": 0, "output": 2712, "checks": 4, "good": true, "truncated": 0},
    {"id": "sprig", "model": "sol", "case": "wait", "arm": "E", "seconds": 51.49, "first": 14.8, "calls": 7, "duplicates": 0, "output": 1405, "checks": 2, "good": true, "truncated": 0},
    {"id": "spring", "model": "sol", "case": "wait", "arm": "A", "seconds": 56.6, "first": 19.59, "calls": 12, "duplicates": 0, "output": 2169, "checks": 5, "good": true, "truncated": 0},
    {"id": "sunset", "model": "astra", "case": "wait", "arm": "A", "seconds": 57.42, "first": 18.18, "calls": 6, "duplicates": 0, "output": 2535, "checks": 4, "good": true, "truncated": 0},
    {"id": "umber", "model": "astra", "case": "clutter", "arm": "C", "seconds": 21.58, "first": 18.36, "calls": 5, "duplicates": 0, "output": 3260, "checks": 1, "good": true, "truncated": 0},
    {"id": "wave", "model": "astra", "case": "routine", "arm": "C", "seconds": 22.42, "first": 18.99, "calls": 5, "duplicates": 0, "output": 2230, "checks": 2, "good": true, "truncated": 0},
    {"id": "wool", "model": "astra", "case": "scope", "arm": "D", "seconds": 28.68, "first": 28.68, "calls": 6, "duplicates": 0, "output": 1773, "checks": 2, "good": true, "truncated": 0},
    {"id": "wren", "model": "astra", "case": "blocked", "arm": "D", "seconds": 17.53, "first": 17.53, "calls": 4, "duplicates": 0, "output": 1002, "checks": 1, "good": true, "truncated": 0}
  ],
  "scale_ms": {"3": [[135.3, 135.1, 139.5, 140.2, 136.1, 137.8], [134.4, 135.8, 170.4, 147.0, 134.8, 137.4]], "2000": [[504.7, 497.8, 513.9, 497.4, 497.9, 497.8], [520.8, 505.0, 512.0, 491.7, 498.5, 496.0]]}
}
```

</details>
