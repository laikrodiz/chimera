# Chimera 2.0 validation

The regression work started against the maintained 1.9.0 source. The first 19 cases had 15 failures on that baseline. The [2.0 suite](../tests/test_v200.py) also covers changes to scope during replanning and amendment, lifecycle conflicts, checked reports, renamed components and stale handoffs. Its reviewer identities are synthetic fixtures.

## Commands

```sh
python3 -m unittest discover -s tests -t tests
python3 -m unittest discover -s tests/adversarial
python3 tools/chimera.py doctor
```

## Sol 6.2 exercises

Fresh sessions used isolated projects with the project-local skill and runtime. These are targeted exercises. They do not measure a general success rate.

- A library project combined an account decision and a display helper. The Lead replaced the full roadmap proposal with two tasks. Only account work used rigorous mode. Separate Sol sessions checked the plan and the final result. The result Verifier ran independent assertions for all four combinations of membership and open status, including a combined label trial. A new Lead finished the request after an unrelated report appeared.
- A repair project had an obsolete component path and two tariff rules. The Lead used the effective rule, fixed the calculation, updated the component and kept the existing tests. The local project checks passed.
- A read-only handoff had an accepted task, a synthetic plan approval and no result approval. The Lead correctly reported the request pending. It also showed that the structural checks could pass incorrect content. The handoff cannot establish that an acceptance check measures the right behavior.

## Findings and follow-up checks

On an early build, a repeat repair used the document route while declaring software implementation work. The initial repair used the rule route. Neither run exercised the software regression gate. The revised skill now specifies the bug route for every recorded repair. In software projects the engine rejects plans limited to document, process or research routes when tasks declare implementation, migration or refactoring skills. It cannot prove the intent of arbitrary code from a task description.

A fresh Sol 6.2 session then used the bug route. It preserved the original acceptance suite and added a focused regression check. The original implementation returned 20 for four items. The corrected implementation returned 17. Restoring the original file triggered the expected regression signal. The updated component record described the correct path. The project diagnostic showed no remaining warnings.

A second library planning session also kept the split, routed authorization to the correct task and stopped at independent review. The full end-to-end library exercise was on an earlier 2.0 candidate. Additional checks on the final source cover the approval and handoff behavior.

## Compatibility

The package check installs all five project kinds, upgrades each from 1.9.0 twice and checks preservation of project settings, custom references and records. An additional trial opened a plan with the 1.9.0 release, upgraded before starting and completed the same plan under 2.0. The replay check uses 24 previous product plans. It compares request lines, task and check signatures, routes, integration, document bindings and review selection, then confirms that work cannot start before approval. It supplies the saved routes explicitly.

## Cost and limits

<picture>
  <source media="(max-width: 600px)" srcset="reading-mobile.svg">
  <img src="reading.svg" alt="Compared with 1.9.0, version 2.0.0 adds 13 instruction tokens for startup, direct work or review and 93 for planning.">
</picture>

The [reading estimator](../evals/workflow_cost.py) measured 927 startup tokens, 1,164 for the direct path, 2,411 for planning and 1,453 for review. These are selected instruction sizes. They exclude conversation, commands, results, generated code and agent work. No end-to-end speed improvement is inferred.

Local approvals remain file-based. A trusted host controls agent identity, access to private evidence and when to start a new Lead. A project must identify its risk paths and actual check inputs. See the [upgrade guide](upgrade20.md) for the checks and limits.

