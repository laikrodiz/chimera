# Chimera 2.3

Chimera 2.3 keeps the existing workflow, roles and review settings. It adds a way to require a test for a sequence of actions. It also checks the same completion evidence before handoff and delivery.

## When to use a sequence check

Ask whether an earlier event can make an otherwise valid action break a requirement. A late reply can replace the results of a newer search. A second confirmation can restore a canceled order. A restart can repeat an external action.

If the answer is yes, read [design/state](../.agents/skills/chimera/references/design.md#state). Keep the existing feature, bug or other route. Use the simplest representation that preserves the rule. A calculated value, a flag or one function often suffices. A button label or a value computed only from current inputs does not need lifecycle code.

Write the expected effect from the original requirement. Use one existing task criterion to link the applicable source, request lines and command. For example, suppose line 2 requires that closing a panel prevent any later reply from reopening it.

```yaml
acceptance:
  - id: AC-2
    source: [FEAT-014]
    lines: [2]
    expect: A reply after close leaves the panel closed and adds no result.
    method: automated
    check: panel-events
    proves: [sequence]
```

Define the command in `chimera.yml` before planning. Use your project's existing test runner and protected test paths. For example, a Python project can use the following check.

```yaml
checks:
  panel-events:
    command: [python3, -m, unittest, tests.acceptance.test_panel]
    covers: ["src/panel.py"]
```

Test both the normal result and the shortest sequence that would expose a mistake. Check effects when they occur. Later actions can hide a failure. Include storage or external effects when the requirement depends on them. Keep exploration in tests. Put each durable rule or design decision in one existing record.

For a recorded software bug, keep the [regression evidence](../.agents/skills/chimera/references/cli.md#software-regression-checks) and add `sequence` to the same criterion where appropriate. Critical software rules still need a sensitivity check that demonstrates the test catches a known defect. Use [formal verification](../.agents/skills/chimera/references/verify.md#formal) only when serious uncertainty about interacting states remains after simplification and testing.

## How to enforce an existing rule

For a rule, policy or decision that applies to all of its scope, add `risks: [sequence]`. To restrict the requirement to part of its scope, use `risk_paths`.

```yaml
paths: ["src/**"]
risk_paths:
  sequence: ["src/jobs/**"]
```

A software task that declares `skills: [design/state]` or `proves: [sequence]` also activates the check. Chimera checks the affected task, its references and its configured command coverage. The command must pass. Another task's proof or a waiver cannot replace it. The sequence requirement uses the same task and review stages. Existing review rules still apply. If selected, the plan Verifier checks the intended behavior, adverse cases and design complexity. The result Verifier tries an independent sequence against the actual work.

The Lead must recognize new risks that the project has not declared. A file named `state.py` or a button labeled “Retry” has no special meaning by itself. A passing command cannot establish that the assertions are adequate. A bounded trial covers only the cases it ran.

## Resume and deliver

Task acceptance can precede request completion. If a Verifier approves the result, run `finish` again with every task ID. This records the completion receipt. Use `status --handoff` to see the next action. Delivery requires current evidence for every member, the configured combined check, any required approvals and a matching completion receipt for current plans. Keep the delivery reference and other existing delivery checks.

Do not restart or claim accepted, delivered or canceled tasks. If a task is still open, cancel it before starting replacement work. Use the existing amendment procedure for a changed locked request. A rejected review needs a correction. A missing review decision cannot be recreated by the Lead.

## Upgrade

Finish active work before upgrading. Use the [2.3.0 package and upgrade steps](https://github.com/laikrodiz/chimera/blob/v2.3.0/README.md#upgrade-an-existing-project). After installation, check that `python3 .chimera/chimera.py --version` returns `2.3.0`. Existing settings, knowledge records and completed work stay in place. No new dependency, installation setting, record type or formal tool is required.

See the [2.3 validation report](validation23.md) for measurements and limits.
