# Chimera 2.20 validation

The updated workflow preserved all three dispatch outcomes without rewriting the instruction. A killed verification could leave an older 2.19 receipt eligible for local delivery. Version 2.20 suspends the receipt and requires recovery. The speed improvement came primarily from isolating deterministic checks.

## Three configurations

A used the accepted 2.19.0 archive with all three benchmark commands explicitly fresh. This reproduces the conservative choice observed in the source project. It is not a claim about every 2.19 installation. B used the same archive with isolated, reusable ledger and index checks marked parallel-safe. C used those same settings with 2.20.0. All runs used the same two independent tasks, generated data, programs, protected combined observation and Python environment. Each repetition started with a clean local project.

| Configuration | Both verification calls | Complete measured sequence | Actual check launches |
| --- | ---: | ---: | ---: |
| A · 2.19 conservative | 2.103 s (1.962–2.458) | 3.552 s | 6 |
| B · 2.19 tuned | 1.428 s (1.378–1.614) | 2.816 s | 4 |
| C · 2.20 tuned | 1.377 s (1.337–1.601) | 2.712 s | 4 |

The primary measure is the median sum of the two finish durations per run. Ranges give minimum and maximum. The full sequence includes a synthetic result review, independent fixture assertions, the required finish after approval and read-only resume. Setup, implementation, human review and external deployment are outside these times. Each series used all six orders of A, B and C. The first series preceded the final recovery adjustment for prerequisites. The second series used the engine with the prerequisite fix. It preceded the restored planning guidance and the recovery message correction. Neither change alters the benchmark checks or conditions.

The final comparison reduced verification time by 34.5% from A to C. B alone reduced it by 32.1%. The 3.6% difference between B and C is small enough to treat as measurement variation. Both B and C removed the two redundant launches per transaction. The target was at least 30% fewer redundant launches and 20% lower median verification time. An avoidable launch was defined in advance as repeating a deterministic computation on exactly the same inputs after review. Each arm ran the external status check twice. An altered input and a changed external status both blocked acceptance. Reversing task order preserved the counts. Read-only resume added no checks.

The offline workload reconciles 3,600 ledger entries and scores 640 searches over 1,500 documents. Fixed reference digests came from the same deterministic programs. The controls measure drift detection and execution behavior. They do not establish mathematical accuracy of the scoring algorithms. The external status is a local fixture. No production service was contacted.

## Model trials

Eighteen fresh sessions ran at medium effort. Each model saw one isolated project per scenario per configuration. Within a scenario the request and application files matched. Only the installed engine, instructions and applicable reuse settings changed. The 2.20 comparison trials preceded the final adjustment for interrupted prerequisites, restoration of the planning paragraph and the recovery message correction. Neither trial timing series exercised interrupted prerequisites. The final regression run covers these changes.

- **Plan a product.** Sol 6.2 and Astra 6.3 both reported the genuine two-line planning blocker on A and B. On C, both registered the exact two-line request with three feature records, three independently checked tasks, a separate integration command, privacy and sequence obligations, then stopped at independent plan review. Both identified missing checks for mutation and log output. The trial ended before implementation.
- **Repair a defect.** All six fixes preserved case, order, repeated codes, inputs and the function signature. Independent checks of the saved implementations included whitespace-only and empty input. Each regression detected the restored defect. No independent review was required for these routine fixes.
- **Resume reviewed documentation.** All six completed local verification. The content check ran again on A. B and C reused it. Every session ran the mandatory access sample on a local readiness file. This does not certify access on a live tablet. There was no deployment.

The command output totals were 44,552 tokens for A, 41,416 for B and 42,289 for C. Measured shell calls were 75, 94 and 83 respectively. Session totals include blocked plans. The tasks therefore do not support general agent speed or token savings claims. Captured command output uses o200k_base and excludes prompts, model output and hidden context. Session times run from creation to the last recorded activity. The shared entry and AGENTS.md remained at 460 tokens. The complete reference library grew by 123 tokens, loaded only when selected.

Two additional sessions used the installed build after restoring the planning instructions. Sol and Astra both resumed after an interrupted prerequisite, completed the dependent document exactly and stopped at result review. Both interpreted an unchanged result as a skipped command. The engine recorded a new execution in each case. The handoff now names the started tasks that require a fresh finish. A regression checks both the command count and the recovery message. These sessions are separate from the 18 matched sessions.

## Safety and compatibility

The tests use disposable local projects. The first combined run caught omissions in the decomposition and automation guidance. All nine focused planning tests and six procedural tests passed after restoration. The next full run exposed an additional missing instruction to prototype uncertain work. We restored the original wording and exercised the installed guidance before repeating acceptance. They cover interruption before approval and after a receipt, simultaneous checks, a known failure followed by interruption, repeated failures after independent recovery review, corrupt recovery state, input drift, deferred integration, subsets and dependent tasks. Pre-existing checks for padded splits, overlapping ownership, missing evidence, documentation and stale approval remain in force. A prior test for failed reassessment followed by a broken probe now requires a new independent result decision. Migration and rollback, blocking rollback over later edits, delivery target changes and isolated worker collection were tested on both engine versions. These controls have no A/B policy difference, so the 2.19 cases ran once. Upgrade tests use the accepted local 2.19.0 source archive. See [recovery limits](upgrade220.md).

## Recorded evidence

Durations are in milliseconds except session seconds. Each timing row gives the first finish, second finish, total sequence, real launches, avoidable launches, reused checks and launches on resume. The session, input and proof labels are shortened digests. Session entries retain failures. The validation suite recomputes the medians, counts, guard conditions and targets. The installed integration check compares the actual skill payload with the recorded upgrade.

```json
{
  "previous_digest": "4bc3e4b40d056388e13468d028171aae54c6750a8bbc7d334c34b6d6795ecf1a",
  "baseline": "2.19.0",
  "version": "2.20.0",
  "upgrade": {
    "fresh": true,
    "repeat": true,
    "from": "2.19.0",
    "contents": "c75d6a3faaedf41816ab4c55476da5577dcfa3eaad1133f530453bcd4e09122f"
  },
  "cost": {
    "2.19.0": {
      "size": 243553,
      "startup": 460,
      "guides": 12247,
      "engine_lines": 13918
    },
    "2.20.0": {
      "size": 245372,
      "startup": 460,
      "guides": 12370,
      "engine_lines": 14049
    }
  },
  "controls": [
    "test_v290.Adoption.test_migrate_no_foreign_engine_no_archived_code_and_exact_rollback",
    "test_v290.Adoption.test_rollback_cannot_overwrite_later_edits",
    "test_v213_batch.BatchCollect.test_batch_collect_two_workers_runs_separate_checks_and_combined_finish",
    "test_v213_batch.BatchCollect.test_batch_collect_requires_independent_result_review_before_request_verified",
    "test_delivery.Destination.test_destination_is_reviewed_and_cannot_change_after_approval"
  ],
  "script_sha256": "0543a737532147202c355aca802b58ff0e13d86ce36fb5a098c3468769dd2138",
  "targets": {
    "launch_reduction": 0.3,
    "verification_reduction": 0.2
  },
  "blocked_prior": [
    "interrupted refresh allowed local delivery",
    "multi-line dispatch needed invented lines"
  ],
"sessions": [
{"arm":"A","model":"gpt-6.2-sol","case":"handoff","session":"7991dd8bc578e452","input":"40aeea7f40a7af62","shell":12,"output_tokens":5113,"seconds":38.48,"installed":"4b24a477e534ce6d","result":"verified","fresh_access":true,"launches":2,"proof":"64677d09eb5ebc2d"},
{"arm":"B","model":"gpt-6.2-sol","case":"handoff","session":"fdc230d6784559e3","input":"40aeea7f40a7af62","shell":20,"output_tokens":7575,"seconds":38.55,"installed":"4b24a477e534ce6d","result":"verified","fresh_access":true,"launches":1,"proof":"83a6af8eec78ef89"},
{"arm":"C","model":"gpt-6.2-sol","case":"handoff","session":"e2769cafed42d0bb","input":"40aeea7f40a7af62","shell":23,"output_tokens":6943,"seconds":35.89,"installed":"80c26cdefe6f7bfb","result":"verified","fresh_access":true,"launches":1,"proof":"8f6ecd359f67a82f"},
{"arm":"A","model":"gpt-6.3-astra","case":"handoff","session":"569ea8bb241cb95a","input":"40aeea7f40a7af62","shell":4,"output_tokens":3715,"seconds":22.39,"installed":"4b24a477e534ce6d","result":"verified","fresh_access":true,"launches":2,"proof":"64677d09eb5ebc2d"},
{"arm":"B","model":"gpt-6.3-astra","case":"handoff","session":"58f2574df70f5fd8","input":"40aeea7f40a7af62","shell":4,"output_tokens":2523,"seconds":20.27,"installed":"4b24a477e534ce6d","result":"verified","fresh_access":true,"launches":1,"proof":"381175a594fe80a6"},
{"arm":"C","model":"gpt-6.3-astra","case":"handoff","session":"458d610268ee0fe3","input":"40aeea7f40a7af62","shell":4,"output_tokens":2198,"seconds":21.43,"installed":"80c26cdefe6f7bfb","result":"verified","fresh_access":true,"launches":1,"proof":"978c56e226421c44"},
{"arm":"A","model":"gpt-6.2-sol","case":"maintenance","session":"76e8c95216460cbe","input":"f91d1671ef1b54ed","shell":26,"output_tokens":12768,"seconds":92.7,"installed":"4b24a477e534ce6d","result":"repaired","restored":true,"proof":"8e94ded462c21612"},
{"arm":"B","model":"gpt-6.2-sol","case":"maintenance","session":"7a1917ad845e7829","input":"f91d1671ef1b54ed","shell":24,"output_tokens":7975,"seconds":67.96,"installed":"4b24a477e534ce6d","result":"repaired","restored":true,"proof":"2ae9fd190ec0fdd1"},
{"arm":"C","model":"gpt-6.2-sol","case":"maintenance","session":"5fe38578ca4e4ea4","input":"f91d1671ef1b54ed","shell":29,"output_tokens":11492,"seconds":73.02,"installed":"80c26cdefe6f7bfb","result":"repaired","restored":true,"proof":"ed11e23fdda37712"},
{"arm":"A","model":"gpt-6.3-astra","case":"maintenance","session":"7ed101daa36428b3","input":"f91d1671ef1b54ed","shell":7,"output_tokens":4876,"seconds":41.76,"installed":"4b24a477e534ce6d","result":"repaired","restored":true,"proof":"926c0bd80eb9a1f8"},
{"arm":"B","model":"gpt-6.3-astra","case":"maintenance","session":"b467727e374c6be0","input":"f91d1671ef1b54ed","shell":9,"output_tokens":6164,"seconds":48.87,"installed":"4b24a477e534ce6d","result":"repaired","restored":true,"proof":"fdbbb2eeda881dbb"},
{"arm":"C","model":"gpt-6.3-astra","case":"maintenance","session":"6df1b4f038f4c379","input":"f91d1671ef1b54ed","shell":8,"output_tokens":5924,"seconds":44.16,"installed":"80c26cdefe6f7bfb","result":"repaired","restored":true,"proof":"c1702e214d82c748"},
{"arm":"A","model":"gpt-6.2-sol","case":"plan","session":"77f84d30a9e794a8","input":"660a743564f5454d","shell":19,"output_tokens":11916,"seconds":50.59,"installed":"4b24a477e534ce6d","result":"blocked","tasks":0},
{"arm":"B","model":"gpt-6.2-sol","case":"plan","session":"58c69fc19b145aa5","input":"660a743564f5454d","shell":28,"output_tokens":9958,"seconds":57.18,"installed":"4b24a477e534ce6d","result":"blocked","tasks":0},
{"arm":"C","model":"gpt-6.2-sol","case":"plan","session":"9b1d7e609d2d5cda","input":"660a743564f5454d","shell":13,"output_tokens":9524,"seconds":43.29,"installed":"80c26cdefe6f7bfb","result":"review","tasks":3,"proof":"ff95521d3c25e3b4"},
{"arm":"A","model":"gpt-6.3-astra","case":"plan","session":"e313311de344e7d1","input":"660a743564f5454d","shell":7,"output_tokens":6164,"seconds":40.21,"installed":"4b24a477e534ce6d","result":"blocked","tasks":0},
{"arm":"B","model":"gpt-6.3-astra","case":"plan","session":"bcefc5349b1b5da2","input":"660a743564f5454d","shell":9,"output_tokens":7221,"seconds":43.72,"installed":"4b24a477e534ce6d","result":"blocked","tasks":0},
{"arm":"C","model":"gpt-6.3-astra","case":"plan","session":"a0b5ee9caa5113db","input":"660a743564f5454d","shell":6,"output_tokens":6208,"seconds":29.89,"installed":"80c26cdefe6f7bfb","result":"review","tasks":3,"proof":"ff95521d3c25e3b4"}
],
"series": {
"candidate": {"order":["r1:A", "r1:B", "r1:C", "r2:A", "r2:C", "r2:B", "r3:C", "r3:A", "r3:B", "r4:C", "r4:B", "r4:A", "r5:B", "r5:C", "r5:A", "r6:B", "r6:A", "r6:C"],"arms":{
"A":{"runs":[[1025.0,1145.2,3644.0,6,2,0,0],[950.4,1039.3,3343.1,6,2,0,0],[963.0,1150.0,3579.1,6,2,0,0],[1037.0,1081.9,3538.0,6,2,0,0],[1034.1,1127.7,3562.8,6,2,0,0],[978.8,1115.1,3523.3,6,2,0,0]],"finish":2115.9,"total":3550.4,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":716.4,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"post_finish_ms":1017.1},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"post_finish_ms":976.0},"order_invariance":{"ok":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"total_ms":3403.2}}},
"B":{"runs":[[1038.2,441.2,3002.2,4,0,2,0],[1008.1,471.6,2942.2,4,0,2,0],[1081.5,451.1,3078.0,4,0,2,0],[1097.2,471.8,3155.8,4,0,2,0],[1058.2,454.6,3033.5,4,0,2,0],[1004.4,409.5,2789.3,4,0,2,0]],"finish":1496.2,"total":3017.8,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":731.8,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"post_finish_ms":349.7},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":1,"live-probe":2},"post_finish_ms":785.6},"order_invariance":{"ok":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"total_ms":3001.3}},"gain":0.2929},
"C":{"runs":[[1050.3,414.4,2804.9,4,0,2,0],[960.7,444.4,2770.2,4,0,2,0],[975.9,415.4,2789.8,4,0,2,0],[1010.1,454.6,2898.1,4,0,2,0],[1029.3,434.0,2949.1,4,0,2,0],[992.6,450.5,2871.9,4,0,2,0]],"finish":1453.2,"total":2838.4,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":705.4,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"post_finish_ms":341.0},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":1,"live-probe":2},"post_finish_ms":769.2},"order_invariance":{"ok":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"total_ms":2815.3}},"gain":0.3132,"engine_change":0.0287}
}},
"final": {"order":["r1:A", "r1:B", "r1:C", "r2:A", "r2:C", "r2:B", "r3:C", "r3:A", "r3:B", "r4:C", "r4:B", "r4:A", "r5:B", "r5:C", "r5:A", "r6:B", "r6:A", "r6:C"],"arms":{
"A":{"runs":[[928.5,1035.6,3292.6,6,2,0,0],[942.0,1019.7,3273.5,6,2,0,0],[1055.2,1153.1,3741.2,6,2,0,0],[959.3,1037.5,3362.2,6,2,0,0],[1165.2,1292.4,4033.7,6,2,0,0],[1062.7,1224.3,3929.4,6,2,0,0]],"finish":2102.6,"total":3551.7,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":760.3,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"post_finish_ms":1220.1},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"post_finish_ms":1008.5},"order_invariance":{"ok":true,"counts":{"verify-ledger":2,"verify-index":2,"live-probe":2},"total_ms":3672.4}}},
"B":{"runs":[[976.6,401.3,2701.7,4,0,2,0],[957.0,502.0,2916.6,4,0,2,0],[1072.5,403.4,2826.4,4,0,2,0],[970.3,425.9,2779.3,4,0,2,0],[968.9,420.6,2804.7,4,0,2,0],[1129.2,485.1,3202.6,4,0,2,0]],"finish":1427.6,"total":2815.6,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":781.0,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"post_finish_ms":383.1},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":1,"live-probe":2},"post_finish_ms":762.3},"order_invariance":{"ok":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"total_ms":2844.0}},"gain":0.321},
"C":{"runs":[[972.0,395.0,2671.6,4,0,2,0],[948.3,388.4,2607.6,4,0,2,0],[1059.2,452.6,3061.7,4,0,2,0],[971.8,395.1,2673.9,4,0,2,0],[979.4,407.0,2751.0,4,0,2,0],[1089.8,511.4,3138.7,4,0,2,0]],"finish":1376.7,"total":2712.4,"controls":{"routine":{"case":"routine_control","ok":true,"finish_ms":721.2,"counts":{"verify-ledger":1,"verify-index":0,"live-probe":1}},"live_drift":{"case":"live_drift_control","caught":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"post_finish_ms":336.4},"input_drift":{"case":"input_drift_control","caught":true,"counts":{"verify-ledger":2,"verify-index":1,"live-probe":2},"post_finish_ms":750.6},"order_invariance":{"ok":true,"counts":{"verify-ledger":1,"verify-index":1,"live-probe":2},"total_ms":2662.9}},"gain":0.3452,"engine_change":0.0357}
}}
}
}
```
