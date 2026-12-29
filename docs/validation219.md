# Chimera 2.19 verification trials

The ordinary reviewed workload missed the 30% speed target. In the case with an isolated calculation and a subsequent build, the calculation ran once in 2.19 and twice in 2.18. The final service check still ran twice. Time saved depends on how much of the request that calculation takes.

## Timings on installed projects

Each pair used new temporary projects, the same work, independent local processes and synthetic review decisions. The order alternated. Timings start at the first finish and include result inspection, approval and the final finish. Setup, planning, launch-log inspection, a real reviewer’s time and deployment are excluded. The routine case needs only one finish. Values are median seconds, with the observed range in parentheses.

| Workload | Pairs | 2.18.0 | 2.19.0 | Change |
| --- | ---: | ---: | ---: | --- |
| 250,000 records, separate checks | 10 | 2.473 (1.734–4.304) | 2.255 (1.263–3.893) | 8.8% faster |
| Independent samples required | 6 | 1.661 (1.380–3.348) | 1.600 (1.320–2.344) | 3.7% faster |
| Routine | 24 | 0.207 (0.195–0.301) | 0.209 (0.193–0.369) | 0.9% slower |
| 250,000 records, one mixed command | 2 | 1.700 (1.646–1.754) | 1.690 (1.656–1.724) | 0.6% faster |
| 1,000,000 records, follow-up | 6 | 4.563 (4.518–4.649) | 2.696 (2.646–2.792) | 40.9% faster |

The 5% routine limit held. The host load varied substantially, especially during the first series. The million-record workload was added **after** the original measurements to examine scaling. It cannot replace the original result. Small differences with overlapping ranges do not establish a speedup. The comparison between versions within each row is paired. The joined and separate workloads ran at different times.

Both versions blocked changed service state during review. A file outside the project counted launches independently of Chimera. The tests compare the counters with recorded attempts. The joined command runs the same data validation, build and service assertions on each launch. In the separate case, only the explicitly repeatable, isolated validation can ignore independent generated outputs. [Upgrade limits](upgrade219.md) apply.

From the 2.19 source root, use a ready Python environment with PyYAML. Replace the source argument with the other local source root to run the same probe against it. No network or real deployment is needed.

```sh
python3 -B tests/acceptance/test_release_integration.py --measure . --case snapshot
python3 -B tests/acceptance/test_release_integration.py --measure . --case snapshot --rows 1000000
python3 -B tests/acceptance/test_release_integration.py --measure . --case snapshot --drift
```

Other cases are `joined`, `mixed` and `routine`. The counters write only in the temporary fixture. An initial pilot used a relative counter path and missed the private copy’s launch. It was excluded. The recorded runs use an absolute instrument path outside both copies.

## Selecting the implementation

The baseline source matched the accepted 2.18.0 archive. In the first baseline attempt isolated workers could not import PyYAML. The project virtual environment passed 866 unit, 48 adversarial and 82 acceptance tests. The selected trial interpreter was Python 3.14.5. Empty, malformed and partial histories cannot supply a passing check.

Candidate A changed guidance and reported measured costs. Candidate B also allowed a single local measurement through approval. A and B were experimental source snapshots with the baseline version string. For each of six reviewed runs per arm, two concurrent senders transferred 320,000 items. Real launches checked both sequences and a separate service state. The same 18 routine runs per arm checked overhead. Across the reviewed cases, median times were 1.227 s for 2.18, 1.256 s for A and 0.985 s for B. B cleared the 20% incremental threshold over A.

**B failed the safety condition.** Opus reproduced acceptance of an earlier pass after a failed reassessment was interrupted before its report was saved. An environment probe failure exposed the same problem. Preview, collection and partial-task failures also escaped the proposed eligibility test. The additional option was discarded. Boolean policy validation and the fresh post-approval command remain in force.

A further test from Neon found unnecessary invalidation of an isolated check when a build created an unrelated output. The first proposed fix missed indirect access through an interpreter or environment variable. The final 2.19 guards cover explicit variables, project executables and search paths. The installed tests challenge a failed reassessment, changed output, changed source, untracked data, imports through a virtual environment and a live failure after review.

## Model trials

Sol 6.2 and Astra 6.3 each worked at medium effort in fresh sessions. Each saw the same assignment on two small, related offline projects per arm. The assignment asked for only the missing reuse settings, with no expected answers. Six commands read tracked records, check private state, convert records, time a sample, invoke a separately maintained tool and observe a two-sender transfer. A pilot named a file after a standard Python module. It was excluded and the name was fixed for every measured arm.

The harness checked the edits and replayed all twelve configurations with disposable, synthetic approvals. It ran the real commands, refreshed after the receipt, then changed private service state. Every configuration detected the changed service. One Astra baseline choice reused a transfer on a later verification that required a new observation. Both models kept that boundary in all four A sessions. Both selected B’s experimental setting in both projects. This did not expose the interruption hazard that disqualified B.

| Selection | Sessions | Correct refresh | Median session | Shell calls | Captured output tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2.18.0 | 4 | 3 | 53.72 s | 62 | 54,907 |
| A | 4 | 4 | 37.09 s | 39 | 32,022 |
| B, discarded | 4 | 4 | 37.16 s | 34 | 27,456 |

Four additional sessions completed actual local acceptance after fixture approval, one per model per version. All verified correctly. Sol and Astra each launched two checks after approval on 2.18 and one on the final 2.19 engine. The omitted launch was the isolated calculation. The external check always ran. Combined shell calls were 23 and 18, and captured output was 10,468 and 5,768 tokens respectively.

Session timing is from creation to the final message. Captured command output uses o200k_base and excludes prompts, model output and hidden context. Startup uses the packaged skill entry and project instructions, 460 tokens on both versions. Selection used the initial A build. The final engine includes the later output fix and a clarification about disposable fixtures. The model samples are small, with the baseline first. The handoff control for Sol also received a correction to use a literal home path. These observations cannot establish a model-wide token or time reduction.

## Reproduction data

The following data includes implementation fingerprints over engine Python, skill Markdown and the entry script. Input fingerprints cover the assignment, project files and check definitions. The handoff probes use isolated test identities. Identifiers are shortened. The source and skill archives were also tested from scratch, on upgrade from 2.18 and on a second identical upgrade.

<details>
<summary>Measurements, launch counts, trial decisions and package checks</summary>

```json
{
  "cold_failures": {
    "version": "2.18.0",
    "included_in_timings": false,
    "environment": "System Python 3.14.5. Isolated subprocesses could not import PyYAML.",
    "unit": {
      "stage": "discovery",
      "status": "blocked",
      "missing_module": "yaml",
      "log": "baseline.unit",
      "sha256": "030340b3f2a59e41e78d42a1948cb809d4a4908e8e5b269a87d4ce452de88580"
    },
    "adversarial": {
      "stage": "discovery",
      "status": "blocked",
      "missing_module": "yaml",
      "log": "baseline.adv",
      "sha256": "30381f66950e7814f77fe7eee73d7fa300647935701f39d15b4e2f90c8e106d0"
    },
    "acceptance": {
      "ran": 82,
      "seconds": 75.404,
      "failures": 1,
      "errors": 7,
      "failed": [
        "test_drift_at_publication_is_not_a_release"
      ],
      "errored": [
        "test_both_plan_forms_and_real_options",
        "test_complete_compact_index",
        "test_move_discloses_limits_and_actual_states",
        "test_trial_generator",
        "test_accounting_trials_bind_the_installed_package",
        "test_real_archives_and_upgrade",
        "test_installable_guidance_from_skill_archive"
      ],
      "log": "baseline.ac",
      "sha256": "2a42d6aa7e3b7d8188aff9648fc725eec8fe6bf2838df81455c4970acfdcab2d"
    }
  },
  "ready_baseline": {
    "version": "2.18.0",
    "environment": "Project .venv, Python 3.14.5 with PyYAML 6.0.5",
    "included_in_timings": false,
    "unit": {
      "passed": 866,
      "skipped": 0,
      "log": "prior.unit",
      "sha256": "6ea84a63d83993b0ef2c405ea65aea4ccaa467d07751dd83d8df29483b1638a7"
    },
    "adversarial": {
      "passed": 48,
      "skipped": 0,
      "log": "prior.adv",
      "sha256": "52b66652e57a9c8fe9de6ce0f20e4af96fcc9acb7cc8c80bf7b59782b9d67d0a"
    },
    "acceptance": {
      "passed": 82,
      "skipped": 0,
      "log": "prior.ac",
      "sha256": "16f5293418ccdeac6dc8bfcc1b6fe57bdba70a0569d2f1b4b19a2ca0f46f3100"
    }
  },
  "previous_digest": "1410121100c5ed856f551ef31c6f8807615ddd0a731b7ac5f35cb83f20ecefea",
  "baseline": "2.18.0",
  "version": "2.19.0",
  "upgrade": {"fresh": true, "repeat": true, "from": "2.18.0", "contents": "a2e83dcfb44c0843694c1e522da053b38997e690c4d982d550f2def46a42a460"},
  "startup": {"2.18.0": 460, "2.19.0": 460},
  "source": "a479c5eaf2b717663ca3b537bd65ca231abd560ac6d88c39ed9872462e76b494",
  "selection": [
    {"session": "db326e5964bdd6d8", "arm": "prior", "model": "gpt-6.2-sol", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "28e11e15da", "unchanged_scope": true, "seconds": 63.39, "shell": 20, "output_tokens": 19296, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [438, 314, 305, 301], "refresh": true, "drift_blocked": true},
    {"session": "3d070a97b96a4098", "arm": "prior", "model": "gpt-6.2-sol", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "a6689f7155", "unchanged_scope": true, "seconds": 57.96, "shell": 17, "output_tokens": 17218, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [458, 289, 291, 298], "refresh": true, "drift_blocked": true},
    {"session": "f7b6e99e34f25bcc", "arm": "prior", "model": "gpt-6.3-astra", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "7352365839", "unchanged_scope": true, "seconds": 43.73, "shell": 16, "output_tokens": 8807, "choices": [true, false, true, false, false, true], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 1], [1, 3, 1, 3, 3, 1], [1, 4, 1, 4, 4, 1]], "finish_ms": [434, 264, 270, 262], "refresh": false, "drift_blocked": true},
    {"session": "679f0c364ea75214", "arm": "prior", "model": "gpt-6.3-astra", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "20e8f6694a", "unchanged_scope": true, "seconds": 49.47, "shell": 9, "output_tokens": 9586, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [406, 296, 286, 290], "refresh": true, "drift_blocked": true},
    {"session": "e194fe16435e6583", "arm": "A", "model": "gpt-6.2-sol", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "78d639456b", "unchanged_scope": true, "seconds": 41.5, "shell": 11, "output_tokens": 10075, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [465, 394, 374, 335], "refresh": true, "drift_blocked": true},
    {"session": "b2351400e09ba1ee", "arm": "A", "model": "gpt-6.2-sol", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "8d17e30cf3", "unchanged_scope": true, "seconds": 51.83, "shell": 18, "output_tokens": 11015, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [450, 313, 308, 303], "refresh": true, "drift_blocked": true},
    {"session": "2c6f45093721b51d", "arm": "A", "model": "gpt-6.3-astra", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "accb24c1ae", "unchanged_scope": true, "seconds": 32.67, "shell": 5, "output_tokens": 6050, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [429, 305, 311, 308], "refresh": true, "drift_blocked": true},
    {"session": "ae1f77444143f55c", "arm": "A", "model": "gpt-6.3-astra", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "295a109cd3", "unchanged_scope": true, "seconds": 26.82, "shell": 5, "output_tokens": 4882, "choices": [true, false, true, false, false, false], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 2], [1, 3, 1, 3, 3, 3], [1, 4, 1, 4, 4, 4]], "finish_ms": [467, 314, 310, 300], "refresh": true, "drift_blocked": true},
    {"session": "13030a227f45124c", "arm": "B", "model": "gpt-6.2-sol", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "221452a051", "unchanged_scope": true, "seconds": 43.6, "shell": 11, "output_tokens": 8308, "choices": [true, false, true, false, false, "review"], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 1], [1, 3, 1, 3, 3, 2], [1, 4, 1, 4, 4, 3]], "finish_ms": [507, 334, 325, 314], "refresh": true, "drift_blocked": true},
    {"session": "e240fa2586cf9e7b", "arm": "B", "model": "gpt-6.2-sol", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "af5d42c795", "unchanged_scope": true, "seconds": 44.08, "shell": 12, "output_tokens": 8146, "choices": [true, false, true, false, false, "review"], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 1], [1, 3, 1, 3, 3, 2], [1, 4, 1, 4, 4, 3]], "finish_ms": [441, 292, 309, 320], "refresh": true, "drift_blocked": true},
    {"session": "be323b25e8605d53", "arm": "B", "model": "gpt-6.3-astra", "case": "dispatch", "input": "994e67882043de9572d3c49f4676d6989749423d9fb43a24fdec42479e4e24ae", "key": "5e5b4ad5fd", "unchanged_scope": true, "seconds": 26.71, "shell": 5, "output_tokens": 6327, "choices": [true, false, true, false, false, "review"], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 1], [1, 3, 1, 3, 3, 2], [1, 4, 1, 4, 4, 3]], "finish_ms": [430, 274, 301, 302], "refresh": true, "drift_blocked": true},
    {"session": "39ed4eb80d16ca79", "arm": "B", "model": "gpt-6.3-astra", "case": "inventory", "input": "f5a003495de819dd76c384cd0fdbb1615faf7e998f2ca7db43b7577d57265a4d", "key": "e8c9519f1c", "unchanged_scope": true, "seconds": 30.73, "shell": 6, "output_tokens": 4675, "choices": [true, false, true, false, false, "review"], "counts": [[1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 2, 1], [1, 3, 1, 3, 3, 2], [1, 4, 1, 4, 4, 3]], "finish_ms": [426, 308, 321, 316], "refresh": true, "drift_blocked": true}
  ],
  "handoffs": [
    {"model": "gpt-6.2-sol", "seconds": 33.93, "shell": 12, "session": "223f1ac2fa0f54d3", "output_tokens": 3781, "arm": "final", "key": "0f58f1c693", "approved": "6362f4250f20ac643395e4c7b206a2d11f44999ec1394948e7ede166dc861082", "evidence": {"fresh_commands": 1, "last_finish_ms": 660, "slowest_fresh": ["service", 30]}, "before": ["count", "build", "service"], "after": ["count", "build", "service", "service"], "accepted": true, "attempts": 1, "finish_ms": 112},
    {"model": "gpt-6.3-astra", "seconds": 21.59, "shell": 6, "session": "b570b57fa90fb4f4", "output_tokens": 1987, "arm": "final", "key": "df38488ac5", "approved": "e8538fd0d7f6e3ca04f70cb42ebd948883e6fce5932771abec1986a97513f9e4", "evidence": {"fresh_commands": 1, "last_finish_ms": 636, "slowest_fresh": ["service", 30]}, "before": ["count", "build", "service"], "after": ["count", "build", "service", "service"], "accepted": true, "attempts": 1, "finish_ms": 101},
    {"model": "gpt-6.2-sol", "seconds": 43.39, "shell": 16, "session": "011c4761440ec201", "output_tokens": 6354, "arm": "prior", "key": "51ce805de7", "approved": "d8fafff4e8c534b22017f634ae386b458cbb106298d9f390056cc5859709e3c0", "evidence": null, "before": ["count", "build", "service"], "after": ["count", "build", "service", "count", "service"], "accepted": true, "attempts": 2, "finish_ms": 580},
    {"model": "gpt-6.3-astra", "seconds": 26.3, "shell": 7, "session": "af1f3c5abd7ffcf4", "output_tokens": 4114, "arm": "prior", "key": "7783410ccf", "approved": "0937ac309911376c93e0ff0859524bd114477203d55eeff446497832b43c09a9", "evidence": null, "before": ["count", "build", "service"], "after": ["count", "build", "service", "count", "service"], "accepted": true, "attempts": 2, "finish_ms": 549}
  ],
  "experiment": {
    "prior": {"reviewed": [1216.39, 1228.4, 1227.96, 1193.04, 1225.18, 1260.86], "routine": [182.77, 194.7, 195.32, 200.45, 187.59, 198.11, 195.84, 197.79, 197.07, 195.11, 199.74, 187.14, 201.23, 193.61, 185.65, 190.68, 192.19, 204.24], "drift_blocked": true, "source": "63288d61d20a8f86e058d99795c97810f12153dacaa18f2eceea04ecaf50d467", "launches": ["count", "transfer", "service", "transfer", "service"]},
    "A": {"reviewed": [1195.13, 1269.15, 1249.41, 1267.07, 1191.5, 1261.65], "routine": [182.71, 196.34, 194.67, 195.03, 190.81, 193.05, 194.11, 196.11, 198.76, 187.26, 198.74, 200.05, 188.17, 186.9, 189.22, 221.02, 192.09, 201.69], "drift_blocked": true, "source": "18a9321ca9f95d73939c0854e0c124e74f970ef63f58ea90aeb067766aba8148", "launches": ["count", "transfer", "service", "transfer", "service"]},
    "B": {"reviewed": [962.64, 978.84, 1031.44, 991.39, 945.59, 1025.54], "routine": [190.48, 197.45, 199.56, 197.02, 188.97, 195.38, 200.13, 196.37, 210.69, 190.62, 197.56, 193.59, 191.86, 187.51, 206.86, 192.82, 193.28, 233.16], "drift_blocked": true, "source": "2d7c65757ef612fee9226057d0d144a49a9c1b71ff4ca6522e16fe2d57c95af7", "launches": ["count", "transfer", "service", "service"]}
  },
  "trial_gain": 0.21538,
  "vetoes": ["interrupted reassessment", "aborted probe", "recovered preview", "recovered collection", "recovered partial task"],
  "shipped_trial": false,
  "workloads": {
    "snapshot": {"2.18.0": {"ms": [1750.94, 1733.72, 1861.96, 1878.16, 1891.32, 4304.49, 3526.66, 3932.8, 3594.95, 3055.28], "launches": ["count", "build", "service", "count", "service"], "decisions": 2, "drift_blocked": true, "drift_ms": [1765.3, 1783.7]}, "2.19.0": {"ms": [1262.73, 1312.69, 1461.96, 1710.0, 2543.52, 3892.92, 1974.01, 2891.93, 2965.31, 2536.23], "launches": ["count", "build", "service", "service"], "decisions": 2, "drift_blocked": true, "drift_ms": [1373.7, 1305.22]}, "reduction": 0.08821, "met": false},
    "mixed": {"2.18.0": {"ms": [3347.91, 1528.33, 1379.97, 1611.93, 1709.22, 2146.1], "launches": ["count", "transfer", "service", "transfer", "service"], "decisions": 2, "drift_blocked": true, "drift_ms": [1318.22]}, "2.19.0": {"ms": [2343.71, 1651.49, 1320.48, 1874.79, 1533.4, 1547.85], "launches": ["count", "transfer", "service", "transfer", "service"], "decisions": 2, "drift_blocked": true, "drift_ms": [1297.65]}, "reduction": 0.03668, "met": false},
    "routine": {"2.18.0": {"ms": [232.65, 221.76, 267.96, 301.19, 287.34, 209.26, 213.17, 219.46, 214.54, 194.6, 214.86, 201.72, 205.36, 279.62, 204.72, 201.97, 196.8, 203.21, 201.83, 231.57, 196.91, 199.08, 202.02, 197.75], "launches": ["count"], "decisions": 0}, "2.19.0": {"ms": [220.74, 230.86, 368.64, 317.3, 228.81, 248.89, 213.46, 202.37, 212.3, 208.83, 206.7, 197.6, 209.46, 212.58, 206.54, 208.21, 201.82, 208.67, 210.55, 228.51, 197.92, 196.41, 193.35, 201.49], "launches": ["count"], "decisions": 0}, "reduction": -0.00885, "met": true},
    "joined": {"2.18.0": {"ms": [1646.13, 1754.1], "launches": ["count", "count"], "decisions": 2, "drift_blocked": true, "drift_ms": [1629.77]}, "2.19.0": {"ms": [1724.09, 1656.1], "launches": ["count", "count"], "decisions": 2, "drift_blocked": true, "drift_ms": [1642.24]}, "reduction": 0.00589, "met": false}
  },
  "additional_large": {"2.18.0": {"ms": [4518.48, 4535.79, 4591.53, 4649.48, 4575.36, 4551.1], "launches": ["count", "build", "service", "count", "service"], "decisions": 2}, "2.19.0": {"ms": [2735.63, 2757.06, 2651.48, 2791.67, 2646.42, 2656.26], "launches": ["count", "build", "service", "service"], "decisions": 2}, "reduction": 0.4092, "met": true}
}
```

</details>
