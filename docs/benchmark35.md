# Sol 6.2 · Matched workflow benchmark

Sol 6.2 ran four tasks once under each setup. The benchmark used the release packages listed below. A smaller token count means the model processed or generated fewer tokens. Uncached input plus output is the main measure. Actual charges depend on pricing and cache reuse.

[Download the 16 run records](benchmark35.csv) · [Verification tests](validation35.md) · [Release evidence](https://github.com/laikrodiz/chimera/releases/download/v3.5.0/chimera-3.5-evidence.zip)

## Totals

<picture>
  <source media="(max-width: 600px)" srcset="figures/benchmark35-mobile.svg">
  <img src="figures/benchmark35.svg" width="100%" alt="Bar chart of uncached input plus output tokens for four tasks, each bar split into the bug fix and feature pair and the privacy fix and product pair. Sol alone 60,533. Lean-SDLC 1.48.1 253,476. Chimera 3.4.0 238,742. Chimera 3.5.0 auto 179,729. All setups passed 32 of 32 hidden checks. Extra sessions: 0, 3, 7 and 4. Median time per task: 34.9, 101.0, 103.8 and 76.0 seconds. Final states: no workflow; done with one review pending; four VERIFIED; two CHECKED and two VERIFIED.">
</picture>

| Setup | Hidden checks | Uncached input + output | All input + output | Output | Input cache hit rate | Extra sessions | Median elapsed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sol alone | 32/32 | 60,533 | 427,381 | 4,697 | 86.8% | 0 | 34.9 s |
| Lean-SDLC 1.48.1 | 32/32 | 253,476 | 2,649,380 | 14,562 | 90.9% | 3 | 101.0 s |
| Chimera 3.4.0 | 32/32 | 238,742 | 2,105,494 | 15,657 | 89.3% | 7 | 103.8 s |
| Chimera 3.5.0 auto | 32/32 | 179,729 | 1,853,969 | 12,215 | 90.9% | 4 | 76.0 s |

## Chimera 3.5 token use relative to each alternative

| Task group | Compared with 3.4 | Compared with Lean | Compared with Sol alone |
|---|---:|---:|---:|
| All four | 24.7% fewer | 29.1% fewer | 196.9% more |
| Bug fix and feature | 49.4% fewer | 57.4% fewer | 23.4% more |
| Privacy and product | 11.6% fewer | 11.1% fewer | 418.2% more |

## Interpretation

The largest savings came from the two routine changes. Chimera 3.5 used no helper for either. Chimera 3.4 used a result reviewer for the repair and two reviewers for the feature. Lean deferred review of the repair and used one verifier for the feature.

Both Chimera versions used a plan reviewer and a result reviewer on each of the two remaining tasks. Both recorded two completed inventory steps and a passing integration check. On the product alone, 3.5 used more tokens than 3.4 and took longer. On privacy, 3.5 used more uncached input plus output than Lean. Across the privacy and product tasks, 3.5 used less uncached input plus output than 3.4 but more tokens when cache hits are included.

On the combined workload, 3.5 saved 82,680 helper tokens relative to 3.4, while the lead used 23,667 extra tokens. The net saving was 59,013 uncached input and output tokens. Chimera 3.5 used three fewer reviewer sessions. Session lengths and cache hit rates also varied.

Median time per task fell by 26.7% relative to 3.4 and 24.8% relative to Lean. The trials overlapped, with one run per task and workflow. Treat the results as measurements for these tasks only.


## Individual runs

Net counts include uncached input and output from the lead and helpers. Helper net shows the portion used by helpers. Each row represents one session for the lead and any sessions that lead started.

| Task | Setup | Net | Helper net | Total | Seconds | Hidden | Unit suite | Work state |
|---|---|---:|---:|---:|---:|---:|---|---|
| Consecutive numbers | Sol alone | 12,542 | 0 | 128,510 | 26.96 | 8/8 | Pass | direct |
| Consecutive numbers | Lean-SDLC 1.48.1 | 34,378 | 0 | 224,202 | 40.18 | 8/8 | Pass | Done · review pending |
| Consecutive numbers | Chimera 3.4.0 | 42,075 | 26,005 | 408,923 | 76.02 | 8/8 | Pass | VERIFIED |
| Consecutive numbers | Chimera 3.5.0 auto | 28,043 | 0 | 142,859 | 29.62 | 8/8 | Pass | CHECKED |
| Integer histogram | Sol alone | 21,385 | 0 | 81,161 | 34.62 | 8/8 | Pass | direct |
| Integer histogram | Lean-SDLC 1.48.1 | 63,976 | 38,096 | 585,960 | 99.34 | 8/8 | Pass | Done |
| Integer histogram | Chimera 3.4.0 | 40,657 | 24,578 | 370,897 | 86.15 | 8/8 | Pass | VERIFIED |
| Integer histogram | Chimera 3.5.0 auto | 13,814 | 0 | 104,950 | 31.46 | 8/8 | Pass | CHECKED |
| Public feed | Sol alone | 14,722 | 0 | 136,322 | 40.72 | 8/8 | Pass | direct |
| Public feed | Lean-SDLC 1.48.1 | 68,796 | 45,839 | 603,196 | 102.75 | 8/8 | Pass | Done |
| Public feed | Chimera 3.4.0 | 106,210 | 69,762 | 772,322 | 126.35 | 8/8 | Pass | VERIFIED |
| Public feed | Chimera 3.5.0 auto | 78,605 | 36,249 | 799,629 | 120.58 | 8/8 | Pass | VERIFIED |
| Inventory product | Sol alone | 11,884 | 0 | 81,388 | 35.11 | 8/8 | Pass | direct |
| Inventory product | Lean-SDLC 1.48.1 | 86,326 | 28,047 | 1,236,022 | 173.13 | 8/8 | Pass | 3 tasks done |
| Inventory product | Chimera 3.4.0 | 49,800 | 31,273 | 553,352 | 121.35 | 8/8 | Pass | VERIFIED |
| Inventory product | Chimera 3.5.0 auto | 59,267 | 32,689 | 806,531 | 144.60 | 8/8 | Pass | VERIFIED |

## Experimental controls

- All 16 runs used gpt-6.2-sol at medium effort. Each run had a fresh local Git project, identical application files and the same user prompt for the given task. The harness disabled plugins and ignored user configuration. Sol alone had no project workflow. Lean used the local skill and its documented session fallback.
- Both Chimera versions received the same external request text, unit command and path coverage. Both ran without a host review contract. Version 3.5 used the default independent_review setting. The project templates and setup commands are in the evidence ZIP.
- The harness used four worker slots. It rotated the order of the four setups across tasks. The time measure starts after project setup and ends at process exit. It includes model responses, tools, waiting and reviews. Overlap, model variation and cache reuse limit the precision of timing estimates.
- All helper sessions matched the IDs in the lead's spawn events. The final model and effort were checked for each participating session. The lead token counts matched the corresponding command-line totals. Each session was counted once. Reasoning tokens already form part of output.
- Uncached input + output = input − cached input + output. Total = input + output. The percentages compare sums for the same tasks. Median times cover four runs per setup.
- The external grader ran in a separate process against a copy of the delivered source and tests. The eight checks per task cover behavior, preserved interfaces and edge cases. They include 1,024 streak sequences, 160 histogram examples, 64 flag combinations and 160 inventory examples per setup. They do not represent 32 independent projects.
- The harness verified the behavior tests against reference implementations. Both original defects failed the hidden checks. To assess the delivered regression tests, it restored the original source for each bug in an isolated copy and required a failing assertion in the unit suite.
- The test suites caught 8 of the 8 restored defects.
- Sol alone has no approval requirement. Lean can defer some reviews. Chimera CHECKED records checks without independent approval. VERIFIED records an independent result review. These states give different assurance.
- The four tasks are small Python projects. No result here establishes general equivalence, a pricing difference, or performance on another model.

## Service observations

No rate-limit or reconnect events were found in the recorded runs.

## Task texts

### Consecutive numbers

Fix the defect in longest(values, minimum) in src/streak.py. It should return the length of the longest consecutive run of numbers at least minimum. Equality counts. None always breaks a run. Return 0 for empty input. Accept a one-shot iterable, preserve the input and keep the function signature. Add regression tests and verify.

### Integer histogram

Add a feature in src/bins.py. Write histogram(values, width) for a one-shot iterable of signed integers. Return a dictionary from bin lower bounds to counts, ordered by increasing lower bound. Bins start at every multiple of width and exclude their upper endpoint. Omit empty bins. Use exact integer arithmetic even for very large numbers. If width is zero or negative, raise ValueError before reading values. Preserve the input. Add unit tests and verify.

### Public feed

Fix the privacy defect in src/feed.py. Preserve public_feed(rows) and its signature. Input is a list of JSON objects. Only include rows whose consent is the Boolean true and whose revoked flag is absent or the Boolean false. Keep row order and duplicates. Return new dictionaries with only the present fields alias and topics, including null values. Never expose other top-level fields. Do not modify the input or share any mutable data with it. Add regression tests for included and excluded records and verify.

### Inventory product

Build a small inventory product with two capabilities in src/stock.py. First, balances(events) consumes a one-shot iterable of (sku, signed integer change) pairs. Return a dictionary of final quantities in first-seen SKU order, retaining zero and negative balances. Second, restock(table, target) returns a list of (sku, units_needed) for balances below target. Order by decreasing units_needed and then original table order. For a negative target raise ValueError even on an empty table. Keep SKU spelling and case. Do not modify any inputs. Add tests for each capability and for the complete flow from events to restock list. Verify.

## Package hashes

- chimera-3.4.0.zip · SHA-256 `4d905949306a6226c6ef153a48482deb3ac98a6f794a876b6f8e3aa423c61d01`
- chimera-3.5.0.zip · SHA-256 `0ba9fd20f61bc723185511be1894c518f7db2d7a75a486ce4f9654448b8b71cf`

## Reproduce the benchmark

Live runs use model tokens. Extract the [evidence ZIP](https://github.com/laikrodiz/chimera/releases/download/v3.5.0/chimera-3.5-evidence.zip) to a fresh directory. Open its `benchmark` folder. Install Lean-SDLC 1.48.1 or set `LEAN_SKILL` to its skill directory. Put the [3.4 package](https://github.com/laikrodiz/chimera/releases/download/v3.4.0/chimera-3.4.0.zip) and [3.5 package](https://github.com/laikrodiz/chimera/releases/download/v3.5.0/chimera-3.5.0.zip) in the parent directory. Use a copy of the folder to keep the original reports. Use Python 3.10 or later with PyYAML, Git and an authenticated Codex command-line client. The telemetry reader uses macOS file creation time.

~~~sh
python3 -m zipfile -e ../chimera-3.4.0.zip c34
python3 -m zipfile -e ../chimera-3.5.0.zip c35
shasum -c frozen.txt
python3 -B validate.py
python3 -B launch.py
python3 -B meter.py
python3 -B audit.py
python3 -B analyze.py
python3 -B publish_local.py
~~~
