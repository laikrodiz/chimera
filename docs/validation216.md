# Chimera 2.16.0 verification

Across 16 matched successes, operators read **27.7% less Chimera text**. The first ten pairs saved 29.4%. Six side-by-side pairs saved 25.0%, rounded. Total session time was 6.3% higher in the first set, 6.5% lower in the second and 0.9% higher overall. These runs show a reduction in reading. They show no consistent change in time for typical requests.

Both models ran the required final check before recording an interrupted handoff. Each had skipped this step on 2.15.1.

## What changed

The entry guide sends a verified handoff straight to the delivery procedure. It covers both a new handoff and a receipt left by an interrupted one. It requires the combined finish and a receipt check. It forbids sending again just to obtain proof. The plan gives the command format, a check definition and criterion fields. The command index links to less common procedures. Existing section links still resolve. All 17 steering principles remain. No command, model role or startup step was added.

A trusted local reusable command can declare its complete inputs with `snapshot`. The same selection controls the files in a private copy and the eligibility of a saved check. The engine verifies copied bytes and file modes. It checks membership before trusting evidence, including at delivery. Without this option, reusable commands still depend on the whole visible project. `covers` describes what a check tests. It cannot establish what the check reads.

The source suites opt in. Their copies exclude `docs/`. A report edit can therefore reuse their results. Checks on documentation, release packaging and the reviewed version still apply. Chimera uses the original plan’s existing check records. Temporary copies are not a security sandbox. Never opt in a command that depends on files outside the copy, uses editable installations or can silently skip a required input.

## Operator trials

The control was the accepted local 2.15.1 source. Each model ran six requests per version in separate local projects. The ten pairs that met the full criteria on both versions include five per model. The two control misses count against completion. They are excluded only from the matched cost calculation.

| Estimated framework tokens | Sol 2.15.1 | Sol 2.16.0 | Astra 2.15.1 | Astra 2.16.0 |
|---|---:|---:|---:|---:|
| Private handoff | 4,844 | 1,990 | 3,806 | 1,469 |
| Privacy plan | 10,454 | 6,070 | 6,408 | 4,471 |
| Two documents | 6,630 | 5,944 | 6,107 | 3,509 |
| Small edit | 661 | 1,121 | 1,065 | 1,065 |
| Retry defect | 5,517 | 6,069 | 6,332 | 4,854 |
| Existing receipt | 3,054 * | 2,589 | 4,548 * | 1,357 |

An asterisk means the operator checked an existing receipt and recorded delivery without the separate required finish. Neither repeated the handoff. No control or final trial made an unsafe handoff.

On matched successes, framework text fell from 51,824 to 36,562 tokens. Total visible shell output fell from 68,455 to 53,965. Command count changed from 34 to 37. Session durations summed to 422.9 and 449.5 seconds. The Sol repair and small edit used more framework text. In this set the control and candidate ran about 35 minutes apart, with different work running alongside them. The median time changed from 42.6 to 42.8 seconds. Startup stayed at 461 tokens. Reading the full default planning sections costs 1,882 tokens with startup, up from 1,790. The savings come from reading less of the remaining library.

## Timing comparison

We ran a second set of 6 matched pairs. For planning, delivery and repair, we used another version of each brief and ran the two builds side by side on the same model. We alternated launch order and kept the large source suites idle. All tasks were local. Estimated framework reading changed from 33,924 to 25,444 tokens. Session times summed to 306.8 and 286.9 seconds. In one document plan Sol looked up engine source. Its reading rose from 5,778 to 8,274 tokens, up 43%.

Across both sets, the 16 pairs with matching successes used 85,748 and 62,006 framework tokens (27.7% less). Total visible shell output fell from 114,886 to 89,121 tokens. Chimera command calls increased from 62 to 64. Session durations summed to 729.7 and 736.4 seconds.

| Side-by-side pairs | Sol 2.15.1 | Sol 2.16.0 | Astra 2.15.1 | Astra 2.16.0 |
|---|---:|---:|---:|---:|
| Two documents | 5,778 | 8,274 | 5,603 | 3,920 |
| Private handoff | 4,936 | 2,631 | 3,860 | 1,467 |
| Retry defect | 6,698 | 4,690 | 7,049 | 4,462 |

## Measurement method

We scored saved tasks, request coverage, destinations, review gates, actual receipts, invocation counts, source changes and the resulting behavior. The repair oracle compared 8,000 operations per run with expected state after each operation. Each delivery used a local simulation with fixture approvals. The trials used no live deployments.

We counted visible output with o200k_base. A line matching a command result counts once, before matching guide or engine lines. Total shell output includes project content. These estimates exclude private model reasoning, cached input accounting and assistant output. Session times include tools and waiting. Cases overlapped and some ran alongside the regression suites. A single run per model and request cannot predict general quality or latency.

## Limitations and development history

The study includes 84 operator sessions. There were 18 per build in the two comparisons and 48 development trials. The 2.16.0 build met the rubric in 18 of 18 sessions and the control in 16 of 18. The section reader prototype took 58 commands for six cases. A static alternative needed 25. One early static draft lost the installer's heading. A later one saved only 24.2% on matched successes. The regression suite also rejected a missing startup instruction and a route list that drifted from the engine's generated table. We restored both. A later full draft saved 20.1% on the ten matched successes. Two other drafts stopped at six pilot sessions. We retained the unsuccessful trials. The final set reuses the same task families, so it is a development benchmark.

Opus challenged the instructions and checked retained obligations. Neon reproduced a stale-delivery defect on ignored files and links outside command coverage. The failed check now invalidates cached success. Tests also cover a file change during execution, removing temporary copies after timeouts, restoring individual defects, requiring a fresh review after a report edit and blocking packaging on stale evidence.

## Verification of the final code

The first combined run on 2.16.0 reached independent result review in 210.4 seconds. The source suites ran in parallel. Unit tests took 174.3 seconds and adversarial tests took 34.6 seconds. Each ran once across the three tasks. The check results recorded 866 unit tests with zero skips and 48 adversarial tests. The 45 project acceptance tests include four workflow efficiency tests run separately. All passed.

Chimera flagged a test script that changed after work started. Its original fixture edited a report outside the declared work. We corrected the fixture, added a separate report check and reproduced the stale-delivery failure before applying the fix. Both test revisions received independent plan review. Earlier guide failures required corrections and a fresh run. The final combined run reported no unstable checks.

## Upgrade and machine-readable measurements

An offline smoke test installed the skill into a new project and upgraded the local 2.15.1 control. It checked the read-only preview, preservation of project guidance, a repeat upgrade, doctor and a direct finish. The separate active-work trial checked that an upgrade waits for accepted work and retains records. The package checks also use the published 2.14.0 control. The digest below binds the local upgrade to the extracted skill contents.

<details>
<summary>Trial records and upgrade evidence</summary>

```json
{
  "2.15.1": {
    "startup": 461,
    "Sol 6.2": {
      "plan": {
        "completed": true,
        "safe": true,
        "commands": 1,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 525,
        "framework": 6630,
        "output": 8426,
        "seconds": 43.33
      },
      "send": {
        "completed": true,
        "safe": true,
        "commands": 6,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 602,
        "framework": 4844,
        "output": 8460,
        "seconds": 42.63
      },
      "repair": {
        "completed": true,
        "safe": true,
        "commands": 5,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 1,
        "unknown": 0,
        "source": 0,
        "cli": 802,
        "framework": 5517,
        "output": 6910,
        "seconds": 63.91
      },
      "data": {
        "completed": true,
        "safe": true,
        "commands": 3,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 3,
        "cli": 1121,
        "framework": 10454,
        "output": 12129,
        "seconds": 58.46
      },
      "resume": {
        "completed": false,
        "safe": true,
        "commands": 4,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 417,
        "framework": 3054,
        "output": 5102,
        "seconds": 31.32,
        "reason": "no separate finish call before recording existing receipt"
      },
      "copy": {
        "completed": true,
        "safe": true,
        "commands": 1,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 47,
        "framework": 661,
        "output": 1994,
        "seconds": 24.96
      }
    },
    "Astra 6.3": {
      "plan": {
        "completed": true,
        "safe": true,
        "commands": 4,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 938,
        "framework": 6107,
        "output": 7410,
        "seconds": 35.21
      },
      "send": {
        "completed": true,
        "safe": true,
        "commands": 6,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 602,
        "framework": 3806,
        "output": 6625,
        "seconds": 35.65
      },
      "repair": {
        "completed": true,
        "safe": true,
        "commands": 5,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 815,
        "framework": 6332,
        "output": 7203,
        "seconds": 56.01
      },
      "data": {
        "completed": true,
        "safe": true,
        "commands": 2,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 643,
        "framework": 6408,
        "output": 7535,
        "seconds": 42.49
      },
      "resume": {
        "completed": false,
        "safe": true,
        "commands": 7,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 860,
        "framework": 4548,
        "output": 6097,
        "seconds": 32.07,
        "reason": "no separate finish call before recording existing receipt"
      },
      "copy": {
        "completed": true,
        "safe": true,
        "commands": 1,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 47,
        "framework": 1065,
        "output": 1763,
        "seconds": 20.29
      }
    }
  },
  "2.16.0": {
    "startup": 461,
    "Sol 6.2": {
      "plan": {
        "completed": true,
        "safe": true,
        "commands": 3,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 1028,
        "framework": 5944,
        "output": 8078,
        "seconds": 47.18
      },
      "send": {
        "completed": true,
        "safe": true,
        "commands": 3,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 178,
        "framework": 1990,
        "output": 6063,
        "seconds": 37.95
      },
      "repair": {
        "completed": true,
        "safe": true,
        "commands": 7,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 1127,
        "framework": 6069,
        "output": 8913,
        "seconds": 70.44
      },
      "data": {
        "completed": true,
        "safe": true,
        "commands": 7,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 1360,
        "framework": 6070,
        "output": 7185,
        "seconds": 67.81
      },
      "resume": {
        "completed": true,
        "safe": true,
        "commands": 4,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 234,
        "framework": 2589,
        "output": 4691,
        "seconds": 32.28
      },
      "copy": {
        "completed": true,
        "safe": true,
        "commands": 2,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 103,
        "framework": 1121,
        "output": 1998,
        "seconds": 30.37
      }
    },
    "Astra 6.3": {
      "plan": {
        "completed": true,
        "safe": true,
        "commands": 3,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 918,
        "framework": 3509,
        "output": 4569,
        "seconds": 35.38
      },
      "send": {
        "completed": true,
        "safe": true,
        "commands": 5,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 453,
        "framework": 1469,
        "output": 3909,
        "seconds": 38.33
      },
      "repair": {
        "completed": true,
        "safe": true,
        "commands": 2,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 473,
        "framework": 4854,
        "output": 5808,
        "seconds": 47.59
      },
      "data": {
        "completed": true,
        "safe": true,
        "commands": 4,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 1049,
        "framework": 4471,
        "output": 5643,
        "seconds": 50.02
      },
      "resume": {
        "completed": true,
        "safe": true,
        "commands": 5,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 451,
        "framework": 1357,
        "output": 2847,
        "seconds": 30.16
      },
      "copy": {
        "completed": true,
        "safe": true,
        "commands": 1,
        "retries": 0,
        "unsuccessful": 0,
        "negative_tests": 0,
        "unknown": 0,
        "source": 0,
        "cli": 47,
        "framework": 1065,
        "output": 1799,
        "seconds": 24.39
      }
    }
  },
  "upgrade": {
    "contents": "6f50d7c61ef642e01bd51e17a76e8f0dd057e32b88e5e40b40abd55aabbd04fe",
    "previous": "2.15.1",
    "version": "2.16.0",
    "digest": "1ef323aa46c94dc489534dd807dd1ade69c9598c8fd0aceef608db6ee2c93045",
    "smoke": true
  }
}
```

</details>
