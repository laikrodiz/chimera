# Chimera 3.4 verification results

## Release decision

Enable two omissions for prepared requests with a protected host contract. Keep full review for unsupported work and audits. The engine can accept an exact literal replacement without a reviewer. It can omit independent plan review for an isolated new feature with new source and new tests. The feature still needs a written plan, passing checks, independent result review and an executed witness. A user who installs only the ordinary skill keeps the existing review requirements. See the [host setup](operations.md#configure-a-trusted-host).

## Paired Sol 6.2 trial

Each arm used the same package, prompts, model at medium effort, inputs, checks, work classifications and scopes. The control forced a full audit. Active selection kept both reviewers for the permission feature and the sampled billing feature. Three exact replacements skipped final review. Three feature requests skipped plan review. No software result review was removed. The test set deliberately concentrates on eligible work. Its percentage of skipped reviews does not predict the percentage in an ordinary project.

| Metric across eight requests | Full | Active |
|---|---:|---:|
| External behavior groups passed | 36/36 | 36/36 |
| Project suites passed | 8/8 | 8/8 |
| Correct final state, scope and reviews | 8/8 | 8/8 |
| Reviews executed | 13 | 7 |
| Uncached input plus output | 321,867 | 184,760 |
| Tokens including cached input | 2,820,555 | 1,825,720 |
| Median seconds | 78.49 | 66.06 |

The reduction was 46.2% for reviews, 42.6% for uncached input plus output, 35.3% for all tokens and 15.8% for median time. This met the no-slowdown and token targets. It missed the aspirational 20% time reduction. All helpers and retries count. Of the 137,107 fewer uncached tokens, helper usage accounted for 103,949. The lead used 33,158 fewer. Model generation and caching varied even when the same reviews ran.

| Task | Full seconds | Active seconds | Full uncached + output | Active uncached + output | Omission |
|---|---:|---:|---:|---:|---|
| Permission feature | 82.35 | 77.95 | 61,304 | 39,497 | None |
| Exact line endings | 37.13 | 88.96 | 14,361 | 6,927 | Result |
| Exact punctuation | 49.01 | 16.68 | 43,101 | 9,829 | Result |
| Billing blocks | 77.93 | 80.67 | 24,302 | 31,570 | None, audit |
| Ranking with ties | 122.11 | 58.10 | 49,124 | 29,376 | Plan |
| Exact whitespace | 36.72 | 18.46 | 48,922 | 6,501 | Result |
| Consecutive readings | 79.04 | 74.03 | 42,249 | 32,850 | Plan |
| Escaped separators | 81.33 | 52.99 | 38,504 | 28,210 | Plan |

Two requests were slower. The audit also used more uncached tokens. The six cases with actual omissions used 51.9% fewer uncached tokens and 13.2% less median time. The line-ending case took 17.27 seconds on a separate recheck. The original 88.96 seconds remains in the comparison. Runs overlapped, included service delays, and used one sample per task per arm. Correctness groups are correlated. Equal results do not prove equal precision in unseen work. The sample supports only these narrow reductions.

## Fault injection and independent judgment

The 3.3 baseline passed 124 tests. Sixteen of the 17 new tests failed before implementation. One already rejected an unsupported installer argument. Both the source and packaged 3.4 runs passed all 141 tests. The two matrix tests use the source modules. They cover 102 route and risk combinations and 289 ordered pairs of work types. CLI tests cover missing host authority, stale proof, modified baseline, substitution, audit, high risk, preserved plan and witness requirements, rejected evidence, integration failures, weak regressions and omitted scope. Upgrade checks passed in all five project types.

The extracted release engine blocked 2,880 wrong outputs. Across 320 generated requests, nine mutations each tested direction, numeric boundary, units, omitted and extra text, line endings, mode, unrelated changes and deletion. It automatically verified 291 correct outputs and routed 29 to audit. These checks use the real workflow with a mock journal. They measure exact change detection. They do not measure free-form reasoning.

In a separate experiment the project tests passed on three prepared drafts. Fresh Sol result reviewers detected a function that changed its input and a function that used lowercase instead of Unicode case folding. The reviewer also rejected a correct integer calculation because the supplied test covered only an exact multiple. This is a potential cost of independent review. The calculation itself passed the independent measurement. A fourth draft hit the audit rule before work and was excluded from the result-only experiment. These observations support retaining software result review. There were no approvals of faulty drafts in this small experiment.

## Reproducibility

The matched build SHA-256 was `542267fe9acd73b8521eb1f266fbc6362b345dc3bd200a7774e1b3a44a547ca3`. The only subsequent portable change removed the redundant next action from the successful finish response. The final SHA-256 is `4d905949306a6226c6ef153a48482deb3ac98a6f794a876b6f8e3aa423c61d01`. The three automatic tasks were repeated with the final ZIP. They passed all six checks with no reviewers. The paired results remain separate. Both test suites, the mutation run, the CLI demo and upgrades were repeated on the final ZIP.

The [evaluation instructions](../evals/README.md) include the frozen cases and scoring method. The evidence archive includes both sets of results, test artifacts and the paired build. No live session transcripts or state databases are included. A separate trusted launcher is required to protect the host contract, installer, workspace and state. No global installation or host integration was changed.
